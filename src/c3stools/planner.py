"""Offline C3S seasonal forecast task planner.

Queries the frozen CDS constraints tables to expand user requests (CLI flags or
JSON batch specs) into valid, deduplicated, conservatively sized CDS retrieve
tasks with zero invalid API calls.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, OrderedDict, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from .catalog import Catalog
from .registry import (
    ALIASES,
    ALL_CENTRES,
    FIELD_BYTES_OCEAN_PER_LEAD,
    FIELD_BYTES_PRESSURE,
    FIELD_BYTES_SINGLE,
    PRESETS,
    STATIC_DAILY_VARS,
    STREAMS,
    StreamSpec,
    VarSpec,
    expand_csv,
    members_for,
    parse_centres,
    parse_int_ranges,
    parse_lead_hours,
    parse_systems,
    resolve_stream_tokens,
    resolve_vars,
    system_sort_key,
    var_sort_key,
)


@dataclass(frozen=True)
class Task:
    task_id: str
    key: str
    stream: str
    dataset: str
    centre: str
    system: str
    product: str
    year: int
    months: tuple[str, ...]
    days: tuple[str, ...]
    variables: tuple[str, ...]
    var_aliases: tuple[str, ...]
    levels: tuple[str, ...]
    leads: tuple[str, ...]
    fmt: str
    target: Path
    request: dict[str, Any]
    est_bytes: int


@dataclass
class Plan:
    tasks: list[Task]
    skipped: Counter = field(default_factory=Counter)
    notes: list[str] = field(default_factory=list)
    selected_systems: dict[tuple[str, str, str], list[str]] = field(default_factory=dict)

    @property
    def total_est_bytes(self) -> int:
        return sum(t.est_bytes for t in self.tasks)


def _slug_vars(aliases: Sequence[str]) -> str:
    if len(aliases) <= 4:
        return "-".join(aliases)
    return f"{'-'.join(aliases[:3])}-plus{len(aliases) - 3}"


def _lead_tag(spec: StreamSpec, leads: tuple[str, ...]) -> str:
    if not leads:
        return "all"
    nums = [int(x) for x in leads]
    if spec.lead_input == "leadtime_month":
        if nums == list(range(nums[0], nums[-1] + 1)):
            return f"lm{nums[0]}-{nums[-1]}" if len(nums) > 1 else f"lm{nums[0]}"
        return "lm" + "-".join(str(x) for x in nums)
    if spec.lead_input == "leadtime_hour":
        if len(nums) == 1:
            return f"lead{nums[0]:04d}h"
        return f"lead{nums[0]:04d}-{nums[-1]:04d}h-n{len(nums):03d}"
    return "all"


def _day_tag(days: tuple[str, ...]) -> str:
    if not days:
        return ""
    if len(days) == 1:
        return f"d{days[0]}"
    if len(days) <= 4:
        return "d" + "-".join(days)
    return f"d{days[0]}-{days[-1]}-n{len(days):02d}"


def _period_tag(year: int, months: tuple[str, ...], bundle: str) -> str:
    if bundle == "month" or len(months) == 1:
        return f"{year:04d}{months[0]}"
    if len(months) == 12:
        return f"{year:04d}"
    nums = [int(m) for m in months]
    if nums == list(range(nums[0], nums[-1] + 1)):
        return f"{year:04d}m{months[0]}-{months[-1]}"
    return f"{year:04d}m{'-'.join(months)}"


def _estimate_task_bytes(
    spec: StreamSpec,
    centre: str,
    year: int,
    product: str,
    n_vars: int,
    n_levels: int,
    n_leads: int,
    n_days: int,
    n_months: int,
    fmt: str,
) -> int:
    n_members = (
        1
        if product in ("ensemble_mean", "hindcast_climate_mean")
        else members_for(centre, year)
    )
    if spec.stream == "monthly-ocean":
        est = n_vars * 6 * n_members * FIELD_BYTES_OCEAN_PER_LEAD
    elif spec.has_levels:
        est = n_vars * max(1, n_levels) * max(1, n_leads) * n_members * FIELD_BYTES_PRESSURE
    else:
        est = n_vars * max(1, n_leads) * max(1, n_days) * n_members * FIELD_BYTES_SINGLE
    est *= max(1, n_months)
    if fmt == "netcdf" and spec.stream != "monthly-ocean":
        est = int(est * 1.4)
    return int(est)


def _select_lead_hours(allowed_sorted: list[int], spec_str: str) -> list[int]:
    if spec_str == "all":
        return allowed_sorted
    if spec_str == "daily":
        multiples = [h for h in allowed_sorted if h > 0 and h % 24 == 0]
        if multiples:
            return multiples
        non_zero = [h for h in allowed_sorted if h > 0]
        return non_zero or allowed_sorted
    wanted = set(parse_int_ranges(spec_str))
    return [h for h in allowed_sorted if h in wanted]


def _select_days(allowed_sorted: list[str], init_days: str) -> list[str]:
    if not allowed_sorted:
        return []
    low = init_days.strip().lower()
    if low == "auto":
        if "01" in allowed_sorted:
            return ["01"]
        return allowed_sorted[:1]
    if low == "all":
        return allowed_sorted
    wanted = {f"{d:02d}" for d in parse_int_ranges(init_days)}
    return [d for d in allowed_sorted if d in wanted]


def _chunk(seq: list[Any], n: int) -> list[list[Any]]:
    if n <= 0 or len(seq) <= n:
        return [seq]
    return [seq[i : i + n] for i in range(0, len(seq), n)]


def _build_index(
    rows: list[dict[str, list[str]]],
    spec: StreamSpec,
) -> dict[tuple[str, int, str, str, str | None], list[dict[str, list[str]]]]:
    """Index raw constraints rows by ``(centre, year, month, variable, level)``."""
    idx: dict[tuple[str, int, str, str, str | None], list[dict[str, list[str]]]] = defaultdict(list)
    for r in rows:
        cs = r.get("originating_centre") or []
        ys = [int(y) for y in (r.get("year") or [])]
        ms = r.get("month") or []
        vs = r.get("variable") or []
        lvs: list[str | None] = (r.get("pressure_level") or [None]) if spec.has_levels else [None]
        for c in cs:
            for y in ys:
                for m in ms:
                    for v in vs:
                        for lv in lvs:
                            idx[(c, y, m, v, lv)].append(r)
    return idx


def _effective_pinned_systems(
    centre: str,
    global_pins: set[str] | None,
    per_centre_pins: dict[str, set[str]],
) -> set[str] | None:
    if centre in per_centre_pins:
        return per_centre_pins[centre]
    return global_pins


def _choose_consistent_systems(
    *,
    stream: str,
    spec: StreamSpec,
    idx: dict[tuple[str, int, str, str, str | None], list[dict[str, list[str]]]],
    centres: Sequence[str],
    years: Sequence[int],
    months: Sequence[str],
    var_specs: Sequence[VarSpec],
    candidate_products: Sequence[str],
    global_pins: set[str] | None,
    per_centre_pins: dict[str, set[str]],
    catalog: Catalog,
    system_policy: str,
    notes: list[str],
) -> dict[tuple[str, str], str | None]:
    """Under ``system_policy='consistent'``, lock each ``(centre, product)`` to the
    newest single system covering 100% of coverable ``(year, month)`` cells in
    the requested window.
    """
    locked: dict[tuple[str, str], str | None] = {}
    if system_policy != "consistent":
        return locked

    for centre in centres:
        pins = _effective_pinned_systems(centre, global_pins, per_centre_pins)
        ymap = catalog.year_max_map(stream, centre)

        for prod in candidate_products:
            sys_cells: dict[str, set[tuple[int, str]]] = defaultdict(set)
            all_coverable_cells: set[tuple[int, str]] = set()

            for y in years:
                for m in months:
                    cell_has_any = False
                    for vs in var_specs:
                        rows_cell = idx.get((centre, y, m, vs.var, vs.level))
                        if not rows_cell:
                            continue
                        for r in rows_cell:
                            if spec.product_input:
                                if prod not in (r.get(spec.product_input) or ()):
                                    continue
                            for s in r.get("system") or ():
                                if pins is not None and s not in pins:
                                    continue
                                sys_cells[s].add((y, m))
                                cell_has_any = True
                    if cell_has_any:
                        all_coverable_cells.add((y, m))

            if not all_coverable_cells:
                locked[(centre, prod)] = None
                continue

            full_systems = [
                s for s, cells in sys_cells.items()
                if len(cells) == len(all_coverable_cells)
            ]
            if full_systems:
                best = max(
                    full_systems,
                    key=lambda s: system_sort_key(centre, s, year_max_map=ymap),
                )
                locked[(centre, prod)] = best
            else:
                locked[(centre, prod)] = None
                if len(sys_cells) > 1:
                    avail = sorted(
                        sys_cells.keys(),
                        key=lambda s: system_sort_key(centre, s, year_max_map=ymap),
                    )
                    notes.append(
                        f"{stream}/{centre}/{prod}: no single system covers all "
                        f"{len(all_coverable_cells)} coverable year-months "
                        f"(available: {', '.join(avail)}); falling back to latest per month. "
                        f"Pin explicitly with --systems {centre}:<id> if needed."
                    )
    return locked


def build_plan(
    catalog: Catalog,
    *,
    streams: Sequence[str],
    centres: Sequence[str],
    years: Sequence[int],
    months: Sequence[int],
    vars_text: str | Sequence[str],
    out_dir: Path,
    products: Sequence[str] | None = None,
    systems: str | Sequence[str] | None = None,
    system_policy: str = "consistent",
    levels: Sequence[str] | None = None,
    lead_months: Sequence[int] | None = None,
    lead_hours: str = "daily",
    init_days: str = "auto",
    fmt: str | None = None,
    bundle: str = "month",
    layout: str = "centre",
    max_vars_per_request: int | None = None,
    max_lead_hours_per_request: int = 24,
    area: Sequence[float] | None = None,
) -> Plan:
    """Build a complete, constraint-verified download ``Plan`` completely offline."""
    if system_policy not in ("consistent", "latest"):
        raise ValueError(f"invalid system_policy {system_policy!r}; use 'consistent' or 'latest'")
    if bundle not in ("month", "year"):
        raise ValueError(f"invalid bundle {bundle!r}; use 'month' or 'year'")
    if layout not in ("centre", "stream"):
        raise ValueError(f"invalid layout {layout!r}; use 'centre' or 'stream'")
    if area is not None and len(area) != 4:
        raise ValueError("area must be 4 floats: [North, West, South, East]")

    months_str = [f"{m:02d}" for m in months]
    global_pins, per_centre_pins = parse_systems(systems)
    lead_hours_norm = parse_lead_hours(lead_hours)

    tasks: list[Task] = []
    skipped: Counter = Counter()
    notes: list[str] = []
    selected_systems_sets: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    static_lead_noted = False

    for stream in streams:
        spec = STREAMS[stream]
        summary = catalog.summary(stream)
        rows = catalog.constraints(stream)
        idx = _build_index(rows, spec)

        eff_fmt = fmt or spec.formats[0]
        if eff_fmt not in spec.formats:
            notes.append(
                f"{stream}: format {eff_fmt!r} unsupported by CDS; switched to {spec.formats[0]!r}"
            )
            eff_fmt = spec.formats[0]

        var_specs = resolve_vars(
            stream,
            vars_text,
            levels=levels,
            available_vars=summary["variables"],
        )

        if spec.product_input is None:
            cand_products = [spec.product_label]
        elif products:
            cand_products = list(products)
        elif spec.default_product is not None:
            cand_products = [spec.default_product]
        else:
            cand_products = list(summary.get("products") or ["forecast", "hindcast"])

        locked_systems = _choose_consistent_systems(
            stream=stream,
            spec=spec,
            idx=idx,
            centres=centres,
            years=years,
            months=months_str,
            var_specs=var_specs,
            candidate_products=cand_products,
            global_pins=global_pins,
            per_centre_pins=per_centre_pins,
            catalog=catalog,
            system_policy=system_policy,
            notes=notes,
        )

        var_months_map: dict[
            tuple[str, str, str, str | None, tuple[str, ...], tuple[str, ...], int, str],
            set[str],
        ] = defaultdict(set)

        for centre in centres:
            pins = _effective_pinned_systems(centre, global_pins, per_centre_pins)
            ymap = catalog.year_max_map(stream, centre)

            for y in years:
                for m in months_str:
                    for vs in var_specs:
                        rows_cell = idx.get((centre, y, m, vs.var, vs.level))
                        if not rows_cell:
                            skipped["no_data_in_constraints"] += 1
                            continue

                        for prod in cand_products:
                            if spec.product_input is not None:
                                prod_rows = [
                                    r for r in rows_cell
                                    if prod in (r.get(spec.product_input) or ())
                                ]
                                if not prod_rows:
                                    if not (spec.stream == "monthly-ocean" and products is None):
                                        skipped["product_not_available"] += 1
                                    continue
                            else:
                                prod_rows = rows_cell

                            locked = locked_systems.get((centre, prod))
                            avail_sys = {
                                s for r in prod_rows for s in (r.get("system") or ())
                            }
                            if pins is not None:
                                avail_sys &= pins
                            if locked is not None:
                                if locked not in avail_sys:
                                    skipped["system_not_available"] += 1
                                    continue
                                chosen_sys = locked
                            else:
                                if not avail_sys:
                                    skipped["system_not_available"] += 1
                                    continue
                                chosen_sys = max(
                                    avail_sys,
                                    key=lambda s: system_sort_key(centre, s, year_max_map=ymap),
                                )

                            sys_rows = [
                                r for r in prod_rows if chosen_sys in (r.get("system") or ())
                            ]
                            if not sys_rows:
                                skipped["system_not_available"] += 1
                                continue

                            if spec.lead_input == "leadtime_month":
                                allowed_lm = sorted({
                                    int(x) for r in sys_rows for x in (r.get("leadtime_month") or ())
                                })
                                wanted_lm = (
                                    list(lead_months)
                                    if lead_months is not None
                                    else [int(x) for x in spec.default_leads]
                                )
                                sel_lm = [x for x in wanted_lm if x in allowed_lm]
                                if not sel_lm:
                                    skipped["lead_months_not_available"] += 1
                                    continue
                                leads_tuple = tuple(str(x) for x in sel_lm)
                            elif spec.lead_input == "leadtime_hour":
                                allowed_lh = sorted({
                                    int(x) for r in sys_rows for x in (r.get("leadtime_hour") or ())
                                })
                                if vs.var in STATIC_DAILY_VARS and allowed_lh == [0]:
                                    sel_lh = [0]
                                    if lead_hours_norm not in ("all", "0") and not static_lead_noted:
                                        notes.append(
                                            f"{stream}: static field(s) (lsm/orog) only exist at "
                                            f"leadtime_hour=0; automatically kept at 0h."
                                        )
                                        static_lead_noted = True
                                else:
                                    sel_lh = _select_lead_hours(allowed_lh, lead_hours_norm)
                                if not sel_lh:
                                    skipped["lead_hours_not_available"] += 1
                                    continue
                                leads_tuple = tuple(str(x) for x in sel_lh)
                            else:
                                leads_tuple = ()

                            if spec.frequency == "daily":
                                allowed_days = sorted({
                                    d for r in sys_rows for d in (r.get("day") or ())
                                })
                                sel_days = _select_days(allowed_days, init_days)
                                if not sel_days:
                                    skipped["init_days_not_available"] += 1
                                    continue
                                days_tuple = tuple(sel_days)
                            else:
                                days_tuple = ()

                            selected_systems_sets[(stream, centre, prod)].add(chosen_sys)
                            var_months_map[
                                (centre, chosen_sys, prod, vs.level, leads_tuple, days_tuple, y, vs.var)
                            ].add(m)

        eff_bundle = "month" if spec.frequency == "daily" else bundle
        if spec.frequency == "daily" and bundle == "year":
            notes.append(f"{stream}: daily streams always bundle per month (ignoring --bundle year)")

        buckets: dict[
            tuple[str, str, str, str | None, tuple[str, ...], tuple[str, ...], int, tuple[str, ...]],
            list[str],
        ] = defaultdict(list)

        for (centre, chosen_sys, prod, lv, leads_t, days_t, y, var_name), mset in var_months_map.items():
            if eff_bundle == "month":
                for m in sorted(mset):
                    bkey = (centre, chosen_sys, prod, lv, leads_t, days_t, y, (m,))
                    buckets[bkey].append(var_name)
            else:
                months_t = tuple(sorted(mset))
                bkey = (centre, chosen_sys, prod, lv, leads_t, days_t, y, months_t)
                buckets[bkey].append(var_name)

        max_v = max_vars_per_request or spec.max_vars_per_request
        table = ALIASES[stream]

        def _bucket_sort(item: tuple[Any, list[str]]) -> tuple[Any, ...]:
            c, s, p, lv, lt, dt, y, mt = item[0]
            c_idx = ALL_CENTRES.index(c) if c in ALL_CENTRES else 99
            ymap = catalog.year_max_map(stream, c)
            lv_i = int(lv) if (lv and lv.isdigit()) else 0
            return (
                c_idx,
                c,
                system_sort_key(c, s, year_max_map=ymap),
                p,
                y,
                mt,
                lv_i,
                lt,
                dt,
            )

        for bkey, raw_vars in sorted(buckets.items(), key=_bucket_sort):
            centre, chosen_sys, prod, lv, leads_t, days_t, y, months_t = bkey
            vars_sorted = sorted(set(raw_vars), key=lambda v: var_sort_key(stream, v))

            if spec.lead_input == "leadtime_hour" and len(leads_t) > max_lead_hours_per_request:
                lead_chunks = [tuple(c) for c in _chunk(list(leads_t), max_lead_hours_per_request)]
            else:
                lead_chunks = [leads_t]

            for v_chunk in _chunk(vars_sorted, max_v):
                aliases = tuple(
                    (f"{table.reverse.get(v, v)}{lv}" if lv else table.reverse.get(v, v))
                    for v in v_chunk
                )
                var_slug = _slug_vars(aliases)
                sys_tag = f"system{int(chosen_sys):03d}" if chosen_sys.isdigit() else f"system_{chosen_sys}"
                period_tag = _period_tag(y, months_t, eff_bundle)
                day_tag = _day_tag(days_t)

                for leads_part in lead_chunks:
                    ltag = _lead_tag(spec, leads_part)
                    ext = "zip" if spec.stream == "monthly-ocean" else ("grib" if eff_fmt == "grib" else "nc")

                    name_parts = [centre, sys_tag, spec.path_tag, prod, var_slug, period_tag]
                    if day_tag:
                        name_parts.append(day_tag)
                    name_parts.append(ltag)
                    fname = "_".join(name_parts) + f".{ext}"

                    if layout == "centre":
                        rel_dir = Path(centre) / sys_tag / spec.path_tag / prod / var_slug / f"{y:04d}"
                    else:
                        rel_dir = Path(spec.path_tag) / prod / centre / sys_tag / var_slug / f"{y:04d}"
                    target = out_dir / rel_dir / fname

                    req: dict[str, Any] = {
                        "originating_centre": centre,
                        "system": chosen_sys,
                        "variable": list(v_chunk),
                        "year": [f"{y:04d}"],
                        "month": list(months_t),
                        "data_format": eff_fmt,
                    }
                    if spec.product_input:
                        req[spec.product_input] = [prod]
                    if spec.has_levels and lv is not None:
                        req["pressure_level"] = [lv]
                    if spec.lead_input == "leadtime_month":
                        req["leadtime_month"] = list(leads_part)
                    elif spec.lead_input == "leadtime_hour":
                        req["leadtime_hour"] = list(leads_part)
                    if days_t:
                        req["day"] = list(days_t)
                    if area is not None:
                        req["area"] = [float(x) for x in area]

                    key_parts = [
                        stream,
                        centre,
                        chosen_sys,
                        prod,
                        lv or "-",
                        ",".join(v_chunk),
                        period_tag,
                        day_tag or "-",
                        ltag,
                        eff_fmt,
                    ]
                    if area is not None:
                        key_parts.append("area=" + ",".join(f"{float(x):g}" for x in area))
                    key = "|".join(key_parts)
                    tid = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]

                    est = _estimate_task_bytes(
                        spec,
                        centre,
                        y,
                        prod,
                        n_vars=len(v_chunk),
                        n_levels=1 if lv else 0,
                        n_leads=len(leads_part) or 1,
                        n_days=len(days_t) or 1,
                        n_months=len(months_t),
                        fmt=eff_fmt,
                    )

                    tasks.append(
                        Task(
                            task_id=tid,
                            key=key,
                            stream=stream,
                            dataset=spec.dataset,
                            centre=centre,
                            system=chosen_sys,
                            product=prod,
                            year=y,
                            months=months_t,
                            days=days_t,
                            variables=tuple(v_chunk),
                            var_aliases=aliases,
                            levels=(lv,) if lv else (),
                            leads=leads_part,
                            fmt=eff_fmt,
                            target=target,
                            request=req,
                            est_bytes=est,
                        )
                    )

    selected_systems = {
        k: sorted(
            v,
            key=lambda s: system_sort_key(k[1], s, year_max_map=catalog.year_max_map(k[0], k[1])),
        )
        for k, v in selected_systems_sets.items()
    }
    return Plan(tasks=tasks, skipped=skipped, notes=notes, selected_systems=selected_systems)


def plan_from_spec(
    catalog: Catalog,
    spec_path: Path,
    *,
    out_dir: Path,
    overrides: dict[str, Any] | None = None,
) -> Plan:
    """Load a declarative JSON spec file and merge all jobs into a deduplicated ``Plan``."""
    raw = json.loads(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "jobs" not in raw or not isinstance(raw["jobs"], list):
        raise ValueError(f"{spec_path}: spec JSON must be an object with a 'jobs' list")

    defaults: dict[str, Any] = dict(raw.get("defaults") or {})
    ov = {k: v for k, v in (overrides or {}).items() if v is not None}

    merged_tasks: "OrderedDict[str, Task]" = OrderedDict()
    merged_skipped: Counter = Counter()
    merged_notes: list[str] = []
    merged_systems: dict[tuple[str, str, str], set[str]] = defaultdict(set)

    for idx_j, job in enumerate(raw["jobs"], 1):
        if not isinstance(job, dict):
            raise ValueError(f"{spec_path}: job #{idx_j} must be an object")
        cfg = dict(defaults)
        cfg.update(job)
        cfg.update(ov)

        preset_name = cfg.get("preset")
        preset = PRESETS[preset_name] if preset_name else None

        streams_val = cfg.get("streams") or cfg.get("stream")
        streams = resolve_stream_tokens(
            streams_val,
            preset_name=preset_name,
            frequency=cfg.get("frequency"),
            domain=cfg.get("domain"),
        )

        centres = parse_centres(cfg.get("centres", "ecmwf"))
        years = parse_int_ranges(cfg.get("years", "2024"))
        months = parse_int_ranges(cfg.get("months", "1-12"))

        vars_text = cfg.get("vars") or (preset.vars if preset else None)
        if not vars_text:
            raise ValueError(f"{spec_path}: job #{idx_j} missing 'vars' (or 'preset')")

        products_raw = cfg.get("products") or (preset.products if preset else None)
        products = expand_csv(products_raw) if products_raw else None

        levels_raw = cfg.get("levels")
        levels = [str(x) for x in parse_int_ranges(levels_raw)] if levels_raw else None

        lm_raw = cfg.get("lead_months") or (preset.lead_months if preset else None)
        lead_months = parse_int_ranges(lm_raw) if lm_raw else None

        lh_raw = cfg.get("lead_hours") or (preset.lead_hours if (preset and preset.lead_hours) else "daily")
        init_days = str(cfg.get("init_days") or (preset.init_days if (preset and preset.init_days) else "auto"))

        area_raw = cfg.get("area")
        area = [float(x) for x in expand_csv(area_raw)] if isinstance(area_raw, str) else area_raw

        sub = build_plan(
            catalog,
            streams=streams,
            centres=centres,
            years=years,
            months=months,
            vars_text=vars_text,
            out_dir=out_dir,
            products=products,
            systems=cfg.get("systems"),
            system_policy=str(cfg.get("system_policy", "consistent")),
            levels=levels,
            lead_months=lead_months,
            lead_hours=str(lh_raw),
            init_days=init_days,
            fmt=cfg.get("format"),
            bundle=str(cfg.get("bundle", "month")),
            layout=str(cfg.get("layout", "centre")),
            max_vars_per_request=cfg.get("max_vars_per_request"),
            max_lead_hours_per_request=int(cfg.get("max_lead_hours_per_request", 24)),
            area=area,
        )
        for t in sub.tasks:
            merged_tasks.setdefault(t.task_id, t)
        merged_skipped.update(sub.skipped)
        merged_notes.extend(sub.notes)
        for k, v in sub.selected_systems.items():
            merged_systems[k].update(v)

    selected_systems = {
        k: sorted(
            v,
            key=lambda s: system_sort_key(k[1], s, year_max_map=catalog.year_max_map(k[0], k[1])),
        )
        for k, v in merged_systems.items()
    }
    return Plan(
        tasks=list(merged_tasks.values()),
        skipped=merged_skipped,
        notes=list(dict.fromkeys(merged_notes)),
        selected_systems=selected_systems,
    )
