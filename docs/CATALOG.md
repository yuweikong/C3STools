# C3S Seasonal Forecast Capability Catalog

> Generated from Copernicus CDS catalogue constraints snapshot (`2026-12-20T14:30:23Z`).  
> Refresh anytime via `c3s catalog refresh` and regenerate this document via `c3s doc`.

## 1. Datasets (7 Streams)

| Stream | CDS Dataset | Freq | Vars | Years | Formats | Products / Notes |
|---|---|---|---:|---|---|---|
| `monthly-single` | `seasonal-monthly-single-levels` | monthly | 38 | 1981-2026 | grib, netcdf | ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation |
| `monthly-pressure` | `seasonal-monthly-pressure-levels` | monthly | 5 | 1981-2026 | grib, netcdf | ensemble_mean, hindcast_climate_mean, monthly_mean |
| `monthly-ocean` | `seasonal-monthly-ocean` | monthly | 12 | 1993-2026 | netcdf | forecast, hindcast |
| `monthly-pp-single` | `seasonal-postprocessed-single-levels` | monthly | 38 | 2017-2026 | grib, netcdf | ensemble_mean, monthly_mean |
| `monthly-pp-pressure` | `seasonal-postprocessed-pressure-levels` | monthly | 5 | 2017-2026 | grib, netcdf | ensemble_mean, monthly_mean |
| `daily-single` | `seasonal-original-single-levels` | daily | 40 | 1981-2026 | grib, netcdf | members |
| `daily-pressure` | `seasonal-original-pressure-levels` | daily | 5 | 1981-2026 | grib, netcdf | members |

## 2. Centres & Systems Coverage Matrix

Systems are ordered chronologically (oldest to newest; e.g., CMCC `3 -> 35 -> 4`).

### `monthly-single` (`seasonal-monthly-single-levels`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 4, 5, 51 | `51` | 1981-2026 | 35 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `ukmo` (UK Met Office (GloSea)) | 12, 13, 14, 15, 600, 601, 602, 603, 604, 605, 610 | `610` | 1993-2026 | 29 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `meteo_france` (Meteo-France (System 5-9)) | 5, 6, 7, 8, 9 | `9` | 1993-2026 | 37 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `dwd` (DWD (GCFS)) | 2, 21, 22 | `22` | 1993-2026 | 33 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 3, 35, 4 | `4` | 1993-2026 | 35 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `ncep` (NCEP (CFSv2)) | 2 | `2` | 1993-2026 | 20 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `jma` (JMA (CPS2 / CPS3 / CPS4)) | 2, 3, 4 | `4` | 1981-2026 | 24 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `eccc` (ECCC (CanCM4i / CanESM5 / GEM-NEMO)) | 1, 2, 3, 4, 5 | `5` | 1993-2026 | 30 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 1993-2026 | 12 | products: ensemble_mean, hindcast_climate_mean, monthly_maximum, monthly_mean, monthly_minimum, monthly_standard_deviation; lm 1-6 |

### `monthly-pressure` (`seasonal-monthly-pressure-levels`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 4, 5, 51 | `51` | 1981-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |
| `ukmo` (UK Met Office (GloSea)) | 12, 13, 14, 15, 600, 601, 602, 603, 604, 605, 610 | `610` | 1993-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |
| `meteo_france` (Meteo-France (System 5-9)) | 5, 6, 7, 8, 9 | `9` | 1993-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |
| `dwd` (DWD (GCFS)) | 2, 21, 22 | `22` | 1993-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 3, 35, 4 | `4` | 1993-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |
| `ncep` (NCEP (CFSv2)) | 2 | `2` | 1993-2026 | 4 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 4 levels; lm 1-6 |
| `jma` (JMA (CPS2 / CPS3 / CPS4)) | 2, 3, 4 | `4` | 1981-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 11 levels; lm 1-6 |
| `eccc` (ECCC (CanCM4i / CanESM5 / GEM-NEMO)) | 1, 2, 3, 4, 5 | `5` | 1993-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 1993-2026 | 5 | products: ensemble_mean, hindcast_climate_mean, monthly_mean; 12 levels; lm 1-6 |

### `monthly-ocean` (`seasonal-monthly-ocean`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 51 | `51` | 1993-2026 | 6 | products: forecast, hindcast |
| `ukmo` (UK Met Office (GloSea)) | 602, 603, 604, 605, 610 | `610` | 1993-2026 | 8 | products: forecast, hindcast |
| `meteo_france` (Meteo-France (System 5-9)) | 8, 9 | `9` | 1993-2026 | 12 | products: forecast, hindcast |
| `dwd` (DWD (GCFS)) | 21, 22 | `22` | 1993-2026 | 11 | products: forecast, hindcast |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 35, 4 | `4` | 1993-2026 | 12 | products: forecast, hindcast |
| `ncep` | — | — | — | 0 | not in dataset |
| `jma` | — | — | — | 0 | not in dataset |
| `eccc` | — | — | — | 0 | not in dataset |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 1993-2026 | 4 | products: forecast, hindcast |

### `monthly-pp-single` (`seasonal-postprocessed-single-levels`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 4, 5, 51 | `51` | 2017-2026 | 35 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `ukmo` (UK Met Office (GloSea)) | 12, 13, 14, 15, 600, 601, 602, 603, 604, 605, 610 | `610` | 2017-2026 | 29 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `meteo_france` (Meteo-France (System 5-9)) | 5, 6, 7, 8, 9 | `9` | 2017-2026 | 37 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `dwd` (DWD (GCFS)) | 2, 21, 22 | `22` | 2018-2026 | 33 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 3, 35, 4 | `4` | 2018-2026 | 35 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `ncep` (NCEP (CFSv2)) | 2 | `2` | 2019-2026 | 20 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `jma` (JMA (CPS2 / CPS3 / CPS4)) | 2, 3, 4 | `4` | 2020-2026 | 24 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `eccc` (ECCC (CanCM4i / CanESM5 / GEM-NEMO)) | 1, 2, 3, 4, 5 | `5` | 2021-2026 | 30 | products: ensemble_mean, monthly_mean; lm 1-6 |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 2025-2026 | 12 | products: ensemble_mean, monthly_mean; lm 1-6 |

### `monthly-pp-pressure` (`seasonal-postprocessed-pressure-levels`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 4, 5, 51 | `51` | 2017-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |
| `ukmo` (UK Met Office (GloSea)) | 12, 13, 14, 15, 600, 601, 602, 603, 604, 605, 610 | `610` | 2017-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |
| `meteo_france` (Meteo-France (System 5-9)) | 5, 6, 7, 8, 9 | `9` | 2017-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |
| `dwd` (DWD (GCFS)) | 2, 21, 22 | `22` | 2018-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 3, 35, 4 | `4` | 2018-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |
| `ncep` (NCEP (CFSv2)) | 2 | `2` | 2019-2026 | 4 | products: ensemble_mean, monthly_mean; 4 levels; lm 1-6 |
| `jma` (JMA (CPS2 / CPS3 / CPS4)) | 2, 3, 4 | `4` | 2020-2026 | 5 | products: ensemble_mean, monthly_mean; 11 levels; lm 1-6 |
| `eccc` (ECCC (CanCM4i / CanESM5 / GEM-NEMO)) | 1, 2, 3, 4, 5 | `5` | 2021-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 2025-2026 | 5 | products: ensemble_mean, monthly_mean; 12 levels; lm 1-6 |

### `daily-single` (`seasonal-original-single-levels`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 4, 5, 51 | `51` | 1981-2026 | 37 | lh 0-5160h (861 steps); days 01..01 (n=1) |
| `ukmo` (UK Met Office (GloSea)) | 12, 13, 14, 15, 600, 601, 602, 603, 604, 605, 610 | `610` | 1993-2026 | 31 | lh 0-5160h (861 steps); days 01..31 (n=31) |
| `meteo_france` (Meteo-France (System 5-9)) | 5, 6, 7, 8, 9 | `9` | 1993-2026 | 39 | lh 0-5160h (861 steps); days 01..01 (n=1) |
| `dwd` (DWD (GCFS)) | 2, 21, 22 | `22` | 1993-2026 | 35 | lh 0-4416h (737 steps); days 01..01 (n=1) |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 3, 35, 4 | `4` | 1993-2026 | 37 | lh 0-4416h (737 steps); days 01..01 (n=1) |
| `ncep` (NCEP (CFSv2)) | 2 | `2` | 1992-2026 | 21 | lh 0-5160h (861 steps); days 01..31 (n=31) |
| `jma` (JMA (CPS2 / CPS3 / CPS4)) | 2, 3, 4 | `4` | 1981-2026 | 25 | lh 0-5160h (861 steps); days 01..31 (n=31) |
| `eccc` (ECCC (CanCM4i / CanESM5 / GEM-NEMO)) | 1, 2, 3, 4, 5 | `5` | 1993-2026 | 32 | lh 0-5136h (857 steps); days 01..01 (n=1) |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 1992-2026 | 13 | lh 0-5160h (861 steps); days 01..31 (n=14) |

### `daily-pressure` (`seasonal-original-pressure-levels`)

| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |
|---|---|---|---|---:|---|
| `ecmwf` (ECMWF (SEAS5 / SEAS5.1)) | 4, 5, 51 | `51` | 1981-2026 | 5 | 12 levels; lh 12-5160h (430 steps); days 01..01 (n=1) |
| `ukmo` (UK Met Office (GloSea)) | 12, 13, 14, 15, 600, 601, 602, 603, 604, 605, 610 | `610` | 1993-2026 | 5 | 12 levels; lh 12-5160h (430 steps); days 01..31 (n=31) |
| `meteo_france` (Meteo-France (System 5-9)) | 5, 6, 7, 8, 9 | `9` | 1993-2026 | 5 | 12 levels; lh 12-5160h (430 steps); days 01..01 (n=1) |
| `dwd` (DWD (GCFS)) | 2, 21, 22 | `22` | 1993-2026 | 5 | 12 levels; lh 12-4416h (368 steps); days 01..01 (n=1) |
| `cmcc` (CMCC (SPS3 / SPS3.5 / SPS4)) | 3, 35, 4 | `4` | 1993-2026 | 5 | 12 levels; lh 12-4416h (368 steps); days 01..01 (n=1) |
| `ncep` (NCEP (CFSv2)) | 2 | `2` | 1992-2026 | 4 | 4 levels; lh 12-5160h (430 steps); days 01..31 (n=31) |
| `jma` (JMA (CPS2 / CPS3 / CPS4)) | 2, 3, 4 | `4` | 1981-2026 | 5 | 11 levels; lh 12-5160h (430 steps); days 01..31 (n=31) |
| `eccc` (ECCC (CanCM4i / CanESM5 / GEM-NEMO)) | 1, 2, 3, 4, 5 | `5` | 1993-2026 | 5 | 12 levels; lh 12-5136h (428 steps); days 01..01 (n=1) |
| `bom` (BoM (ACCESS-S2)) | 2 | `2` | 1992-2026 | 5 | 12 levels; lh 24-5160h (215 steps); days 01..31 (n=14) |

## 3. Built-in Presets

| Preset | Streams | Variables | Product | Description |
|---|---|---|---|---|
| `monthly-core-members` | `monthly-single` | `core6` | `monthly_mean` | Monthly single-level core 6 vars (t2m,msl,u10,v10,sst,sic), all members |
| `monthly-core-ensmean` | `monthly-single` | `core6` | `ensemble_mean` | Monthly single-level core 6 vars, CDS native ensemble mean (2017+) |
| `monthly-flux-members` | `monthly-single` | `flux` | `monthly_mean` | Monthly surface fluxes (tp,ishf,slhtf,ssr,str), all members |
| `monthly-flux-ensmean` | `monthly-single` | `flux` | `ensemble_mean` | Monthly surface fluxes (tp,ishf,slhtf,ssr,str), ensemble mean (2017+) |
| `monthly-p4-members` | `monthly-pressure` | `p4` | `monthly_mean` | Monthly pressure-level circulation (z200,u850,v850), all members |
| `monthly-p4-ensmean` | `monthly-pressure` | `p4` | `ensemble_mean` | Monthly pressure-level circulation (z200,u850,v850), ensemble mean (2017+) |
| `monthly-ocean-core` | `monthly-ocean` | `ocean-core` | `auto` | Monthly ocean core 5 vars (mld,t20d,sss,zos,sit), auto hindcast/forecast |
| `monthly-anomaly-ensmean` | `monthly-pp-single` | `t2m,msl,u10,v10,sst,sic,tp` | `ensemble_mean` | Post-processed monthly single-level anomalies, ensemble mean (2017+) |
| `daily-core` | `daily-single` | `core4` | `auto` | Original single-level core 4 vars (t2m,msl,u10,v10), 24h steps, all members |
| `daily-ocean-surface` | `daily-single` | `ocean-surface` | `auto` | Original daily ocean surface (sst,sic from single levels), 24h steps, all members |
| `daily-pressure-core` | `daily-pressure` | `z500,t850` | `auto` | Original pressure levels (z500,t850), 24h steps, all members |

## 4. Variable Groups

| Group | Expands To |
|---|---|
| `core` | `t2m,msl,u10,v10,sst,sic` |
| `core6` | `t2m,msl,u10,v10,sst,sic` |
| `core4` | `t2m,msl,u10,v10` |
| `flux` | `tp,ishf,slhtf,ssr,str` |
| `radiation` | `ssr,str,ssrd,strd,tsr,ttr` |
| `p4` | `z200,u850,v850` |
| `p-core` | `z500,t850,u850,v850,z200,u200,v200` |
| `z500` | `z500` |
| `ocean-surface` | `sst,sic` |
| `ocean-core` | `mld,t20d,sss,zos,sit` |
| `ocean-depth` | `mld,t20d,t300,s300` |
| `static` | `lsm,orog` |

## 5. Short Variable Aliases by Stream

### `monthly-single`

| Alias | Official CDS Variable Name |
|---|---|
| `t2m` | `2m_temperature` |
| `d2m` | `2m_dewpoint_temperature` |
| `mx2t` | `maximum_2m_temperature_in_the_last_24_hours` |
| `mn2t` | `minimum_2m_temperature_in_the_last_24_hours` |
| `msl` | `mean_sea_level_pressure` |
| `u10` | `10m_u_component_of_wind` |
| `v10` | `10m_v_component_of_wind` |
| `w10` | `10m_wind_speed` |
| `gust10` | `10m_wind_gust_since_previous_post_processing` |
| `u100` | `100m_u_component_of_wind` |
| `v100` | `100m_v_component_of_wind` |
| `w100` | `100m_wind_speed` |
| `sst` | `sea_surface_temperature` |
| `sic` | `sea_ice_cover` |
| `tcc` | `total_cloud_cover` |
| `tcwv` | `total_column_water_vapour` |
| `tciw` | `total_column_cloud_ice_water` |
| `tclw` | `total_column_cloud_liquid_water` |
| `tp` | `total_precipitation` |
| `sf` | `snowfall` |
| `sd` | `snow_depth` |
| `snd` | `snow_density` |
| `stl1` | `soil_temperature_level_1` |
| `ssr` | `surface_solar_radiation` |
| `str` | `surface_thermal_radiation` |
| `ssrd` | `surface_solar_radiation_downwards` |
| `strd` | `surface_thermal_radiation_downwards` |
| `tsr` | `top_solar_radiation` |
| `ttr` | `top_thermal_radiation` |
| `ishf` | `surface_sensible_heat_flux` |
| `slhtf` | `surface_latent_heat_flux` |
| `evap` | `evaporation` |
| `ro` | `runoff` |
| `sro` | `mean_surface_runoff_rate` |
| `ssro` | `mean_sub_surface_runoff_rate` |
| `ewss` | `east_west_surface_stress_rate_of_accumulation` |
| `nsss` | `north_south_surface_stress_rate_of_accumulation` |
| `tsi` | `solar_insolation_rate_of_accumulation` |

### `monthly-pressure`

| Alias | Official CDS Variable Name |
|---|---|
| `z` | `geopotential` |
| `t` | `temperature` |
| `q` | `specific_humidity` |
| `u` | `u_component_of_wind` |
| `v` | `v_component_of_wind` |

### `monthly-ocean`

| Alias | Official CDS Variable Name |
|---|---|
| `mld` | `mixed_layer_depth_0_01` |
| `mld003` | `mixed_layer_depth_0_03` |
| `t14d` | `depth_of_14_c_isotherm` |
| `t17d` | `depth_of_17_c_isotherm` |
| `t20d` | `depth_of_20_c_isotherm` |
| `t26d` | `depth_of_26_c_isotherm` |
| `t28d` | `depth_of_28_c_isotherm` |
| `t300` | `depth_average_potential_temperature_of_upper_300m` |
| `s300` | `depth_average_salinity_of_upper_300m` |
| `sss` | `sea_surface_salinity` |
| `zos` | `sea_surface_height_above_geoid` |
| `sit` | `sea_ice_thickness` |

### `daily-single`

| Alias | Official CDS Variable Name |
|---|---|
| `t2m` | `2m_temperature` |
| `d2m` | `2m_dewpoint_temperature` |
| `mx2t` | `maximum_2m_temperature_in_the_last_24_hours` |
| `mn2t` | `minimum_2m_temperature_in_the_last_24_hours` |
| `msl` | `mean_sea_level_pressure` |
| `u10` | `10m_u_component_of_wind` |
| `v10` | `10m_v_component_of_wind` |
| `gust10` | `10m_wind_gust_since_previous_post_processing` |
| `u100` | `100m_u_component_of_wind` |
| `v100` | `100m_v_component_of_wind` |
| `sst` | `sea_surface_temperature` |
| `sic` | `sea_ice_cover` |
| `tcc` | `total_cloud_cover` |
| `tcwv` | `total_column_water_vapour` |
| `tciw` | `total_column_cloud_ice_water` |
| `tclw` | `total_column_cloud_liquid_water` |
| `tp` | `total_precipitation` |
| `sf` | `snowfall` |
| `sd` | `snow_depth` |
| `snd` | `snow_density` |
| `stl1` | `soil_temperature_level_1` |
| `ssr` | `surface_net_solar_radiation` |
| `str` | `surface_net_thermal_radiation` |
| `ssrd` | `surface_solar_radiation_downwards` |
| `strd` | `surface_thermal_radiation_downwards` |
| `tsr` | `top_net_solar_radiation` |
| `ttr` | `top_net_thermal_radiation` |
| `ishf` | `surface_sensible_heat_flux` |
| `slhtf` | `surface_latent_heat_flux` |
| `evap` | `evaporation` |
| `ro` | `runoff` |
| `sro` | `surface_runoff` |
| `ssro` | `sub_surface_runoff` |
| `ewss` | `eastward_turbulent_surface_stress` |
| `nsss` | `northward_turbulent_surface_stress` |
| `tsi` | `toa_incident_solar_radiation` |
| `sc` | `snow_cover` |
| `vsm` | `volumetric_soil_moisture` |
| `lsm` | `land_sea_mask` |
| `orog` | `orography` |

### `monthly-pp-single`

| Alias | Official CDS Variable Name |
|---|---|
| `t2m` | `2m_temperature_anomaly` |
| `d2m` | `2m_dewpoint_temperature_anomaly` |
| `mx2t` | `maximum_2m_temperature_in_the_last_24_hours_anomaly` |
| `mn2t` | `minimum_2m_temperature_in_the_last_24_hours_anomaly` |
| `msl` | `mean_sea_level_pressure_anomaly` |
| `u10` | `10m_u_component_of_wind_anomaly` |
| `v10` | `10m_v_component_of_wind_anomaly` |
| `w10` | `10m_wind_speed_anomaly` |
| `gust10` | `10m_wind_gust_anomaly` |
| `u100` | `100_metre_u_wind_component_anomaly` |
| `v100` | `100_metre_v_wind_component_anomaly` |
| `w100` | `100_metre_wind_speed_anomaly` |
| `sst` | `sea_surface_temperature_anomaly` |
| `sic` | `sea_ice_cover_anomaly` |
| `tcc` | `total_cloud_cover_anomaly` |
| `tcwv` | `total_column_water_vapour_anomaly` |
| `tciw` | `total_column_ice_water_anomaly` |
| `tclw` | `total_column_liquid_water_anomaly` |
| `tp` | `total_precipitation_anomalous_rate_of_accumulation` |
| `sf` | `snowfall_anomalous_rate_of_accumulation` |
| `sd` | `snow_depth_anomaly` |
| `snd` | `snow_density_anomaly` |
| `stl1` | `soil_temperature_anomaly_level_1` |
| `ssr` | `surface_solar_radiation_anomalous_rate_of_accumulation` |
| `str` | `surface_thermal_radiation_anomalous_rate_of_accumulation` |
| `ssrd` | `surface_solar_radiation_downwards_anomalous_rate_of_accumulation` |
| `strd` | `surface_thermal_radiation_downwards_anomalous_rate_of_accumulation` |
| `tsr` | `top_solar_radiation_anomalous_rate_of_accumulation` |
| `ttr` | `top_thermal_radiation_anomalous_rate_of_accumulation` |
| `ishf` | `surface_sensible_heat_flux_anomalous_rate_of_accumulation` |
| `slhtf` | `surface_latent_heat_flux_anomalous_rate_of_accumulation` |
| `evap` | `evaporation_anomalous_rate_of_accumulation` |
| `ro` | `runoff_anomalous_rate_of_accumulation` |
| `sro` | `mean_surface_runoff_rate_anomaly` |
| `ssro` | `mean_sub_surface_runoff_rate_anomaly` |
| `ewss` | `east_west_surface_stress_anomalous_rate_of_accumulation` |
| `nsss` | `north_south_surface_stress_anomalous_rate_of_accumulation` |
| `tsi` | `solar_insolation_anomalous_rate_of_accumulation` |
