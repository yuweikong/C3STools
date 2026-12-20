# C3STools

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**English** | [中文文档](README_zh.md) | [Capability Catalog](docs/CATALOG.md)

**C3STools** is an offline-first, constraint-verified command-line toolkit and Python library for planning, downloading, and verifying **Copernicus Climate Data Store (CDS) C3S Seasonal Forecast** datasets across all **7 official streams** and all **9 operational centres**.

Instead of discovering invalid centre/system/variable/year combinations through slow failed CDS API calls, C3STools ships a compressed snapshot of the official CDS catalogue constraints (`135 KiB`), builds exact download plans completely offline, and executes requests through a strictly serial, resumable, queue-polite engine.

---

## Why C3STools?

* **100% offline planning & sizing**: Every task is validated against official CDS constraints before a single API request is sent. Dry-run any multi-model query in under a second with task counts, selected systems, skipped cells, and estimated disk size.
* **All 7 C3S seasonal datasets, 9 centres**: Unified interface covering monthly single-level, monthly pressure-level, monthly ocean, post-processed anomalies, and subdaily/daily original data across `ecmwf`, `ukmo`, `meteo_france`, `dwd`, `cmcc`, `ncep`, `jma`, `eccc`, and `bom`.
* **Consistent system-version selection**: Defaults to `--system-policy consistent` (locks each centre to the newest single system spanning the requested window, correctly ranking non-monotonic IDs such as CMCC `3 < 35 < 4`) with explicit per-centre overrides (`--systems ecmwf:51,cmcc:4,ukmo:604`).
* **Hard-serial, account-safe downloads**: Enforces a cross-platform single-instance lock (`1` active CDS job at a time), reuses verified local files, adopts in-flight CDS jobs after `Ctrl+C` or crashes, applies a stepped cooldown ladder on HTTP 429 / queue pressure, and aborts immediately on `401`/`403`/licence errors.
* **Built-in artifact verification**: Validates GRIB (walks every message via section-0 length + `7777` trailer), NetCDF-3/4, and ZIP-wrapped NetCDF containers before atomically moving `.part` files into place.
* **Declarative batch specs**: Run multi-stream, multi-model benchmarks from version-controlled JSON files (`--spec`).

---

## Installation

```bash
git clone https://github.com/yuweikong/C3STools.git
cd C3STools
pip install -e .
```

Optional development extra:

```bash
# Development / test dependencies
pip install -e ".[dev]"
```

### CDS Credentials

Offline inspection, planning (`--dry-run`), and verification require **no credentials**. For online downloads, configure `~/.cdsapirc` (or `CDSAPI_URL` + `CDSAPI_KEY`):

```ini
url: https://cds.climate.copernicus.eu/api
key: <YOUR-CDS-PERSONAL-ACCESS-TOKEN>
```

> Make sure you have accepted the C3S seasonal forecast terms of use on the [Copernicus CDS portal](https://cds.climate.copernicus.eu/) for each dataset you intend to download.

---

## Quick Start

### 1. Explore Available Data Offline

```bash
# List all 7 C3S seasonal streams
c3s inspect streams

# Check centres, systems (oldest -> newest), and year coverage
c3s inspect centres
c3s inspect coverage monthly-ocean

# List short variable aliases, variable groups, and built-in presets
c3s inspect vars monthly-single --centre ecmwf
c3s inspect presets
c3s inspect groups
```

### 2. Plan & Estimate Offline (`--dry-run`)

```bash
# Multi-model monthly core 6 variables (t2m, msl, u10, v10, sst, sic), ensemble mean
c3s download \
  --preset monthly-core-ensmean \
  --centres ecmwf,cmcc,dwd,meteo_france,ukmo \
  --years 2017-2025 --months 1-12 \
  --out ./c3s_data --dry-run

# Monthly pressure levels using --levels expansion
c3s download \
  --streams monthly-pressure \
  --centres ecmwf,cmcc \
  --vars z,t,u,v --levels 500,850 \
  --years 2020-2025 --months 1-12 \
  --bundle year --out ./c3s_data --dry-run

# Daily Arctic SST & sea ice cover (24h lead steps, 1st-of-month init)
c3s download \
  --preset daily-ocean-surface \
  --centres ecmwf \
  --years 2024-2025 --months 5,11 \
  --lead-hours 24-720:24 --area 90,-180,55,180 \
  --out ./c3s_data --dry-run
```

### 3. Execute Resumable Serial Downloads

Remove `--dry-run` when the plan looks right. Use `--limit N` for a small smoke test first:

```bash
c3s download \
  --preset monthly-core-ensmean \
  --centres ecmwf,cmcc \
  --years 2024-2025 --months 1-12 \
  --out ./c3s_data --limit 2
```

Re-running the exact same command skips already verified files and adopts any previously interrupted CDS job automatically.

### 4. Run Multi-Stream Batch Specs

```bash
c3s download --spec examples/monthly_multimodel_core.json --out ./c3s_data --dry-run
c3s download --spec examples/daily_polar_seaice.json --years 2025 --out ./c3s_data --dry-run
```

### 5. Verify Downloaded Artifacts & Refresh the Catalog

```bash
# Verify every GRIB / NetCDF / ZIP file under a directory (or via state.json)
c3s verify ./c3s_data
c3s verify ./c3s_data --state-file ./c3s_data/.c3stools_state/state.json -v

# Check or refresh the frozen CDS capability catalog
c3s catalog info
c3s catalog verify
c3s catalog refresh          # writes updated snapshot to ~/.cache/c3stools/catalog
c3s doc --out docs/CATALOG.md
```

---

## Supported Streams

| Stream | CDS Dataset | Frequency | Native Format | Notes |
|---|---|---|---|---|
| `monthly-single` | `seasonal-monthly-single-levels` | monthly | `grib`, `netcdf` | 38 single-level vars (`monthly_mean`, `ensemble_mean`, `hindcast_climate_mean`) |
| `monthly-pressure` | `seasonal-monthly-pressure-levels` | monthly | `grib`, `netcdf` | `z,t,q,u,v` across up to 12 pressure levels (10–1000 hPa) |
| `monthly-ocean` | `seasonal-monthly-ocean` | monthly | `netcdf` (zip) | 12 ocean/sea-ice vars (`mld`, `t20d`, `sss`, `zos`, `sit`, ...); auto `hindcast`/`forecast` |
| `monthly-pp-single` | `seasonal-postprocessed-single-levels` | monthly | `grib`, `netcdf` | Post-processed single-level anomalies (real-time period, 2017+) |
| `monthly-pp-pressure` | `seasonal-postprocessed-pressure-levels` | monthly | `grib`, `netcdf` | Post-processed pressure-level anomalies (real-time period, 2017+) |
| `daily-single` | `seasonal-original-single-levels` | daily | `grib`, `netcdf` | 6h/24h single-level members, including daily `sst`, `sic`, and static `lsm`/`orog` |
| `daily-pressure` | `seasonal-original-pressure-levels` | daily | `grib`, `netcdf` | 12h/24h pressure-level members (`z,t,q,u,v`) |

See [`docs/CATALOG.md`](docs/CATALOG.md) for the complete centre × system × variable matrix.

---

## Key CLI Options

| Flag | Default | Description |
|---|---|---|
| `--system-policy` | `consistent` | `consistent` locks each centre/product to the newest single system covering the full requested window (falling back to `latest` with a note if no single system spans all months); `latest` always selects the newest system per month |
| `--systems` | auto | Pin systems globally (`51`) or per centre (`ecmwf:51,cmcc:4,ukmo:604`) |
| `--bundle` | `month` | `month` (1 file per init month) or `year` (bundles months with identical variable coverage into 1 yearly request; monthly streams only) |
| `--layout` | `centre` | `centre`: `<centre>/system<NNN>/<stream>/<product>/<vars>/<year>/...`; `stream`: `<stream>/<product>/<centre>/system<NNN>/...` |
| `--init-days` | `auto` | Daily init days: `auto` (`01` or first available), `all`, or explicit list (`1,9,17,25`); encoded in filenames to prevent collisions |
| `--lead-hours` | `daily` | Daily lead hours: `daily` (24h multiples), `all`, or range/step (`24-720:24`); static `lsm`/`orog` automatically keep `0h` |
| `--cooldown-mins` | `30,60,180,360` | Stepped backoff ladder (minutes) on CDS HTTP 429 / queue saturation |

---

## Python API

```python
from pathlib import Path
from c3stools import Catalog, build_plan, DownloadEngine, StateStore

catalog = Catalog()
plan = build_plan(
    catalog,
    streams=["monthly-single"],
    centres=["ecmwf", "cmcc"],
    years=[2024, 2025],
    months=list(range(1, 13)),
    vars_text="core6",
    products=["ensemble_mean"],
    out_dir=Path("./c3s_data"),
)
print(f"{len(plan.tasks)} tasks, ~{plan.total_est_bytes / 1e6:.1f} MB")

# Execute serially when ready:
# engine = DownloadEngine(StateStore(Path("./c3s_data/.c3stools_state")))
# engine.run(plan.tasks)
```

---

## Exit Codes

| Code | Meaning |
|---|---|
| `0` | All planned tasks completed (or dry-run succeeded) |
| `1` | One or more tasks failed (or CLI validation / verification error) |
| `2` | Fatal authentication/licence error or cooldown strike limit reached |
| `3` | Another C3STools instance holds the state lock |
| `4` | Stopped early via `--limit` with remaining tasks pending |
| `130` | Interrupted by user (`Ctrl+C`); state and `job_id` preserved for adoption |

---

## Development & Testing

```bash
pytest -v
c3s catalog verify
```

## License

MIT License — see [LICENSE](LICENSE).
