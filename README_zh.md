# C3STools

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[English](README.md) | **中文文档** | [能力目录文档](docs/CATALOG.md)

**C3STools** 是一款面向 **Copernicus Climate Data Store (CDS) C3S 季节预报数据**的离线优先、约束校验型命令行工具与 Python 工具库，完整覆盖官方全部 **7 个季节预报数据集（Stream）**与 **9 个业务预报中心**。

C3STools 内置一份经过压缩的官方 CDS 约束能力快照（仅 `135 KiB`）：所有中心、系统版本、变量、气压层、起报年月、预报时效和产品类型的合法性都在**本地离线阶段**完成核验与任务拆分，再通过严格串行、可断点续传、队列友好的下载引擎执行，彻底避免盲目提交无效 CDS 请求。

---

## 核心特性

* **100% 离线规划与体量预估**：不触发任何 CDS API 即可秒级校验多模式查询，输出精确任务数、各中心选定系统版本、跳过单元格原因及预估磁盘占用。
* **全覆盖 7 大数据集与 9 大预报中心**：统一管理月统计单层、月统计气压层、月平均海洋、后处理距平以及逐日/次日原始场，支持 `ecmwf`、`ukmo`、`meteo_france`、`dwd`、`cmcc`、`ncep`、`jma`、`eccc`、`bom`。
* **一致的系统版本策略**：默认启用 `--system-policy consistent`，在同一请求时间窗内优先锁定单一全覆盖的最新系统（正确处理非单调版本号，例如 CMCC `3 < 35 < 4`），并支持按中心精准指定（`--systems ecmwf:51,cmcc:4,ukmo:604`）。
* **硬串行与账号保护机制**：跨平台单实例文件锁确保全机同一时刻仅 1 个在途 CDS 作业；自动复用本地已校验文件；`Ctrl+C` 或异常中断后自动通过 `job_id` 续接云端任务而不重复提交；遇 HTTP 429/队列拥堵自动阶梯冷却（`30/60/180/360` 分钟），遇 `401/403`/协议未签署错误立即熔断。
* **内置离线完整性校验**：原子化 `.part` 落盘前自动校验 GRIB（逐条按 section-0 总长度走查每条消息并核对 `7777` 结尾）、NetCDF-3/4 与 ZIP 封装 NetCDF（含压缩包内 `.nc` 头部检查），拒绝误保存的 HTML/JSON 错误页。
* **声明式多任务 Spec**：通过 JSON 配置文件（`--spec`）一次性编排多个数据集与多模式批量下载任务。

---

## 安装

```bash
git clone https://github.com/yuweikong/C3STools.git
cd C3STools
pip install -e .
```

可选开发依赖：

```bash
# 开发与测试依赖
pip install -e ".[dev]"
```

### 配置 CDS 凭证

离线查询（`inspect`）、任务预演（`--dry-run`）与文件校验（`verify`）均**无需凭证**。实际下载前请配置 `~/.cdsapirc`（或环境变量 `CDSAPI_URL` / `CDSAPI_KEY`）：

```ini
url: https://cds.climate.copernicus.eu/api
key: <YOUR-CDS-PERSONAL-ACCESS-TOKEN>
```

> 请先在 [Copernicus CDS 官网](https://cds.climate.copernicus.eu/) 对应数据集页面勾选同意 C3S 季节预报数据许可协议。

---

## 快速上手

### 1. 离线查看数据覆盖与别名

```bash
# 查看 7 个季节预报数据流
c3s inspect streams

# 查看各中心系统版本（按时间由旧到新）及年份覆盖
c3s inspect centres
c3s inspect coverage monthly-ocean

# 查看变量短别名、变量组与内置预设
c3s inspect vars monthly-single --centre ecmwf
c3s inspect presets
c3s inspect groups
```

### 2. 离线规划与体量预演（`--dry-run`）

```bash
# 多模式月统计核心 6 变量（t2m, msl, u10, v10, sst, sic）集合平均
c3s download \
  --preset monthly-core-ensmean \
  --centres ecmwf,cmcc,dwd,meteo_france,ukmo \
  --years 2017-2025 --months 1-12 \
  --out ./c3s_data --dry-run

# 月统计气压层：变量名 + --levels 自动展开，并按年打包请求
c3s download \
  --streams monthly-pressure \
  --centres ecmwf,cmcc \
  --vars z,t,u,v --levels 500,850 \
  --years 2020-2025 --months 1-12 \
  --bundle year --out ./c3s_data --dry-run

# 逐日北极 SST 与海冰密集度（24h 步长，每月 1 日起报）
c3s download \
  --preset daily-ocean-surface \
  --centres ecmwf \
  --years 2024-2025 --months 5,11 \
  --lead-hours 24-720:24 --area 90,-180,55,180 \
  --out ./c3s_data --dry-run
```

### 3. 启动可续传串行下载

确认 `--dry-run` 计划无误后去掉该参数即可执行；建议首次配合 `--limit 2` 做小批量连通测试：

```bash
c3s download \
  --preset monthly-core-ensmean \
  --centres ecmwf,cmcc \
  --years 2024-2025 --months 1-12 \
  --out ./c3s_data --limit 2
```

中断后直接重跑相同命令：已落盘且校验通过的文件自动跳过，尚未完成的云端 CDS 作业自动续接。

### 4. 运行声明式多任务 Spec

```bash
c3s download --spec examples/monthly_multimodel_core.json --out ./c3s_data --dry-run
c3s download --spec examples/daily_polar_seaice.json --years 2025 --out ./c3s_data --dry-run
```

### 5. 校验本地文件与刷新能力目录

```bash
# 批量校验目录下全部 GRIB / NetCDF / ZIP（或按 state.json 校验）
c3s verify ./c3s_data
c3s verify ./c3s_data --state-file ./c3s_data/.c3stools_state/state.json -v

# 查看、校验或在线刷新 CDS 能力目录
c3s catalog info
c3s catalog verify
c3s catalog refresh          # 写入 ~/.cache/c3stools/catalog，后续自动优先加载
c3s doc --out docs/CATALOG.md
```

---

## 支持的 7 个数据流（Streams）

| Stream | CDS 官方数据集 | 频率 | 格式 | 说明 |
|---|---|---|---|---|
| `monthly-single` | `seasonal-monthly-single-levels` | 月 | `grib`, `netcdf` | 38 个单层变量（`monthly_mean`、`ensemble_mean`、`hindcast_climate_mean`） |
| `monthly-pressure` | `seasonal-monthly-pressure-levels` | 月 | `grib`, `netcdf` | `z,t,q,u,v`，最多 12 个气压层（10–1000 hPa） |
| `monthly-ocean` | `seasonal-monthly-ocean` | 月 | `netcdf` (zip) | 12 个海洋/海冰变量（`mld`、`t20d`、`sss`、`zos`、`sit` 等），自动匹配 `hindcast`/`forecast` |
| `monthly-pp-single` | `seasonal-postprocessed-single-levels` | 月 | `grib`, `netcdf` | 后处理单层距平（仅 2017 年起实时预报段） |
| `monthly-pp-pressure` | `seasonal-postprocessed-pressure-levels` | 月 | `grib`, `netcdf` | 后处理气压层距平（仅 2017 年起实时预报段） |
| `daily-single` | `seasonal-original-single-levels` | 逐日/6h | `grib`, `netcdf` | 原始单层全集合成员，含逐日 `sst`、`sic` 及静态场 `lsm`/`orog` |
| `daily-pressure` | `seasonal-original-pressure-levels` | 逐日/12h | `grib`, `netcdf` | 原始气压层全集合成员（`z,t,q,u,v`） |

完整中心 × 系统 × 变量覆盖表见 [`docs/CATALOG.md`](docs/CATALOG.md)。

---

## 关键参数说明

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--system-policy` | `consistent` | `consistent`：在请求窗内优先锁定单一全覆盖最新系统（无单一全覆盖系统时回退 `latest` 并给出提示）；`latest`：按月取最新系统 |
| `--systems` | 自动 | 支持全局指定（`51`）或按中心指定（`ecmwf:51,cmcc:4,ukmo:604`） |
| `--bundle` | `month` | `month`（按月单文件）或 `year`（月数据流内将可用月份完全一致的变量合并为按年请求） |
| `--layout` | `centre` | `centre`：`<centre>/system<NNN>/<stream>/<product>/<vars>/<year>/...`；`stream`：`<stream>/<product>/<centre>/system<NNN>/...` |
| `--init-days` | `auto` | 逐日起报日：`auto`（优先 `01` 日）、`all` 或显式列表（`1,9,17,25`），文件名自带起报日标签防覆盖 |
| `--lead-hours` | `daily` | 逐日预报时效：`daily`（24h 步长）、`all` 或步长区间（`24-720:24`）；静态场 `lsm`/`orog` 自动保留 `0h` |
| `--cooldown-mins` | `30,60,180,360` | 触发 CDS 限流/队列拒绝时的阶梯冷却时长（分钟） |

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

# 确认计划后串行下载：
# engine = DownloadEngine(StateStore(Path("./c3s_data/.c3stools_state")))
# engine.run(plan.tasks)
```

---

## 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 全部计划任务完成（或 `--dry-run` 成功） |
| `1` | 存在失败任务，或参数/校验错误 |
| `2` | 认证/许可协议致命错误，或连续冷却次数达到上限 |
| `3` | 已有另一 C3STools 进程持有单实例锁 |
| `4` | 达到 `--limit` 上限后正常退出（仍有待处理任务） |
| `130` | 用户手动中断（`Ctrl+C`），已保存状态与 `job_id` 供下次续接 |

---

## 测试与开发

```bash
pytest -v
c3s catalog verify
```

## 许可协议

采用 MIT 协议开源，详见 [LICENSE](LICENSE)。
