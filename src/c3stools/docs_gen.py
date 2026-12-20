"""Generate ``docs/CATALOG.md`` from the active C3S seasonal forecast catalog."""

from __future__ import annotations

from pathlib import Path

from .catalog import Catalog
from .registry import ALIASES, ALL_CENTRES, CENTRE_LABELS, PRESETS, STREAMS, VAR_GROUPS


def render_catalog_markdown(catalog: Catalog) -> str:
    """Render a concise, structured Markdown capability reference from ``catalog``."""
    lines: list[str] = [
        "# C3S Seasonal Forecast Capability Catalog",
        "",
        f"> Generated from Copernicus CDS catalogue constraints snapshot (`{catalog.generated_utc}`).  ",
        "> Refresh anytime via `c3s catalog refresh` and regenerate this document via `c3s doc`.",
        "",
        "## 1. Datasets (7 Streams)",
        "",
        "| Stream | CDS Dataset | Freq | Vars | Years | Formats | Products / Notes |",
        "|---|---|---|---:|---|---|---|",
    ]

    for stream, spec in STREAMS.items():
        s = catalog.summary(stream)
        prods = ", ".join(s.get("products", [])) or spec.product_label
        fmts = ", ".join(spec.formats)
        lines.append(
            f"| `{stream}` | `{spec.dataset}` | {spec.frequency} | {s['variable_count']} | "
            f"{s['year_min']}-{s['year_max']} | {fmts} | {prods} |"
        )

    lines += [
        "",
        "## 2. Centres & Systems Coverage Matrix",
        "",
        "Systems are ordered chronologically (oldest to newest; e.g., CMCC `3 -> 35 -> 4`).",
        "",
    ]

    for stream, spec in STREAMS.items():
        s = catalog.summary(stream)
        lines.append(f"### `{stream}` (`{spec.dataset}`)")
        lines.append("")
        lines.append("| Centre | Systems (oldest -> newest) | Latest | Years | Vars | Details |")
        lines.append("|---|---|---|---|---:|---|")
        for c in ALL_CENTRES:
            cm = s["centres"].get(c)
            if not cm:
                lines.append(f"| `{c}` | — | — | — | 0 | not in dataset |")
                continue
            ordered = catalog.ordered_systems(stream, c)
            latest = ordered[-1]
            sm = cm["systems"][latest]
            details: list[str] = []
            if "products" in sm:
                details.append("products: " + ", ".join(sm["products"]))
            if "levels" in sm:
                details.append(f"{len(sm['levels'])} levels")
            if "lead_months" in sm:
                lms = sm["lead_months"]
                details.append(f"lm {lms[0]}-{lms[-1]}")
            if "lead_hours" in sm:
                lh = sm["lead_hours"]
                details.append(f"lh {lh['min']}-{lh['max']}h ({lh['count']} steps)")
            if "days" in sm:
                ds = sm["days"]
                details.append(f"days {ds[0]}..{ds[-1]} (n={len(ds)})")
            lines.append(
                f"| `{c}` ({CENTRE_LABELS[c]}) | {', '.join(ordered)} | `{latest}` | "
                f"{cm['year_min']}-{cm['year_max']} | {sm['variable_count']} | {'; '.join(details)} |"
            )
        lines.append("")

    lines += [
        "## 3. Built-in Presets",
        "",
        "| Preset | Streams | Variables | Product | Description |",
        "|---|---|---|---|---|",
    ]
    for p in PRESETS.values():
        lines.append(
            f"| `{p.name}` | `{','.join(p.streams)}` | `{p.vars}` | "
            f"`{p.products or 'auto'}` | {p.description} |"
        )

    lines += [
        "",
        "## 4. Variable Groups",
        "",
        "| Group | Expands To |",
        "|---|---|",
    ]
    for k, v in VAR_GROUPS.items():
        lines.append(f"| `{k}` | `{v}` |")

    lines += [
        "",
        "## 5. Short Variable Aliases by Stream",
        "",
    ]
    for stream in ("monthly-single", "monthly-pressure", "monthly-ocean", "daily-single", "monthly-pp-single"):
        table = ALIASES[stream]
        lines.append(f"### `{stream}`")
        lines.append("")
        lines.append("| Alias | Official CDS Variable Name |")
        lines.append("|---|---|")
        for alias, name in table.aliases.items():
            lines.append(f"| `{alias}` | `{name}` |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_catalog_markdown(catalog: Catalog, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(render_catalog_markdown(catalog))
    return out_path
