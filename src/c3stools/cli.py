"""Unified CLI for C3STools (``c3s`` / ``c3stools`` / ``python -m c3stools``)."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Sequence

from . import __version__
from .catalog import BUNDLED_DATA_DIR, Catalog, refresh_catalog, user_cache_catalog_dir
from .docs_gen import write_catalog_markdown
from .downloader import (
    DownloadEngine,
    EXIT_FAILED,
    EXIT_LOCKED,
    EXIT_OK,
    SingleInstanceLock,
    StateStore,
    auth_source,
)
from .planner import Plan, build_plan, plan_from_spec
from .registry import (
    ALIASES,
    ALL_CENTRES,
    CENTRE_LABELS,
    PRESETS,
    STREAMS,
    VAR_GROUPS,
    expand_csv,
    fmt_bytes,
    parse_centres,
    parse_int_ranges,
    resolve_stream_tokens,
)
from .verify import verify_artifact, verify_directory


def _load_catalog(args: argparse.Namespace) -> Catalog:
    return Catalog(
        catalog_dir=getattr(args, "catalog_dir", None),
        prefer_bundled=bool(getattr(args, "bundled", False)),
    )


def _print_plan_summary(plan: Plan, *, out_dir: Path, show_samples: int = 8) -> None:
    print(f"Tasks planned : {len(plan.tasks)}")
    print(f"Estimated size: {fmt_bytes(plan.total_est_bytes)}")
    print(f"Output dir    : {out_dir}")
    print(f"Auth source   : {auth_source()}")

    if plan.selected_systems:
        print("Systems used  :")
        for (stream, centre, prod), syss in sorted(plan.selected_systems.items()):
            print(f"  - {stream} | {centre} | {prod}: {', '.join(syss)}")

    if plan.tasks:
        by_stream = Counter(t.stream for t in plan.tasks)
        by_centre = Counter(t.centre for t in plan.tasks)
        print(
            "By stream     : "
            + ", ".join(f"{k}={v}" for k, v in sorted(by_stream.items()))
        )
        print(
            "By centre     : "
            + ", ".join(f"{k}={v}" for k, v in sorted(by_centre.items()))
        )

    if plan.skipped:
        print(
            "Skipped cells : "
            + ", ".join(f"{k}={v}" for k, v in sorted(plan.skipped.items()))
        )

    for note in plan.notes:
        print(f"NOTE: {note}")

    if plan.tasks and show_samples > 0:
        print(f"Sample targets (first {min(show_samples, len(plan.tasks))} of {len(plan.tasks)}):")
        for t in plan.tasks[:show_samples]:
            print(f"  [{t.task_id}] {t.target}  ({fmt_bytes(t.est_bytes)})")


def _dump_plan_json(plan: Plan, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "c3stools-plan/v1",
        "task_count": len(plan.tasks),
        "total_est_bytes": plan.total_est_bytes,
        "notes": plan.notes,
        "skipped": dict(plan.skipped),
        "tasks": [
            {
                "task_id": t.task_id,
                "key": t.key,
                "stream": t.stream,
                "dataset": t.dataset,
                "centre": t.centre,
                "system": t.system,
                "product": t.product,
                "year": t.year,
                "months": list(t.months),
                "days": list(t.days),
                "variables": list(t.variables),
                "var_aliases": list(t.var_aliases),
                "levels": list(t.levels),
                "leads": list(t.leads),
                "format": t.fmt,
                "target": str(t.target),
                "est_bytes": t.est_bytes,
                "request": t.request,
            }
            for t in plan.tasks
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_download(args: argparse.Namespace) -> int:
    catalog = _load_catalog(args)
    out_dir = Path(args.out).resolve()
    state_dir = Path(args.state_dir).resolve() if args.state_dir else (out_dir / ".c3stools_state")

    if args.spec:
        overrides = {
            "centres": args.centres,
            "years": args.years,
            "months": args.months,
            "systems": args.systems,
            "system_policy": args.system_policy if args.system_policy_set else None,
            "format": args.format,
            "bundle": args.bundle if args.bundle_set else None,
            "layout": args.layout if args.layout_set else None,
            "area": args.area,
        }
        plan = plan_from_spec(catalog, Path(args.spec), out_dir=out_dir, overrides=overrides)
    else:
        preset = PRESETS[args.preset] if args.preset else None
        streams = resolve_stream_tokens(
            args.streams,
            preset_name=args.preset,
            frequency=args.frequency,
            domain=args.domain,
        )
        centres = parse_centres(args.centres or "ecmwf")
        years = parse_int_ranges(args.years or "2024")
        months = parse_int_ranges(args.months or "1-12")

        vars_text = args.vars or (preset.vars if preset else None)
        if not vars_text:
            raise ValueError("specify --vars (or select a --preset)")

        products_raw = args.products or (preset.products if preset else None)
        products = expand_csv(products_raw) if products_raw else None

        levels = [str(x) for x in parse_int_ranges(args.levels)] if args.levels else None

        lm_raw = args.lead_months or (preset.lead_months if preset else None)
        lead_months = parse_int_ranges(lm_raw) if lm_raw else None

        lh_raw = args.lead_hours or (preset.lead_hours if (preset and preset.lead_hours) else "daily")
        init_days = args.init_days or (preset.init_days if (preset and preset.init_days) else "auto")
        area = [float(x) for x in expand_csv(args.area)] if args.area else None

        plan = build_plan(
            catalog,
            streams=streams,
            centres=centres,
            years=years,
            months=months,
            vars_text=vars_text,
            out_dir=out_dir,
            products=products,
            systems=args.systems,
            system_policy=args.system_policy,
            levels=levels,
            lead_months=lead_months,
            lead_hours=lh_raw,
            init_days=init_days,
            fmt=args.format,
            bundle=args.bundle,
            layout=args.layout,
            max_vars_per_request=args.max_vars,
            max_lead_hours_per_request=args.max_lead_hours,
            area=area,
        )

    _print_plan_summary(plan, out_dir=out_dir)

    if args.dump_plan:
        _dump_plan_json(plan, Path(args.dump_plan))
        print(f"Wrote plan JSON -> {args.dump_plan}")

    if args.dry_run:
        return EXIT_OK

    if not plan.tasks:
        print("No valid tasks matched the constraints; nothing to download.")
        return EXIT_OK

    lock = SingleInstanceLock(state_dir / "c3stools.lock")
    if not lock.acquire():
        print(
            f"ERROR: another C3STools download process holds {lock.path}. "
            "C3STools enforces strict serial execution (1 active CDS job at a time).",
            file=sys.stderr,
        )
        return EXIT_LOCKED

    try:
        state = StateStore(state_dir)
        cooldown_mins = tuple(int(x) for x in expand_csv(args.cooldown_mins))
        engine = DownloadEngine(
            state,
            poll_start=args.poll_start,
            poll_max=args.poll_max,
            cooldown_mins=cooldown_mins,
            max_cooldown_strikes=args.max_cooldown_strikes,
            inter_task_sleep=args.inter_task_sleep,
            adopt=not args.no_adopt,
        )
        return engine.run(plan.tasks, limit=args.limit)
    finally:
        lock.release()


def cmd_inspect(args: argparse.Namespace) -> int:
    catalog = _load_catalog(args)
    topic = args.topic

    if topic == "streams":
        print(f"{'STREAM':<20} {'FREQ':<8} {'VARS':>4}  {'YEARS':<11} {'FORMATS':<13} DESCRIPTION")
        print("-" * 100)
        for stream, spec in STREAMS.items():
            s = catalog.summary(stream)
            fmts = ",".join(spec.formats)
            print(
                f"{stream:<20} {spec.frequency:<8} {s['variable_count']:>4}  "
                f"{s['year_min']}-{s['year_max']}  {fmts:<13} {spec.description}"
            )
        return EXIT_OK

    if topic == "centres":
        stream = args.stream or "monthly-single"
        s = catalog.summary(stream)
        print(f"Centres in stream `{stream}` (catalog {catalog.generated_utc}):")
        print(f"{'CENTRE':<14} {'SYSTEMS (oldest -> newest)':<34} {'LATEST':<8} {'YEARS':<11} {'VARS':>4}")
        print("-" * 78)
        for c in ALL_CENTRES:
            cm = s["centres"].get(c)
            if not cm:
                print(f"{c:<14} {'—':<34} {'—':<8} {'—':<11} {0:>4}")
                continue
            ordered = catalog.ordered_systems(stream, c)
            latest = ordered[-1]
            vcount = cm["systems"][latest]["variable_count"]
            print(
                f"{c:<14} {', '.join(ordered):<34} {latest:<8} "
                f"{cm['year_min']}-{cm['year_max']}  {vcount:>4}"
            )
        return EXIT_OK

    if topic == "presets":
        print(f"{'PRESET':<26} {'STREAM':<20} {'PRODUCT':<15} DESCRIPTION")
        print("-" * 105)
        for p in PRESETS.values():
            print(
                f"{p.name:<26} {','.join(p.streams):<20} {(p.products or 'auto'):<15} {p.description}"
            )
        return EXIT_OK

    if topic == "groups":
        print(f"{'GROUP':<16} EXPANDS TO")
        print("-" * 60)
        for k, v in VAR_GROUPS.items():
            print(f"{k:<16} {v}")
        return EXIT_OK

    if topic == "vars":
        stream = args.stream
        if not stream or stream not in STREAMS:
            raise ValueError(f"specify a valid stream: {', '.join(STREAMS)}")
        s = catalog.summary(stream)
        table = ALIASES[stream]
        if args.centre:
            c = args.centre.lower()
            cm = s["centres"].get(c)
            if not cm:
                raise ValueError(f"centre {c!r} is not present in {stream}")
            latest = catalog.ordered_systems(stream, c)[-1]
            vlist = cm["systems"][latest]["variables"]
            header = f"Variables in `{stream}` for `{c}` (latest system {latest}, n={len(vlist)}):"
        else:
            vlist = s["variables"]
            header = f"Variables in `{stream}` (n={len(vlist)}):"
        print(header)
        print(f"{'ALIAS':<10} OFFICIAL CDS VARIABLE NAME")
        print("-" * 64)
        for v in vlist:
            alias = table.reverse.get(v, "-")
            print(f"{alias:<10} {v}")
        if "levels" in s:
            print(f"\nPressure levels (hPa): {', '.join(s['levels'])}")
        return EXIT_OK

    if topic == "coverage":
        stream = args.stream
        if not stream or stream not in STREAMS:
            raise ValueError(f"specify a valid stream: {', '.join(STREAMS)}")
        s = catalog.summary(stream)
        centres = [args.centre.lower()] if args.centre else list(ALL_CENTRES)
        print(f"Coverage for `{stream}` ({STREAMS[stream].dataset}):")
        for c in centres:
            cm = s["centres"].get(c)
            if not cm:
                print(f"  {c}: not present")
                continue
            print(f"  {c} ({CENTRE_LABELS[c]}):")
            for sys_id in catalog.ordered_systems(stream, c):
                sm = cm["systems"][sys_id]
                extras: list[str] = []
                if "products" in sm:
                    extras.append("products=" + ",".join(sm["products"]))
                if "levels" in sm:
                    extras.append(f"levels={len(sm['levels'])}")
                if "lead_months" in sm:
                    extras.append(f"lm={sm['lead_months'][0]}-{sm['lead_months'][-1]}")
                if "lead_hours" in sm:
                    lh = sm["lead_hours"]
                    extras.append(f"lh={lh['min']}-{lh['max']}h(n={lh['count']})")
                if "days" in sm:
                    extras.append(f"days={len(sm['days'])}")
                print(
                    f"    sys={sys_id:<4} {sm['year_min']}-{sm['year_max']} "
                    f"({sm['year_count']:2d} yrs, {sm['variable_count']:2d} vars)  "
                    + "  ".join(extras)
                )
        return EXIT_OK

    raise ValueError(f"unknown inspect topic {topic!r}")


def cmd_catalog(args: argparse.Namespace) -> int:
    action = args.action
    if action == "info":
        cat = _load_catalog(args)
        print(f"Catalog file : {cat.catalog_path}")
        print(f"Bundled      : {cat.is_bundled}")
        print(f"Schema       : {cat.data.get('schema')}")
        print(f"Generated UTC: {cat.generated_utc}")
        print(f"Datasets     : {len(cat.data.get('datasets', {}))}")
        return EXIT_OK

    if action == "verify":
        cat = _load_catalog(args)
        ok_all = True
        for stream, ok, detail in cat.verify_integrity():
            status = "OK" if ok else "FAIL"
            print(f"[{status:4s}] {stream:<20} {detail}")
            if not ok:
                ok_all = False
        return EXIT_OK if ok_all else EXIT_FAILED

    if action == "refresh":
        if args.in_place:
            out_dir = BUNDLED_DATA_DIR
        elif args.out_dir:
            out_dir = Path(args.out_dir)
        else:
            out_dir = user_cache_catalog_dir()
        refresh_catalog(
            out_dir=out_dir,
            from_dir=Path(args.from_dir) if args.from_dir else None,
            timeout=args.timeout,
            verbose=True,
        )
        return EXIT_OK

    raise ValueError(f"unknown catalog action {action!r}")


def cmd_verify(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if args.state_file:
        results = verify_directory(target, state_path=Path(args.state_file))
    elif target.is_file():
        results = [verify_artifact(target)]
    elif target.is_dir():
        results = verify_directory(target)
    else:
        print(f"ERROR: path not found: {target}", file=sys.stderr)
        return EXIT_FAILED

    if not results:
        print(f"No GRIB/NetCDF/ZIP artifacts found under {target}")
        return EXIT_OK

    ok_n = sum(1 for r in results if r.ok)
    bad_n = len(results) - ok_n
    for r in results:
        if not r.ok or args.verbose:
            tag = "OK" if r.ok else "BAD"
            print(f"[{tag:3s}] {r.kind:<12} {fmt_bytes(r.size):>10}  {r.path}  ({r.detail})")
    print(f"Verified {len(results)} file(s): {ok_n} ok, {bad_n} failed.")
    return EXIT_OK if bad_n == 0 else EXIT_FAILED


def cmd_doc(args: argparse.Namespace) -> int:
    cat = _load_catalog(args)
    out = Path(args.out)
    write_catalog_markdown(cat, out)
    print(f"Wrote {out} (from catalog {cat.generated_utc})")
    return EXIT_OK


class _TrackSetAction(argparse.Action):
    """Store value and mark ``<dest>_set = True`` so spec overrides know explicit CLI flags."""

    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, values)
        setattr(namespace, f"{self.dest}_set", True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="c3s",
        description="C3STools — Offline-first, constraint-verified Copernicus C3S seasonal forecast toolkit.",
    )
    p.add_argument("-V", "--version", action="version", version=f"c3stools {__version__}")

    sub = p.add_subparsers(dest="command", required=True)

    cat_opts = argparse.ArgumentParser(add_help=False)
    cat_opts.add_argument("--catalog-dir", default=None, help="Custom catalog directory")
    cat_opts.add_argument("--bundled", action="store_true", help="Force bundled catalog snapshot")

    dl = sub.add_parser(
        "download",
        parents=[cat_opts],
        help="Plan (dry-run) or execute serial C3S seasonal forecast downloads",
    )
    dl.add_argument("--spec", default=None, help="Declarative JSON batch spec file")
    dl.add_argument("--preset", choices=list(PRESETS.keys()), default=None, help="Built-in preset")
    dl.add_argument("--streams", default=None, help="Comma-separated streams or aliases (monthly, daily, all, ...)")
    dl.add_argument("--frequency", choices=["monthly", "daily"], default=None, help="Filter streams by frequency")
    dl.add_argument("--domain", choices=["atmosphere", "ocean", "anomaly"], default=None, help="Filter streams by domain")
    dl.add_argument("--centres", default=None, help="Comma-separated centres or 'all' (default: ecmwf)")
    dl.add_argument("--years", default=None, help="Year range(s), e.g. '1993-2025' or '2020,2024-2025'")
    dl.add_argument("--months", default=None, help="Month range(s), e.g. '1-12' or '5,11'")
    dl.add_argument("--vars", default=None, help="Variable aliases, groups (core, flux, p4, ocean-core), or 'all'")
    dl.add_argument("--levels", default=None, help="Pressure levels in hPa for bare pressure vars, e.g. '500,850'")
    dl.add_argument("--products", default=None, help="Override product_type / forecast_type (comma-separated)")
    dl.add_argument("--systems", default=None, help="Pin system(s), e.g. '51' or 'ecmwf:51,cmcc:4,ukmo:604'")
    dl.add_argument(
        "--system-policy",
        choices=["consistent", "latest"],
        default="consistent",
        action=_TrackSetAction,
        help="System version selection policy (default: consistent)",
    )
    dl.set_defaults(system_policy_set=False)
    dl.add_argument("--lead-months", default=None, help="Lead months, e.g. '1-6'")
    dl.add_argument("--lead-hours", default=None, help="Daily lead hours: 'daily' (24h), 'all', or '24-720:24'")
    dl.add_argument("--init-days", default=None, help="Daily init days: 'auto' (1st), 'all', or '1,9,17,25'")
    dl.add_argument("--format", choices=["grib", "netcdf"], default=None, help="Output format (default: stream native)")
    dl.add_argument(
        "--bundle",
        choices=["month", "year"],
        default="month",
        action=_TrackSetAction,
        help="Time bundling per CDS request for monthly streams (default: month)",
    )
    dl.set_defaults(bundle_set=False)
    dl.add_argument(
        "--layout",
        choices=["centre", "stream"],
        default="centre",
        action=_TrackSetAction,
        help="Directory tree hierarchy (default: centre)",
    )
    dl.set_defaults(layout_set=False)
    dl.add_argument("--area", default=None, help="Geographic subset 'N,W,S,E' (e.g. '90,-180,50,180')")
    dl.add_argument("--max-vars", type=int, default=None, help="Max variables bundled per CDS request")
    dl.add_argument("--max-lead-hours", type=int, default=24, help="Max daily lead hours per request (default: 24)")
    dl.add_argument("--out", default="./c3s_data", help="Output root directory (default: ./c3s_data)")
    dl.add_argument("--state-dir", default=None, help="State & lock directory (default: <out>/.c3stools_state)")
    dl.add_argument("--dry-run", action="store_true", help="Plan and estimate offline without calling CDS")
    dl.add_argument("--dump-plan", default=None, help="Write planned CDS requests to a JSON file")
    dl.add_argument("--limit", type=int, default=None, help="Stop after executing at most N pending tasks")
    dl.add_argument("--no-adopt", action="store_true", help="Disable adopting prior in-flight CDS job IDs")
    dl.add_argument("--poll-start", type=int, default=10, help="Initial poll interval in seconds (default: 10)")
    dl.add_argument("--poll-max", type=int, default=60, help="Maximum poll interval in seconds (default: 60)")
    dl.add_argument("--cooldown-mins", default="30,60,180,360", help="Stepped cooldown ladder in minutes")
    dl.add_argument("--max-cooldown-strikes", type=int, default=4, help="Abort after N consecutive cooldowns")
    dl.add_argument("--inter-task-sleep", type=float, default=5.0, help="Pause between completed tasks in seconds")
    dl.set_defaults(func=cmd_download)

    ins = sub.add_parser("inspect", parents=[cat_opts], help="Explore C3S streams, centres, variables, and coverage offline")
    ins.add_argument(
        "topic",
        choices=["streams", "centres", "presets", "groups", "vars", "coverage"],
        help="What to inspect",
    )
    ins.add_argument("stream", nargs="?", default=None, help="Stream name (required for vars/coverage)")
    ins.add_argument("--centre", default=None, help="Filter by centre")
    ins.set_defaults(func=cmd_inspect)

    cat = sub.add_parser("catalog", parents=[cat_opts], help="Inspect, verify, or refresh the frozen CDS capability catalog")
    cat.add_argument("action", choices=["info", "verify", "refresh"], help="Catalog action")
    cat.add_argument("--out-dir", default=None, help="Target directory for `refresh` (default: user cache)")
    cat.add_argument("--in-place", action="store_true", help="Overwrite bundled package data during `refresh`")
    cat.add_argument("--from-dir", default=None, help="Rebuild catalog offline from local constraints directory")
    cat.add_argument("--timeout", type=int, default=120, help="HTTP timeout in seconds for online refresh")
    cat.set_defaults(func=cmd_catalog)

    ver = sub.add_parser("verify", help="Verify downloaded GRIB, NetCDF, or ZIP artifacts offline")
    ver.add_argument("path", help="File or directory to verify")
    ver.add_argument("--state-file", default=None, help="Verify all 'done' targets recorded in a state.json")
    ver.add_argument("-v", "--verbose", action="store_true", help="Print status for every verified file")
    ver.set_defaults(func=cmd_verify)

    doc = sub.add_parser("doc", parents=[cat_opts], help="Render docs/CATALOG.md from the active catalog")
    doc.add_argument("--out", default="docs/CATALOG.md", help="Output Markdown path")
    doc.set_defaults(func=cmd_doc)

    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_FAILED
