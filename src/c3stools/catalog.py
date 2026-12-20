"""Offline capability catalog and CDS catalogue constraints management.

The catalog is built from Copernicus CDS catalogue constraints
(``/api/catalogue/v1/collections/<dataset>/constraints.json``) and ships
compressed inside ``c3stools/data/``. Planning, coverage queries, and dry-run
sizing operate 100% offline against this catalog without touching the CDS API.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .registry import (
    ALL_CENTRES,
    CATALOG_SCHEMA,
    STREAMS,
    SUPPORTED_CATALOG_SCHEMAS,
    StreamSpec,
    system_sort_key,
)

CATALOGUE_ROOT = "https://cds.climate.copernicus.eu/api/catalogue/v1"
PROCESS_ROOT = "https://cds.climate.copernicus.eu/api/retrieve/v1"
USER_AGENT = "c3stools-catalog/1.0 (+https://cds.climate.copernicus.eu)"

BUNDLED_DATA_DIR = Path(__file__).resolve().parent / "data"


def user_cache_catalog_dir() -> Path:
    """Default writable location for user-refreshed catalogs."""
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg) / "c3stools" / "catalog"
    return Path.home() / ".cache" / "c3stools" / "catalog"


def _read_json_any(path: Path) -> Any:
    """Read either ``.json.gz`` or plain ``.json``."""
    raw = path.read_bytes()
    if path.suffix == ".gz" or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def _find_catalog_file(directory: Path) -> Path | None:
    for name in ("c3s_catalog.json.gz", "c3s_catalog.json"):
        p = directory / name
        if p.is_file():
            return p
    return None


def resolve_catalog_dir(
    catalog_dir: str | Path | None = None,
    *,
    prefer_bundled: bool = False,
) -> Path:
    """Resolve active catalog directory (explicit -> env -> fresher user cache -> bundled)."""
    if catalog_dir is not None:
        p = Path(catalog_dir)
        if _find_catalog_file(p) is None:
            raise FileNotFoundError(f"no c3s_catalog.json(.gz) found in {p}")
        return p

    env_dir = os.environ.get("C3STOOLS_CATALOG_DIR")
    if env_dir:
        p = Path(env_dir)
        if _find_catalog_file(p) is None:
            raise FileNotFoundError(
                f"C3STOOLS_CATALOG_DIR={p} does not contain c3s_catalog.json(.gz)"
            )
        return p

    bundled_file = _find_catalog_file(BUNDLED_DATA_DIR)
    if not prefer_bundled:
        cache_dir = user_cache_catalog_dir()
        cache_file = _find_catalog_file(cache_dir)
        if cache_file is not None:
            if bundled_file is None:
                return cache_dir
            try:
                cache_utc = str(_read_json_any(cache_file).get("generated_utc", ""))
                bundled_utc = str(_read_json_any(bundled_file).get("generated_utc", ""))
                if cache_utc >= bundled_utc:
                    return cache_dir
            except Exception:
                pass

    if bundled_file is None:
        raise FileNotFoundError(
            f"bundled catalog missing in {BUNDLED_DATA_DIR}; run `c3s catalog refresh`"
        )
    return BUNDLED_DATA_DIR


class Catalog:
    """In-memory handle to ``c3s_catalog.json(.gz)`` and its 7 constraint tables."""

    def __init__(self, catalog_dir: str | Path | None = None, *, prefer_bundled: bool = False):
        self.root = resolve_catalog_dir(catalog_dir, prefer_bundled=prefer_bundled)
        cat_file = _find_catalog_file(self.root)
        assert cat_file is not None
        self.catalog_path = cat_file
        self.data: dict[str, Any] = _read_json_any(cat_file)
        schema = self.data.get("schema")
        if schema not in SUPPORTED_CATALOG_SCHEMAS:
            raise ValueError(
                f"unsupported catalog schema {schema!r} in {cat_file}; "
                f"expected one of {SUPPORTED_CATALOG_SCHEMAS}"
            )
        self._constraints_cache: dict[str, list[dict[str, list[str]]]] = {}

    @property
    def is_bundled(self) -> bool:
        try:
            return self.root.resolve() == BUNDLED_DATA_DIR.resolve()
        except OSError:
            return False

    @property
    def generated_utc(self) -> str:
        return str(self.data.get("generated_utc", "unknown"))

    def dataset_meta(self, stream: str) -> dict[str, Any]:
        spec = STREAMS[stream]
        ds = spec.dataset
        if ds not in self.data.get("datasets", {}):
            raise KeyError(f"dataset {ds!r} missing from catalog {self.catalog_path}")
        return self.data["datasets"][ds]

    def summary(self, stream: str) -> dict[str, Any]:
        return self.dataset_meta(stream)["summary"]

    def year_max_map(self, stream: str, centre: str) -> dict[str, int]:
        """Return ``{system_id: year_max}`` for ``(stream, centre)`` from catalog summary."""
        cm = self.summary(stream).get("centres", {}).get(centre, {})
        return {
            str(s): int(sm.get("year_max", 0))
            for s, sm in cm.get("systems", {}).items()
        }

    def ordered_systems(self, stream: str, centre: str) -> list[str]:
        """Return all systems for ``(stream, centre)`` sorted oldest -> newest."""
        ymap = self.year_max_map(stream, centre)
        return sorted(
            ymap.keys(),
            key=lambda s: system_sort_key(centre, s, year_max_map=ymap),
        )

    def constraints(self, stream: str) -> list[dict[str, list[str]]]:
        """Lazy-load raw CDS constraints rows for ``stream``."""
        if stream in self._constraints_cache:
            return self._constraints_cache[stream]
        meta = self.dataset_meta(stream)
        rel = meta["constraints"]["file"]
        candidates = [
            self.root / rel,
            self.root / (rel + ".gz"),
            self.root / rel.removesuffix(".gz"),
            self.root / "constraints" / f"{STREAMS[stream].dataset}.json.gz",
            self.root / "constraints" / f"{STREAMS[stream].dataset}.json",
            self.root / "c3s_constraints" / f"{STREAMS[stream].dataset}.json",
        ]
        found: Path | None = None
        for cand in candidates:
            if cand.is_file():
                found = cand
                break
        if found is None:
            raise FileNotFoundError(
                f"constraints file for {stream} not found under {self.root} (expected {rel})"
            )
        rows = _read_json_any(found)
        self._constraints_cache[stream] = rows
        return rows

    def verify_integrity(self) -> list[tuple[str, bool, str]]:
        """Check presence and canonical SHA-256 of every constraints table."""
        results: list[tuple[str, bool, str]] = []
        for stream in STREAMS:
            meta = self.dataset_meta(stream)
            expected = meta["constraints"].get("sha256", "")
            try:
                rows = self.constraints(stream)
                canonical = json.dumps(
                    rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
                actual = hashlib.sha256(canonical).hexdigest()
                if expected and actual != expected:
                    rel = self.root / meta["constraints"]["file"]
                    raw_ok = rel.is_file() and hashlib.sha256(rel.read_bytes()).hexdigest() == expected
                    if raw_ok:
                        results.append((stream, True, f"{len(rows)} rows (v1 sha ok)"))
                    else:
                        results.append((stream, False, f"sha256 mismatch ({actual[:12]} != {expected[:12]})"))
                else:
                    results.append((stream, True, f"{len(rows)} rows"))
            except Exception as exc:
                results.append((stream, False, str(exc)))
        return results


def summarize_constraints(rows: list[dict[str, list[str]]], spec: StreamSpec) -> dict[str, Any]:
    """Summarize raw CDS constraints rows into fast lookup tables."""
    centres: dict[str, Any] = {}
    all_vars: set[str] = set()
    all_products: set[str] = set()
    all_levels: set[str] = set()
    all_lead_months: set[int] = set()
    all_lead_hours: set[int] = set()
    all_years: set[int] = set()
    by_centre: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "systems": defaultdict(
                lambda: {
                    "years": set(),
                    "months": set(),
                    "variables": set(),
                    "products": set(),
                    "levels": set(),
                    "lead_months": set(),
                    "lead_hours": set(),
                    "days": set(),
                }
            )
        }
    )

    for r in rows:
        vs = r.get("variable") or []
        ys = [int(y) for y in (r.get("year") or [])]
        ms = r.get("month") or []
        ds = r.get("day") or []
        lvs = r.get("pressure_level") or []
        lms = [int(x) for x in (r.get("leadtime_month") or [])]
        lhs = [int(x) for x in (r.get("leadtime_hour") or [])]
        prods = (r.get(spec.product_input) or []) if spec.product_input else []

        all_vars.update(vs)
        all_years.update(ys)
        all_products.update(prods)
        all_levels.update(lvs)
        all_lead_months.update(lms)
        all_lead_hours.update(lhs)

        for c in r.get("originating_centre") or []:
            for s in r.get("system") or []:
                cell = by_centre[c]["systems"][s]
                cell["years"].update(ys)
                cell["months"].update(ms)
                cell["variables"].update(vs)
                cell["products"].update(prods)
                cell["levels"].update(lvs)
                cell["lead_months"].update(lms)
                cell["lead_hours"].update(lhs)
                cell["days"].update(ds)

    for c in sorted(by_centre, key=lambda x: (ALL_CENTRES.index(x) if x in ALL_CENTRES else 99, x)):
        s_out: dict[str, Any] = {}
        raw_sys = by_centre[c]["systems"]
        ymap = {s: max(v["years"]) for s, v in raw_sys.items() if v["years"]}
        for s in sorted(raw_sys, key=lambda x: system_sort_key(c, x, year_max_map=ymap)):
            v = raw_sys[s]
            ys_sorted = sorted(v["years"])
            lhs_sorted = sorted(v["lead_hours"])
            entry: dict[str, Any] = {
                "year_min": ys_sorted[0] if ys_sorted else None,
                "year_max": ys_sorted[-1] if ys_sorted else None,
                "year_count": len(ys_sorted),
                "months": sorted(v["months"]),
                "variable_count": len(v["variables"]),
                "variables": sorted(v["variables"]),
            }
            if v["products"]:
                entry["products"] = sorted(v["products"])
            if v["levels"]:
                entry["levels"] = sorted(v["levels"], key=lambda x: int(x) if x.isdigit() else 99999)
            if v["lead_months"]:
                entry["lead_months"] = sorted(v["lead_months"])
            if lhs_sorted:
                steps = sorted({b - a for a, b in zip(lhs_sorted, lhs_sorted[1:])})
                entry["lead_hours"] = {
                    "min": lhs_sorted[0],
                    "max": lhs_sorted[-1],
                    "count": len(lhs_sorted),
                    "steps": steps[:6],
                }
            if v["days"]:
                entry["days"] = sorted(v["days"])
            s_out[s] = entry
        centres[c] = {
            "systems": s_out,
            "latest_system": list(s_out.keys())[-1] if s_out else None,
            "year_min": min(v["year_min"] for v in s_out.values() if v["year_min"] is not None),
            "year_max": max(v["year_max"] for v in s_out.values() if v["year_max"] is not None),
        }

    out: dict[str, Any] = {
        "rows": len(rows),
        "centres": centres,
        "variables": sorted(all_vars),
        "variable_count": len(all_vars),
        "year_min": min(all_years) if all_years else None,
        "year_max": max(all_years) if all_years else None,
    }
    if all_products:
        out["products"] = sorted(all_products)
    if all_levels:
        out["levels"] = sorted(all_levels, key=lambda x: int(x) if x.isdigit() else 99999)
    if all_lead_months:
        out["lead_months"] = sorted(all_lead_months)
    if all_lead_hours:
        lhs = sorted(all_lead_hours)
        out["lead_hours"] = {"min": lhs[0], "max": lhs[-1], "count": len(lhs)}
    return out


def _http_get_json(url: str, timeout: int = 120, retries: int = 3) -> Any:
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"GET {url} failed after {retries} attempts: {last_err}")


def _write_gzip_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(gzip.compress(payload, compresslevel=9, mtime=0))
    tmp.replace(path)


def refresh_catalog(
    out_dir: str | Path | None = None,
    *,
    from_dir: str | Path | None = None,
    timeout: int = 120,
    verbose: bool = True,
) -> Path:
    """Refresh ``c3s_catalog.json.gz`` and all 7 constraints from live CDS API or ``from_dir``."""
    target_dir = Path(out_dir) if out_dir is not None else user_cache_catalog_dir()
    cdir = target_dir / "constraints"
    cdir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    datasets_out: dict[str, Any] = {}

    for stream, spec in STREAMS.items():
        ds = spec.dataset
        col_url = f"{CATALOGUE_ROOT}/collections/{ds}"
        if from_dir is not None:
            fdir = Path(from_dir)
            cand = None
            for p in (fdir / f"{ds}.json.gz", fdir / f"{ds}.json"):
                if p.is_file():
                    cand = p
                    break
            if cand is None:
                raise FileNotFoundError(f"missing constraints for {ds} in {fdir}")
            rows = _read_json_any(cand)
            title = spec.description
            constraints_url = f"{col_url}/constraints.json"
            if verbose:
                print(f"[local] {stream:20s}  rows={len(rows)}")
        else:
            if verbose:
                print(f"[fetch] {stream:20s}  {ds} ...", flush=True)
            col = _http_get_json(col_url, timeout=timeout)
            title = str(col.get("title") or spec.description)
            constraints_url = None
            for link in col.get("links") or []:
                if link.get("rel") == "constraints":
                    constraints_url = link.get("href")
                    break
            if not constraints_url:
                constraints_url = f"{col_url}/constraints.json"
            rows = _http_get_json(constraints_url, timeout=timeout)

        canonical = json.dumps(
            rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        sha = hashlib.sha256(canonical).hexdigest()
        rel_gz = f"constraints/{ds}.json.gz"
        _write_gzip_atomic(target_dir / rel_gz, canonical)

        summary = summarize_constraints(rows, spec)
        datasets_out[ds] = {
            "stream": stream,
            "title": title,
            "frequency": spec.frequency,
            "component": spec.component,
            "level_type": spec.level_type,
            "has_levels": spec.has_levels,
            "lead_input": spec.lead_input,
            "product_input": spec.product_input,
            "formats": list(spec.formats),
            "default_product": spec.default_product,
            "constraints": {
                "url": constraints_url,
                "file": rel_gz,
                "sha256": sha,
                "fetched_utc": now,
                "rows": len(rows),
            },
            "summary": summary,
        }

    catalog_doc = {
        "schema": CATALOG_SCHEMA,
        "generated_utc": now,
        "catalogue_root": CATALOGUE_ROOT,
        "process_root": PROCESS_ROOT,
        "notes": (
            "Frozen capability catalog derived from Copernicus CDS catalogue constraints. "
            "Download tasks are planned offline from these constraints; C3S seasonal data "
            "are produced on demand via the CDS retrieve API."
        ),
        "datasets": datasets_out,
    }
    cat_bytes = (json.dumps(catalog_doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    out_file = target_dir / "c3s_catalog.json.gz"
    _write_gzip_atomic(out_file, cat_bytes)
    if verbose:
        print(f"Wrote {out_file} ({out_file.stat().st_size / 1024:.1f} KiB)")
    return out_file
