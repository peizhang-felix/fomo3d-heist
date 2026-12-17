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
import matplotlib.patheffects as effects

ROOT = Path(__file__).resolve().parents[1]


def read_rows(name):
    with (ROOT / "data" / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def main():
    rows = read_rows("congestion_by_block.csv")
    events = {row["event"]: row for row in read_rows("events.csv")}
    buy, settle = events["last_buy"], events["settlement"]
    buy_h, settle_h = int(buy["height"]), int(settle["height"])
    heights = [int(r["height"]) for r in rows]
    shares = [100 * int(r["known_contract_gas"]) / int(r["gas_limit"]) for r in rows]
    hits = [int(r["height"]) for r in rows if 5 * int(r["known_contract_gas"]) > 4 * int(r["gas_limit"])]
    if len(hits) < 5 or hits != list(range(hits[0], hits[-1] + 1)):
        raise ValueError("Figure expects a single qualifying run for the identified contract")
    first, last = buy_h - 2, settle_h + 2
    if heights != list(range(heights[0], heights[-1] + 1)):
        raise ValueError("Expected consecutive block heights")
    window = slice(heights.index(first), heights.index(last) + 1)
    heights, shares = heights[window], shares[window]

    summary = json.loads((ROOT / "data" / "handoff_summary.json").read_text(encoding="utf-8"))
    deadline = datetime.fromisoformat(summary["deadline_utc"])
    stamps = {int(r["height"]): parse_time(r["timestamp_utc"]) for r in rows}
    before = max(h for h, t in stamps.items() if t <= deadline)
    if stamps[before + 1] <= deadline:
        raise ValueError("Deadline must fall between two consecutive blocks")

    cut = heights.index(before + 1)
    # The dotted boundary separates blocks by timestamp. The x axis is block height.
    ink, teal, grey, red = "#203442", "#205b54", "#80969e", "#9c432c"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5,
                         "text.color": ink, "axes.labelcolor": ink,
                         "xtick.color": ink, "ytick.color": ink})
    fig, ax = plt.subplots(figsize=(6.5, 2.50), facecolor="white")
    fig.subplots_adjust(left=.116, right=.954, top=.962, bottom=.225)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dce4e6", linewidth=.55)
    ax.bar(heights, shares, width=.70, color=[teal if s > 80 else grey for s in shares])
    zeros = [h for h, s in zip(heights, shares) if s == 0]
    ax.scatter(zeros, [0] * len(zeros), color=grey, s=7, linewidths=0, zorder=4)
    line = ax.axhline(80, color=red, lw=.9, linestyle=(0, (4, 3)), zorder=3)
    line.set_path_effects([effects.Stroke(linewidth=1.85, foreground="white"), effects.Normal()])
    ax.text(first - .42, 83, "80% threshold", color=red, fontsize=8, va="bottom")
    ax.axvline(heights[cut] - .5, color=ink, lw=1, linestyle=(0, (1.3, 1.7)))
    ax.text(heights[cut] - .26, 54, "Deadline", fontsize=8.2, va="center")
    ax.set_xlim(first - .6, last + .6)
    ax.set_ylim(-2, 104)
    ax.set_yticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    ax.set_ylabel("Share of block gas limit", fontsize=9)
    ticks = [first, hits[0], hits[0] + 3, hits[0] + 6, hits[-1], last]
    ax.set_xticks(ticks, [f"{h:,}" for h in ticks], fontsize=8)
    ax.set_xlabel("Block height", fontsize=9, labelpad=4)
    ax.tick_params(axis="both", length=0, pad=3)
    for s in ax.spines.values():
        s.set_visible(False)
    out = ROOT / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "congestion_evidence.png", dpi=480)
    plt.close(fig)


if __name__ == "__main__":
    main()
