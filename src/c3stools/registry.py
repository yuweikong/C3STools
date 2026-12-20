"""Static registry of C3S seasonal forecast streams, centres, variables, and presets.

All metadata in this module are pure Python constants with zero network or
third-party dependencies.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass
from typing import Iterable, Sequence

CATALOG_SCHEMA = "c3s-seasonal-catalog/v2"
SUPPORTED_CATALOG_SCHEMAS = ("c3s-seasonal-catalog/v1", "c3s-seasonal-catalog/v2")

ALL_CENTRES: tuple[str, ...] = (
    "ecmwf",
    "ukmo",
    "meteo_france",
    "dwd",
    "cmcc",
    "ncep",
    "jma",
    "eccc",
    "bom",
)

CENTRE_LABELS: dict[str, str] = {
    "ecmwf": "ECMWF (SEAS5 / SEAS5.1)",
    "ukmo": "UK Met Office (GloSea)",
    "meteo_france": "Meteo-France (System 5-9)",
    "dwd": "DWD (GCFS)",
    "cmcc": "CMCC (SPS3 / SPS3.5 / SPS4)",
    "ncep": "NCEP (CFSv2)",
    "jma": "JMA (CPS2 / CPS3 / CPS4)",
    "eccc": "ECCC (CanCM4i / CanESM5 / GEM-NEMO)",
    "bom": "BoM (ACCESS-S2)",
}

# Explicit chronological/version order per centre (oldest -> newest).
# Critical for centres whose system IDs are not monotonically ordered by integer
# value, notably CMCC where system 4 (SPS4, 2025-2026) supersedes 35 (SPS3.5).
SYSTEM_ORDER: dict[str, tuple[str, ...]] = {
    "ecmwf": ("4", "5", "51"),
    "ukmo": ("12", "13", "14", "15", "600", "601", "602", "603", "604", "605", "610"),
    "meteo_france": ("5", "6", "7", "8", "9"),
    "dwd": ("2", "21", "22"),
    "cmcc": ("3", "35", "4"),
    "ncep": ("2",),
    "jma": ("2", "3", "4"),
    "eccc": ("1", "2", "3", "4", "5"),
    "bom": ("2",),
}

# Variables in seasonal-original-single-levels that are time-invariant (leadtime_hour == 0).
STATIC_DAILY_VARS: frozenset[str] = frozenset({"land_sea_mask", "orography"})

# Typical ensemble sizes: (hindcast_members, forecast_members). Used solely for
# offline dry-run size estimation.
MEMBERS_BY_CENTRE: dict[str, tuple[int, int]] = {
    "ecmwf": (25, 51),
    "cmcc": (40, 50),
    "ukmo": (28, 28),
    "meteo_france": (25, 51),
    "dwd": (20, 50),
    "eccc": (20, 20),
    "jma": (5, 5),
    "ncep": (4, 4),
    "bom": (11, 11),
}
REALTIME_START_YEAR = 2017
FIELD_BYTES_SINGLE = 130_000
FIELD_BYTES_PRESSURE = 130_000
FIELD_BYTES_OCEAN_PER_LEAD = 64_000


def members_for(centre: str, year: int) -> int:
    """Estimate ensemble member count for a centre and initialization year."""
    hindcast_n, forecast_n = MEMBERS_BY_CENTRE.get(centre, (25, 25))
    return forecast_n if year >= REALTIME_START_YEAR else hindcast_n


@dataclass(frozen=True)
class StreamSpec:
    stream: str
    dataset: str
    frequency: str              # monthly | daily
    component: str              # atmosphere | ocean | anomaly
    level_type: str             # single_levels | pressure_levels | ocean | *_anomaly
    has_levels: bool
    lead_input: str | None      # leadtime_month | leadtime_hour | None
    product_input: str | None   # product_type | forecast_type | None
    product_label: str          # label used when product_input is None ("members")
    formats: tuple[str, ...]
    default_product: str | None
    default_leads: tuple[str, ...]
    max_vars_per_request: int
    path_tag: str
    description: str
    description_zh: str


STREAMS: "OrderedDict[str, StreamSpec]" = OrderedDict()

for _spec in (
    StreamSpec(
        "monthly-single",
        "seasonal-monthly-single-levels",
        "monthly",
        "atmosphere",
        "single_levels",
        False,
        "leadtime_month",
        "product_type",
        "",
        ("grib", "netcdf"),
        "monthly_mean",
        tuple(str(i) for i in range(1, 7)),
        6,
        "monthly_single_levels",
        "Monthly statistics on single levels (t2m, msl, 10m winds, SST, sea ice cover, fluxes)",
        "月统计单层（2m 温度、海平面气压、10m 风、海表温度、海冰密集度、通量等）",
    ),
    StreamSpec(
        "monthly-pressure",
        "seasonal-monthly-pressure-levels",
        "monthly",
        "atmosphere",
        "pressure_levels",
        True,
        "leadtime_month",
        "product_type",
        "",
        ("grib", "netcdf"),
        "monthly_mean",
        tuple(str(i) for i in range(1, 7)),
        6,
        "monthly_pressure_levels",
        "Monthly statistics on pressure levels (z, t, q, u, v; up to 12 levels 10-1000 hPa)",
        "月统计气压层（z/t/q/u/v，最多 12 层：10–1000 hPa）",
    ),
    StreamSpec(
        "monthly-ocean",
        "seasonal-monthly-ocean",
        "monthly",
        "ocean",
        "ocean",
        False,
        None,
        "forecast_type",
        "",
        ("netcdf",),
        None,
        (),
        4,
        "monthly_ocean",
        "Monthly mean ocean variables (MLD, isotherm depths, SSS, SSH, sea ice thickness; NetCDF zip)",
        "月平均海洋变量（混合层深度、等温线深度、SSS、SSH、海冰厚度等；返回 NetCDF zip）",
    ),
    StreamSpec(
        "monthly-pp-single",
        "seasonal-postprocessed-single-levels",
        "monthly",
        "anomaly",
        "single_levels_anomaly",
        False,
        "leadtime_month",
        "product_type",
        "",
        ("grib", "netcdf"),
        "ensemble_mean",
        tuple(str(i) for i in range(1, 7)),
        6,
        "monthly_pp_single_levels",
        "Post-processed monthly anomalies on single levels (real-time period from 2017)",
        "后处理月统计单层距平（仅实时预报段，2017 年起）",
    ),
    StreamSpec(
        "monthly-pp-pressure",
        "seasonal-postprocessed-pressure-levels",
        "monthly",
        "anomaly",
        "pressure_levels_anomaly",
        True,
        "leadtime_month",
        "product_type",
        "",
        ("grib", "netcdf"),
        "ensemble_mean",
        tuple(str(i) for i in range(1, 7)),
        6,
        "monthly_pp_pressure_levels",
        "Post-processed monthly anomalies on pressure levels (real-time period from 2017)",
        "后处理月统计气压层距平（仅实时预报段，2017 年起）",
    ),
    StreamSpec(
        "daily-single",
        "seasonal-original-single-levels",
        "daily",
        "atmosphere",
        "single_levels",
        False,
        "leadtime_hour",
        None,
        "members",
        ("grib", "netcdf"),
        None,
        (),
        4,
        "daily_single_levels",
        "Original subdaily/daily single levels (6h instantaneous, 24h accumulations, SST, sea ice cover)",
        "原始逐日/6 小时单层（6h 瞬时、24h 累积、SST 与海冰密集度，全集合成员）",
    ),
    StreamSpec(
        "daily-pressure",
        "seasonal-original-pressure-levels",
        "daily",
        "atmosphere",
        "pressure_levels",
        True,
        "leadtime_hour",
        None,
        "members",
        ("grib", "netcdf"),
        None,
        (),
        4,
        "daily_pressure_levels",
        "Original 12h/24h pressure levels (z, t, q, u, v; full ensemble members)",
        "原始 12h/24h 气压层（z/t/q/u/v，全集合成员）",
    ),
):
    STREAMS[_spec.stream] = _spec

STREAM_ALIASES: dict[str, tuple[str, ...]] = {
    "monthly": ("monthly-single", "monthly-pressure", "monthly-ocean"),
    "monthly-atmosphere": ("monthly-single", "monthly-pressure"),
    "monthly-atmo": ("monthly-single", "monthly-pressure"),
    "daily": ("daily-single", "daily-pressure"),
    "daily-atmosphere": ("daily-single", "daily-pressure"),
    "daily-atmo": ("daily-single", "daily-pressure"),
    "anomaly": ("monthly-pp-single", "monthly-pp-pressure"),
    "all": tuple(STREAMS),
}
DATASET_TO_STREAM: dict[str, str] = {spec.dataset: spec.stream for spec in STREAMS.values()}


_SINGLE_BASE: "OrderedDict[str, str]" = OrderedDict([
    ("t2m", "2m_temperature"),
    ("d2m", "2m_dewpoint_temperature"),
    ("mx2t", "maximum_2m_temperature_in_the_last_24_hours"),
    ("mn2t", "minimum_2m_temperature_in_the_last_24_hours"),
    ("msl", "mean_sea_level_pressure"),
    ("u10", "10m_u_component_of_wind"),
    ("v10", "10m_v_component_of_wind"),
    ("w10", "10m_wind_speed"),
    ("gust10", "10m_wind_gust_since_previous_post_processing"),
    ("u100", "100m_u_component_of_wind"),
    ("v100", "100m_v_component_of_wind"),
    ("w100", "100m_wind_speed"),
    ("sst", "sea_surface_temperature"),
    ("sic", "sea_ice_cover"),
    ("tcc", "total_cloud_cover"),
    ("tcwv", "total_column_water_vapour"),
    ("tciw", "total_column_cloud_ice_water"),
    ("tclw", "total_column_cloud_liquid_water"),
    ("tp", "total_precipitation"),
    ("sf", "snowfall"),
    ("sd", "snow_depth"),
    ("snd", "snow_density"),
    ("stl1", "soil_temperature_level_1"),
    ("ssr", "surface_solar_radiation"),
    ("str", "surface_thermal_radiation"),
    ("ssrd", "surface_solar_radiation_downwards"),
    ("strd", "surface_thermal_radiation_downwards"),
    ("tsr", "top_solar_radiation"),
    ("ttr", "top_thermal_radiation"),
    ("ishf", "surface_sensible_heat_flux"),
    ("slhtf", "surface_latent_heat_flux"),
    ("evap", "evaporation"),
    ("ro", "runoff"),
    ("sro", "mean_surface_runoff_rate"),
    ("ssro", "mean_sub_surface_runoff_rate"),
    ("ewss", "east_west_surface_stress_rate_of_accumulation"),
    ("nsss", "north_south_surface_stress_rate_of_accumulation"),
    ("tsi", "solar_insolation_rate_of_accumulation"),
])

_SINGLE_DAILY: "OrderedDict[str, str]" = OrderedDict()
for _k, _v in _SINGLE_BASE.items():
    if _k in {"w10", "w100"}:
        continue
    _SINGLE_DAILY[_k] = _v
_SINGLE_DAILY.update({
    "ssr": "surface_net_solar_radiation",
    "str": "surface_net_thermal_radiation",
    "tsr": "top_net_solar_radiation",
    "ttr": "top_net_thermal_radiation",
    "sro": "surface_runoff",
    "ssro": "sub_surface_runoff",
    "ewss": "eastward_turbulent_surface_stress",
    "nsss": "northward_turbulent_surface_stress",
    "tsi": "toa_incident_solar_radiation",
    "sc": "snow_cover",
    "vsm": "volumetric_soil_moisture",
    "lsm": "land_sea_mask",
    "orog": "orography",
})

_SINGLE_PP: "OrderedDict[str, str]" = OrderedDict([
    ("t2m", "2m_temperature_anomaly"),
    ("d2m", "2m_dewpoint_temperature_anomaly"),
    ("mx2t", "maximum_2m_temperature_in_the_last_24_hours_anomaly"),
    ("mn2t", "minimum_2m_temperature_in_the_last_24_hours_anomaly"),
    ("msl", "mean_sea_level_pressure_anomaly"),
    ("u10", "10m_u_component_of_wind_anomaly"),
    ("v10", "10m_v_component_of_wind_anomaly"),
    ("w10", "10m_wind_speed_anomaly"),
    ("gust10", "10m_wind_gust_anomaly"),
    ("u100", "100_metre_u_wind_component_anomaly"),
    ("v100", "100_metre_v_wind_component_anomaly"),
    ("w100", "100_metre_wind_speed_anomaly"),
    ("sst", "sea_surface_temperature_anomaly"),
    ("sic", "sea_ice_cover_anomaly"),
    ("tcc", "total_cloud_cover_anomaly"),
    ("tcwv", "total_column_water_vapour_anomaly"),
    ("tciw", "total_column_ice_water_anomaly"),
    ("tclw", "total_column_liquid_water_anomaly"),
    ("tp", "total_precipitation_anomalous_rate_of_accumulation"),
    ("sf", "snowfall_anomalous_rate_of_accumulation"),
    ("sd", "snow_depth_anomaly"),
    ("snd", "snow_density_anomaly"),
    ("stl1", "soil_temperature_anomaly_level_1"),
    ("ssr", "surface_solar_radiation_anomalous_rate_of_accumulation"),
    ("str", "surface_thermal_radiation_anomalous_rate_of_accumulation"),
    ("ssrd", "surface_solar_radiation_downwards_anomalous_rate_of_accumulation"),
    ("strd", "surface_thermal_radiation_downwards_anomalous_rate_of_accumulation"),
    ("tsr", "top_solar_radiation_anomalous_rate_of_accumulation"),
    ("ttr", "top_thermal_radiation_anomalous_rate_of_accumulation"),
    ("ishf", "surface_sensible_heat_flux_anomalous_rate_of_accumulation"),
    ("slhtf", "surface_latent_heat_flux_anomalous_rate_of_accumulation"),
    ("evap", "evaporation_anomalous_rate_of_accumulation"),
    ("ro", "runoff_anomalous_rate_of_accumulation"),
    ("sro", "mean_surface_runoff_rate_anomaly"),
    ("ssro", "mean_sub_surface_runoff_rate_anomaly"),
    ("ewss", "east_west_surface_stress_anomalous_rate_of_accumulation"),
    ("nsss", "north_south_surface_stress_anomalous_rate_of_accumulation"),
    ("tsi", "solar_insolation_anomalous_rate_of_accumulation"),
])

_PRESSURE_BASE: "OrderedDict[str, str]" = OrderedDict([
    ("z", "geopotential"),
    ("t", "temperature"),
    ("q", "specific_humidity"),
    ("u", "u_component_of_wind"),
    ("v", "v_component_of_wind"),
])
_PRESSURE_PP: "OrderedDict[str, str]" = OrderedDict(
    (k, f"{v}_anomaly") for k, v in _PRESSURE_BASE.items()
)

_OCEAN: "OrderedDict[str, str]" = OrderedDict([
    ("mld", "mixed_layer_depth_0_01"),
    ("mld003", "mixed_layer_depth_0_03"),
    ("t14d", "depth_of_14_c_isotherm"),
    ("t17d", "depth_of_17_c_isotherm"),
    ("t20d", "depth_of_20_c_isotherm"),
    ("t26d", "depth_of_26_c_isotherm"),
    ("t28d", "depth_of_28_c_isotherm"),
    ("t300", "depth_average_potential_temperature_of_upper_300m"),
    ("s300", "depth_average_salinity_of_upper_300m"),
    ("sss", "sea_surface_salinity"),
    ("zos", "sea_surface_height_above_geoid"),
    ("sit", "sea_ice_thickness"),
])


@dataclass(frozen=True)
class AliasTable:
    aliases: "OrderedDict[str, str]"
    reverse: dict[str, str]
    kind: str  # "single" | "pressure"


def _make_table(aliases: "OrderedDict[str, str]", kind: str) -> AliasTable:
    rev: dict[str, str] = {}
    for alias, name in aliases.items():
        rev.setdefault(name, alias)
    return AliasTable(aliases=aliases, reverse=rev, kind=kind)


ALIASES: dict[str, AliasTable] = {
    "monthly-single": _make_table(_SINGLE_BASE, "single"),
    "daily-single": _make_table(_SINGLE_DAILY, "single"),
    "monthly-pp-single": _make_table(_SINGLE_PP, "single"),
    "monthly-pressure": _make_table(_PRESSURE_BASE, "pressure"),
    "monthly-pp-pressure": _make_table(_PRESSURE_PP, "pressure"),
    "daily-pressure": _make_table(_PRESSURE_BASE, "pressure"),
    "monthly-ocean": _make_table(_OCEAN, "single"),
}

VAR_GROUPS: dict[str, str] = {
    "core": "t2m,msl,u10,v10,sst,sic",
    "core6": "t2m,msl,u10,v10,sst,sic",
    "core4": "t2m,msl,u10,v10",
    "flux": "tp,ishf,slhtf,ssr,str",
    "radiation": "ssr,str,ssrd,strd,tsr,ttr",
    "p4": "z200,u850,v850",
    "p-core": "z500,t850,u850,v850,z200,u200,v200",
    "z500": "z500",
    "ocean-surface": "sst,sic",
    "ocean-core": "mld,t20d,sss,zos,sit",
    "ocean-depth": "mld,t20d,t300,s300",
    "static": "lsm,orog",
}


@dataclass(frozen=True)
class Preset:
    name: str
    streams: tuple[str, ...]
    vars: str
    products: str | None
    lead_months: str | None
    lead_hours: str | None
    init_days: str | None
    description: str
    description_zh: str


PRESETS: "OrderedDict[str, Preset]" = OrderedDict()
for _p in (
    Preset(
        "monthly-core-members",
        ("monthly-single",),
        "core6",
        "monthly_mean",
        "1-6",
        None,
        None,
        "Monthly single-level core 6 vars (t2m,msl,u10,v10,sst,sic), all members",
        "月统计单层核心 6 变量（t2m/msl/u10/v10/sst/sic）· 全集合成员",
    ),
    Preset(
        "monthly-core-ensmean",
        ("monthly-single",),
        "core6",
        "ensemble_mean",
        "1-6",
        None,
        None,
        "Monthly single-level core 6 vars, CDS native ensemble mean (2017+)",
        "月统计单层核心 6 变量 · CDS 原生集合平均（仅实时预报段 2017+）",
    ),
    Preset(
        "monthly-flux-members",
        ("monthly-single",),
        "flux",
        "monthly_mean",
        "1-6",
        None,
        None,
        "Monthly surface fluxes (tp,ishf,slhtf,ssr,str), all members",
        "月统计表面通量 5 变量（tp/ishf/slhtf/ssr/str）· 全集合成员",
    ),
    Preset(
        "monthly-flux-ensmean",
        ("monthly-single",),
        "flux",
        "ensemble_mean",
        "1-6",
        None,
        None,
        "Monthly surface fluxes (tp,ishf,slhtf,ssr,str), ensemble mean (2017+)",
        "月统计表面通量 5 变量 · 集合平均（2017+）",
    ),
    Preset(
        "monthly-p4-members",
        ("monthly-pressure",),
        "p4",
        "monthly_mean",
        "1-6",
        None,
        None,
        "Monthly pressure-level circulation (z200,u850,v850), all members",
        "月统计气压层环流（z200/u850/v850）· 全集合成员",
    ),
    Preset(
        "monthly-p4-ensmean",
        ("monthly-pressure",),
        "p4",
        "ensemble_mean",
        "1-6",
        None,
        None,
        "Monthly pressure-level circulation (z200,u850,v850), ensemble mean (2017+)",
        "月统计气压层环流（z200/u850/v850）· 集合平均（2017+）",
    ),
    Preset(
        "monthly-ocean-core",
        ("monthly-ocean",),
        "ocean-core",
        None,
        None,
        None,
        None,
        "Monthly ocean core 5 vars (mld,t20d,sss,zos,sit), auto hindcast/forecast",
        "月平均海洋核心 5 变量（mld/t20d/sss/zos/sit）· 自动匹配回报/实时段",
    ),
    Preset(
        "monthly-anomaly-ensmean",
        ("monthly-pp-single",),
        "t2m,msl,u10,v10,sst,sic,tp",
        "ensemble_mean",
        "1-6",
        None,
        None,
        "Post-processed monthly single-level anomalies, ensemble mean (2017+)",
        "后处理月统计单层距平 · 集合平均（2017+）",
    ),
    Preset(
        "daily-core",
        ("daily-single",),
        "core4",
        None,
        None,
        "daily",
        "auto",
        "Original single-level core 4 vars (t2m,msl,u10,v10), 24h steps, all members",
        "逐日原始单层核心 4 变量（t2m/msl/u10/v10）· 24h 步长 · 全成员",
    ),
    Preset(
        "daily-ocean-surface",
        ("daily-single",),
        "ocean-surface",
        None,
        None,
        "daily",
        "auto",
        "Original daily ocean surface (sst,sic from single levels), 24h steps, all members",
        "逐日海表与海冰（sst/sic，来自 original single-levels）· 24h 步长 · 全成员",
    ),
    Preset(
        "daily-pressure-core",
        ("daily-pressure",),
        "z500,t850",
        None,
        None,
        "daily",
        "auto",
        "Original pressure levels (z500,t850), 24h steps, all members",
        "逐日气压层（z500/t850）· 24h 步长 · 全成员",
    ),
):
    PRESETS[_p.name] = _p


def expand_csv(text: str | Sequence[str]) -> list[str]:
    """Split comma-separated string (or normalize sequence) into stripped non-empty tokens."""
    if not isinstance(text, str):
        out: list[str] = []
        for item in text:
            out.extend(expand_csv(str(item)))
        return out
    return [part.strip() for part in text.split(",") if part.strip()]


def parse_int_ranges(text: str | int | Sequence[int | str]) -> list[int]:
    """Parse expressions like ``'2020-2022,2025'`` or ``'1-6'`` into sorted unique ints."""
    if isinstance(text, int):
        return [text]
    if not isinstance(text, str):
        out_seq: set[int] = set()
        for item in text:
            out_seq.update(parse_int_ranges(item))
        return sorted(out_seq)
    out: set[int] = set()
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a_i, b_i = int(a), int(b)
            if b_i < a_i:
                raise ValueError(f"invalid range {part!r}: end < start")
            out.update(range(a_i, b_i + 1))
        else:
            out.add(int(part))
    if not out:
        raise ValueError(f"empty integer range: {text!r}")
    return sorted(out)


def parse_lead_hours(text: str | None) -> str:
    """Return canonical lead-hours selector: ``'daily'``, ``'all'``, or ``'h1,h2,...'``."""
    if text is None or str(text).strip().lower() in ("", "daily"):
        return "daily"
    raw = str(text).strip()
    low = raw.lower()
    if low == "all":
        return "all"
    vals: set[int] = set()
    for part in raw.replace(" ", "").split(","):
        if not part:
            continue
        if ":" in part:
            rng, step = part.split(":", 1)
            a, b = rng.split("-", 1)
            a_i, b_i, step_i = int(a), int(b), int(step)
            if step_i <= 0 or b_i < a_i:
                raise ValueError(f"invalid lead-hours step range {part!r}")
            vals.update(range(a_i, b_i + 1, step_i))
        else:
            vals.update(parse_int_ranges(part))
    if not vals:
        raise ValueError(f"empty lead-hours selector: {text!r}")
    return ",".join(str(v) for v in sorted(vals))


def parse_centres(text: str | Sequence[str]) -> list[str]:
    """Validate and expand centre names or ``'all'``."""
    tokens = expand_csv(text)
    if not tokens:
        raise ValueError("--centres cannot be empty")
    if len(tokens) == 1 and tokens[0].lower() == "all":
        return list(ALL_CENTRES)
    out: list[str] = []
    bad: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low == "all":
            out.extend(ALL_CENTRES)
        elif low in ALL_CENTRES:
            out.append(low)
        else:
            bad.append(tok)
    if bad:
        raise ValueError(f"unknown centre(s) {bad}; valid: {', '.join(ALL_CENTRES)}")
    return list(dict.fromkeys(out))


def parse_systems(text: str | Sequence[str] | None) -> tuple[set[str] | None, dict[str, set[str]]]:
    """Parse ``--systems`` into ``(global_pins, per_centre_pins)``.

    Supports:
      * ``"51"`` or ``"51,4"`` (applies globally to every centre)
      * ``"ecmwf:51,cmcc:4,ukmo:604"`` (per-centre pinning; unlisted centres stay automatic)
      * Mixed global + per-centre overrides (per-centre takes precedence for listed centres)
    """
    if text is None:
        return None, {}
    tokens = expand_csv(text)
    if not tokens:
        return None, {}
    global_pins: set[str] = set()
    per_centre: dict[str, set[str]] = {}
    for tok in tokens:
        if ":" in tok:
            centre_raw, sys_raw = tok.split(":", 1)
            centre = centre_raw.strip().lower()
            if centre not in ALL_CENTRES:
                raise ValueError(f"unknown centre {centre!r} in --systems token {tok!r}")
            sys_id = sys_raw.strip()
            if not sys_id:
                raise ValueError(f"empty system id in --systems token {tok!r}")
            per_centre.setdefault(centre, set()).add(sys_id)
        else:
            global_pins.add(tok.strip())
    return (global_pins or None), per_centre


def resolve_stream_tokens(
    streams_text: str | Sequence[str] | None = None,
    *,
    preset_name: str | None = None,
    frequency: str | None = None,
    domain: str | None = None,
) -> list[str]:
    """Resolve CLI/spec stream selectors into an ordered deduplicated stream list."""
    if streams_text:
        out: list[str] = []
        for tok in expand_csv(streams_text):
            low = tok.lower()
            if low in STREAM_ALIASES:
                out.extend(STREAM_ALIASES[low])
            elif low in STREAMS:
                out.append(low)
            else:
                raise ValueError(
                    f"unknown stream {tok!r}; valid streams: {', '.join(STREAMS)} "
                    f"(aliases: {', '.join(STREAM_ALIASES)})"
                )
        streams = list(dict.fromkeys(out))
    elif preset_name:
        if preset_name not in PRESETS:
            raise ValueError(f"unknown preset {preset_name!r}; valid: {', '.join(PRESETS)}")
        streams = list(PRESETS[preset_name].streams)
    elif frequency or domain:
        streams = []
        for name, spec in STREAMS.items():
            if frequency and spec.frequency != frequency:
                continue
            if domain:
                if domain == "atmosphere" and spec.component != "atmosphere":
                    continue
                if domain == "ocean" and spec.component != "ocean" and name != "daily-single":
                    continue
                if domain == "anomaly" and spec.component != "anomaly":
                    continue
            streams.append(name)
    else:
        raise ValueError("select data with --preset, --streams, or --frequency/--domain")

    if frequency:
        streams = [s for s in streams if STREAMS[s].frequency == frequency]
    if domain == "ocean":
        streams = [s for s in streams if STREAMS[s].component == "ocean" or s == "daily-single"]
    elif domain == "atmosphere":
        streams = [s for s in streams if STREAMS[s].component == "atmosphere"]
    elif domain == "anomaly":
        streams = [s for s in streams if STREAMS[s].component == "anomaly"]

    if not streams:
        raise ValueError("stream filters matched zero streams")
    return streams


@dataclass(frozen=True)
class VarSpec:
    var: str            # Official CDS variable name
    level: str | None   # Pressure level in hPa, or None
    alias: str          # Short deterministic slug (e.g. t2m, z500)

    @property
    def label(self) -> str:
        return self.alias


_PRESSURE_TOKEN = re.compile(r"^([ztquv])(\d+)$")


def _match_alias(table: AliasTable, token: str) -> tuple[str, str] | None:
    low = token.lower()
    if low in table.aliases:
        return table.aliases[low], low
    if token in table.reverse:
        return token, table.reverse[token]
    low_map = {k.lower(): k for k in table.reverse}
    if low in low_map:
        name = low_map[low]
        return name, table.reverse[name]
    return None


def resolve_vars(
    stream: str,
    text: str | Sequence[str],
    *,
    levels: Sequence[str] | None = None,
    available_vars: Iterable[str] | None = None,
) -> list[VarSpec]:
    """Resolve ``--vars`` expression into a deduplicated list of ``VarSpec``."""
    if stream not in STREAMS:
        raise ValueError(f"unknown stream {stream!r}")
    table = ALIASES[stream]
    raw_tokens = expand_csv(text)
    if not raw_tokens:
        raise ValueError("--vars cannot be empty")

    if len(raw_tokens) == 1 and raw_tokens[0].lower() == "all":
        if available_vars is None:
            names: list[str] = list(table.aliases.values())
        else:
            names = sorted(set(available_vars))
    else:
        names = []
        for part in raw_tokens:
            low = part.lower()
            if low in VAR_GROUPS:
                names.extend(expand_csv(VAR_GROUPS[low]))
            else:
                names.append(part)

    out: "OrderedDict[tuple[str, str | None], VarSpec]" = OrderedDict()
    norm_levels = [str(lv) for lv in levels] if levels else []

    for token in names:
        level: str | None = None
        var_name: str
        label: str

        if "@" in token:
            a, b = token.split("@", 1)
            if a.isdigit() and not b.isdigit():
                level, var_tok = a, b
            elif b.isdigit() and not a.isdigit():
                var_tok, level = a, b
            else:
                raise ValueError(f"invalid variable@level token {token!r}")
            hit = _match_alias(table, var_tok)
            if hit is None:
                raise ValueError(f"unknown variable {var_tok!r} for stream {stream}")
            var_name, base_label = hit
            label = f"{base_label}{level}"
        else:
            hit = _match_alias(table, token)
            if hit is not None:
                var_name, label = hit
            elif table.kind == "pressure" and (m := _PRESSURE_TOKEN.match(token.lower())):
                base, level = m.group(1), m.group(2)
                var_name = table.aliases[base]
                label = f"{base}{level}"
            else:
                raise ValueError(
                    f"unknown variable {token!r} for stream {stream}; "
                    f"run `c3s inspect vars {stream}` to see valid names"
                )

        if table.kind == "pressure" and level is None:
            if not norm_levels:
                raise ValueError(
                    f"pressure variable {token!r} requires a level "
                    f"(e.g. {label}500, {var_name}@500, or pass --levels 500,850)"
                )
            for lv in norm_levels:
                key = (var_name, lv)
                if key not in out:
                    out[key] = VarSpec(var=var_name, level=lv, alias=f"{label}{lv}")
            continue

        if table.kind == "single" and level is not None:
            raise ValueError(f"pressure level is not valid for single-level variable {token!r}")

        key = (var_name, level)
        if key not in out:
            out[key] = VarSpec(var=var_name, level=level, alias=label)

    if not out:
        raise ValueError("--vars resolved to an empty variable list")
    return list(out.values())


def var_sort_key(stream: str, var: str) -> tuple[int, int, str]:
    """Deterministic human-friendly variable ordering matching the stream alias table."""
    table = ALIASES.get(stream)
    if table is not None:
        alias = table.reverse.get(var)
        if alias is not None:
            order = list(table.aliases.keys())
            return (0, order.index(alias), var)
    return (1, 0, var)


def system_sort_key(
    centre: str,
    system: str,
    *,
    year_max_map: dict[str, int] | None = None,
) -> tuple[int, int, int, str]:
    """Return ascending version sort key (oldest -> newest) for a centre's system ID."""
    ymax = (year_max_map or {}).get(str(system), 0)
    order = SYSTEM_ORDER.get(centre, ())
    if str(system) in order:
        explicit_rank = order.index(str(system))
    else:
        explicit_rank = len(order) + 100
    num = int(system) if str(system).isdigit() else 10**9
    return (ymax, explicit_rank, num, str(system))


def fmt_bytes(n: float | int) -> str:
    val = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(val) < 1024 or unit == "TiB":
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.1f} TiB"
