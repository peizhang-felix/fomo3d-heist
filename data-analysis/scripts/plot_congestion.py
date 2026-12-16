"""Render the receipt-level Fomo3D round-one evidence figure (report Figure 2) from local CSVs.

The figure carries no title or source line: the report caption gives both. Colours and font follow
Non-coder A's Figure 1 so the two figures read as one set.
"""
import csv
import json
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, GRID = "#1e2935", "#526575", "#dce3e4"
TEAL, STEEL, RED = "#205b54", "#9aa9b0", "#98473c"


def read_rows(name):
    with (ROOT / "data" / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def main():
    rows = read_rows("congestion_by_block.csv")
    events = {row["event"]: row for row in read_rows("events.csv")}
    buy, settle, withdraw = (events[k] for k in ("last_buy", "settlement", "withdrawal"))
    buy_h, settle_h, withdraw_h = (int(e["height"]) for e in (buy, settle, withdraw))
    heights = [int(r["height"]) for r in rows]
    shares = [100 * int(r["known_contract_gas"]) / int(r["gas_limit"]) for r in rows]
    hits = [int(r["height"]) for r in rows if 5 * int(r["known_contract_gas"]) > 4 * int(r["gas_limit"])]
    if len(hits) < 5 or hits != list(range(hits[0], hits[-1] + 1)):
        raise ValueError("Figure expects a single qualifying run for the identified contract")
    lower, upper = buy_h - 2, settle_h + 2

    summary = json.loads((ROOT / "data" / "handoff_summary.json").read_text(encoding="utf-8"))
    deadline = datetime.fromisoformat(summary["deadline_utc"])
    stamps = {int(r["height"]): parse_time(r["timestamp_utc"]) for r in rows}
    before = max(h for h, t in stamps.items() if t <= deadline)
    if stamps[before + 1] <= deadline:
        raise ValueError("Deadline must fall between two consecutive blocks")

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK,
                         "xtick.color": MUTED, "ytick.color": MUTED, "font.size": 11})
    fig = plt.figure(figsize=(11.7, 5.4), facecolor="white")
    series = fig.add_axes([.085, .37, .885, .6])
    series.bar(heights, shares, width=.70, color=[TEAL if h in hits else STEEL for h in heights], zorder=2)
    series.scatter([h for h, s in zip(heights, shares) if lower <= h <= upper and s == 0],
                   [0 for h, s in zip(heights, shares) if lower <= h <= upper and s == 0],
                   s=16, color=STEEL, zorder=4)
    series.axhline(80, color=RED, lw=1.3, linestyle=(0, (5, 3)), zorder=3)
    series.text(lower - .4, 82, "80% threshold", color=RED, va="bottom", fontsize=10.5)
    series.axvline(before + .5, color=INK, lw=1.1, linestyle=(0, (2, 2)), zorder=3)
    series.text(before + .62, 50, f"Round deadline\n{deadline:%H:%M:%S} UTC", color=INK,
                fontsize=10.5, va="center", ha="left")
    series.set_xlim(lower - .6, upper + .6)
    series.set_ylim(-2, 105)
    series.set_yticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    series.set_ylabel("Share of block gas limit")
    series.set_xticks([buy_h - 2, buy_h, hits[0], hits[0] + 3, hits[0] + 6, hits[-1], settle_h + 2])
    series.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{int(x):,}"))
    series.set_xlabel("Block height", labelpad=6)
    series.grid(axis="y", color=GRID, lw=.7, zorder=0)
    series.set_axisbelow(True)
    series.spines[["top", "right", "left"]].set_visible(False)
    series.spines["bottom"].set_color(GRID)
    series.tick_params(axis="y", length=0)
    series.tick_params(axis="x", length=3, color=GRID)

    def gap(event):
        return int((parse_time(event["timestamp_utc"]) - parse_time(buy["timestamp_utc"])).total_seconds())

    milestones = (
        (.085, "Last key purchase", buy, "reference point"),
        (.39, "Round settlement", settle, f"+{settle_h - buy_h} heights, +{gap(settle)} s after purchase"),
        (.695, "Prize withdrawal", withdraw, f"+{withdraw_h - buy_h} heights, +{gap(withdraw)} s after purchase"),
    )
    for x, title, event, interval in milestones:
        fig.text(x, .165, title, fontsize=11, weight="bold", color=INK)
        fig.text(x, .105, f"Block {int(event['height']):,}  ·  {event['timestamp_utc'][11:19]} UTC",
                 fontsize=10, color=INK)
        fig.text(x, .05, interval, fontsize=10, color=MUTED)
    path = ROOT / "figures" / "congestion_evidence.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=220, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
