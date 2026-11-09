"""Generate tradeoff figure (cut-off rate vs median latency) for B0, B1, and VaniSTU."""

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def main():
    root = Path(__file__).resolve().parents[1]
    res_path = root / "eval" / "results" / "phase5.json"
    with open(res_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    systems = data["systems"]

    names = ["B0", "B1", "VaniSTU"]
    labels = ["B0 (Prisma 500ms)", "B1 (Prisma 1500ms)", "VaniSTU (Spectral STU + Rules)"]
    colors = ["#F59E0B", "#6B7280", "#2DD4BF"]

    cutoffs = [systems[n]["premature_cutoff_rate"] * 100 for n in names]
    latencies = [systems[n]["median_added_latency_ms"] if systems[n]["median_added_latency_ms"] is not None else 1500.0 for n in names]
    latency_labels = [
        f"{systems[n]['median_added_latency_ms']:.0f} ms" if systems[n]["median_added_latency_ms"] is not None else ">1500 ms (no fire)"
        for n in names
    ]

    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(8, 5), dpi=140)
    fig.patch.set_facecolor("#0B0D10")
    ax.set_facecolor("#12151B")

    # Grid
    ax.grid(True, linestyle="--", alpha=0.25, color="#374151")

    # Scatter points
    for i, name in enumerate(names):
        ax.scatter(latencies[i], cutoffs[i], color=colors[i], s=160, zorder=5, label=labels[i])
        offset_y = 3 if cutoffs[i] < 50 else -7
        ax.annotate(
            f"{name}\n({latency_labels[i]}, {cutoffs[i]:.1f}%)",
            (latencies[i], cutoffs[i]),
            textcoords="offset points",
            xytext=(12, offset_y),
            color="#E8EAED",
            fontsize=9,
            fontfamily="sans-serif",
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#181C24", edgecolor="#23272F", alpha=0.9),
        )

    ax.set_xlabel("Median Added Latency at Turn-End (ms)", fontsize=11, color="#E8EAED", labelpad=10)
    ax.set_ylabel("Premature Cut-Off Rate (%) [Lower is Better]", fontsize=11, color="#E8EAED", labelpad=10)
    ax.set_title("VaniSTU vs Baselines: Turn-End Latency vs Premature Cut-Off Tradeoff", fontsize=12, color="#E8EAED", pad=14, fontweight="bold")

    ax.tick_params(colors="#9CA3AF")
    for spine in ax.spines.values():
        spine.set_color("#23272F")

    ax.set_xlim(200, 1800)
    ax.set_ylim(-5, 100)

    legend = ax.legend(frameon=True, facecolor="#181C24", edgecolor="#23272F", fontsize=9, loc="upper right")
    for text in legend.get_texts():
        text.set_color("#E8EAED")

    fig.tight_layout()
    out_png = root / "docs" / "tradeoff.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png)
    print(f"Generated {out_png}")

if __name__ == "__main__":
    main()
