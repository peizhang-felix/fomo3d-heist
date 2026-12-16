"""Plot the observed block gas utilization and three Fomo3D round-one events."""

import csv
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator, PercentFormatter


ROOT = Path(__file__).resolve().parents[1]
EVENTS = {
    "last_buy": ("Last key purchase", "#14675D", -2),
    "settlement": ("Round settlement", "#A24F1E", 2),
    "withdrawal": ("Prize withdrawal", "#614A8E", 0),
}


def read_csv(filename):
    with (ROOT / "data" / filename).open(encoding="utf-8-sig", newline="") as infile:
        return list(csv.DictReader(infile))


def main():
    blocks = sorted(read_csv("blocks.csv"), key=lambda row: int(row["height"]))
    heights = [int(row["height"]) for row in blocks]
    if heights != list(range(6191880, 6191971)):
        raise ValueError("Expected one row for each block from 6,191,880 to 6,191,970.")
    usage = [100 * int(row["gas_used"]) / int(row["gas_limit"]) for row in blocks]
    events = read_csv("events.csv")
    if sorted(row["event"] for row in events) != sorted(EVENTS):
        raise ValueError("Expected exactly one purchase, settlement and withdrawal.")

    fig, (timeline, series) = plt.subplots(
        2, 1, figsize=(11.5, 5.5), sharex=True,
        gridspec_kw={"height_ratios": [1, 3.4]},
    )
    fig.subplots_adjust(left=0.085, right=0.975, top=0.80, bottom=0.20, hspace=0.02)
    fig.suptitle(
        "Block usage and game events in Fomo3D round one",
        x=0.085, y=0.97, ha="left", fontsize=19, fontweight="bold", color="#172733",
    )
    first_date = datetime.fromisoformat(blocks[0]["timestamp_utc"].replace("Z", "+00:00"))
    fig.text(0.085, 0.865, f"Ethereum mainnet  |  {first_date:%d %B %Y}  |  91 blocks",
             fontsize=11, color="#435767")
    timeline.set_ylim(0, 1)
    timeline.axis("off")
    series.plot(heights, usage, lw=1.45, color="#25577A", marker="o", ms=2.5, zorder=3)
    for row in events:
        event = row["event"]
        label, color, label_offset = EVENTS[event]
        height = int(row["height"])
        label_position = height + label_offset
        time = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
        timeline.vlines(height, 0, 0.35, color=color, lw=1.1)
        timeline.scatter(height, 0.35, s=22, color=color, zorder=3)
        timeline.text(label_position, 0.84, label, color=color, ha="center", fontsize=10,
                      fontweight="bold")
        timeline.text(label_position, 0.51, f"{height:,} · {time:%H:%M:%S} UTC",
                      color="#435767", ha="center", fontsize=8)
        series.axvline(height, color=color, ls="--", lw=1, alpha=0.8, zorder=2)

    series.set(xlim=(heights[0] - 1, heights[-1] + 1), ylim=(0, 103),
               xlabel="Block height", ylabel="Gas used / block gas limit")
    series.xaxis.set_major_locator(MultipleLocator(10))
    series.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    series.yaxis.set_major_locator(MultipleLocator(25))
    series.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    series.tick_params(colors="#435767", labelsize=9)
    series.spines[["top", "right"]].set_visible(False)
    series.spines[["left", "bottom"]].set_color("#A4B2BA")
    series.grid(axis="y", color="#DCE3E7", lw=0.8)
    fig.text(0.085, 0.045, "Source: Blockscout, Ethereum mainnet. Each point includes all transactions "
             "in one block. Attribution requires transaction-level evidence.",
             fontsize=9, color="#435767")
    output = ROOT / "figures" / "timeline.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
