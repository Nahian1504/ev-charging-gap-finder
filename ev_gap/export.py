from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from . import config
from .revenue import add_revenue, scenario

ACCENT, MUTED, INK, SOFT_INK = "#2a78d6", "#c9c8c2", "#1f1f1d", "#5f5e58"


def write_tableau(folder: Path, views: dict[str, pd.DataFrame]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    zips = add_revenue(views["zips"], scenario("Base"))
    rank = views["priority"].set_index("zip")["priority_rank"]
    zips["priority_rank"] = zips["zip"].map(rank).astype("Int64")
    zips["is_top_10"] = (zips["priority_rank"] <= config.TOP_N).fillna(False).map({True: "Yes", False: "No"})
    for frame, name in [
        (zips, "tableau_zip_metrics.csv"),
        (views["stations"], "tableau_stations.csv"),
        (views["counties"], "tableau_county_metrics.csv"),
        (views["utilities"], "tableau_utility_load.csv"),
    ]:
        frame.round(4).to_csv(folder / name, index=False)


def draw_preview(path: Path, zips: pd.DataFrame, priority: pd.DataFrame, label: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    top = priority.head(config.TOP_N)
    rest = zips[~zips["zip"].isin(top["zip"])]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK})
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5.6), width_ratios=[1.45, 1], facecolor="white")
    scale = 420 / max(zips["ev_count"].max(), 1)
    for frame, color, name in [(rest, MUTED, "Other ZIPs"), (top, ACCENT, "Top 10 gaps")]:
        left.scatter(
            frame["longitude"],
            frame["latitude"],
            s=frame["ev_count"] * scale + 6,
            color=color,
            edgecolor="white",
            linewidth=0.8,
            alpha=0.9,
            label=name,
        )
    left.set_aspect(1.47)  
    left.axis("off")
    left.set_title("Where the gaps are (circle size = EVs registered)", loc="left", fontsize=11)
    legend = left.legend(loc="upper left", bbox_to_anchor=(0, 0), ncol=2, frameon=False)
    for handle in legend.legend_handles:
        handle.set_sizes([60])

    bars = top.iloc[::-1]
    names = bars["zip"] + "  " + bars["county"]
    right.barh(names, bars["port_gap"], color=ACCENT, height=0.6)
    for y, value in enumerate(bars["port_gap"]):
        right.text(value, y, f"  {value:,.0f}", va="center", color=SOFT_INK)
    right.set_title("Ports needed to reach the state average", loc="left", fontsize=11)
    right.spines[:].set_visible(False)
    right.set_xticks([])
    right.tick_params(length=0, colors=SOFT_INK)
    right.margins(x=0.12)
    fig.suptitle(f"{label}Washington charger deserts", x=0.02, ha="left", fontsize=15, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def replace_block(text: str, name: str, content: str) -> str:
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    if start not in text or end not in text:
        raise ValueError(f"Markers for '{name}' not found.")
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    return f"{before}{start}\n{content.strip()}\n{end}{after}"


def results_markdown(views: dict[str, pd.DataFrame]) -> str:
    zips, priority = views["zips"], views["priority"]
    state_ratio = zips["state_evs_per_port"].iloc[0]
    gap_levels = ["No public chargers", "Severe gap", "Underserved"]
    flagged = zips[zips["access_level"].isin(gap_levels)]
    removed = int((flagged["gap_holds_nearby"] == 0).sum())
    top = add_revenue(priority.head(config.TOP_N), scenario("Base"))
    lines = [
        f"- Washington averages **{state_ratio:,.1f} EVs per public charging port** "
        f"({zips['ev_count'].sum():,} EVs, {zips['total_ports'].sum():,} ports).",
        f"- **{len(flagged):,} ZIPs** look underserved on their own. Counting chargers within "
        f"{config.NEARBY_MILES:.0f} miles rules out {removed:,}, which leaves "
        f"**{len(priority):,} real gaps**.",
        f"- The top {len(top)} would need about **{top['port_gap'].sum():,.0f} more ports** to "
        "match the state average.",
    ]
    if len(views["utilities"]):
        utility = views["utilities"].iloc[0]
        lines.append(
            f"- Closing every gap adds the most load to **{utility['utility']}**: "
            f"about {utility['added_peak_mw']:,.1f} MW at peak."
        )
    lines += [
        "",
        "| Rank | ZIP | County | EVs | Ports | EVs per port | Ports missing | Potential revenue per day |",
        "|---:|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in top.itertuples():
        ratio = "none" if pd.isna(r.evs_per_port) else f"{r.evs_per_port:,.0f}"
        lines.append(
            f"| {r.priority_rank} | {r.zip} | {r.county} | {r.ev_count:,} | {r.total_ports:,} "
            f"| {ratio} | {r.port_gap:,.0f} | ${r.potential_revenue_day:,.0f} |"
        )
    lines += ["", "![Map and ranking of the largest charger gaps](assets/gap_preview.png)"]
    return "\n".join(lines)
