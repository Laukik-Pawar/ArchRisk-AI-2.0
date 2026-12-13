"""Plot the saved midterm sensitivity analysis."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

data = json.loads(Path("results/final/midterm_comparison.json").read_text(encoding="utf-8"))
keys = ["full", "reduced", "extracted"]
names = ["Full reference", "Reduced reference", "LLM extraction"]
c = data["comparisons"]
colors = ["#64748b", "#a32638", "#2563eb"]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.5))
for ax, field, title in [(axes[0], "shared_spearman", "Structural rank agreement"), (axes[1], "shared_observed_spearman", "Agreement with observed failures")]:
    vals = [c[k][field] for k in keys]
    bars = ax.barh(names, vals, color=colors)
    ax.bar_label(bars, fmt="%.3f", padding=3)
    ax.set_xlim(0, 1.15)
    ax.set_xlabel("Spearman correlation")
    ax.set_title(title, fontsize=11)
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=.2)
x = np.arange(2)
ax = axes[2]
a = ax.bar(x-.18, [100*c[k]["shared_mae"] for k in keys[1:]], .36, label="Native denominator", color="#a32638")
b = ax.bar(x+.18, [100*c[k]["fixed_denominator_mae"] for k in keys[1:]], .36, label="Fixed denominator", color="#64748b")
ax.bar_label(a, fmt="%.2f", padding=3)
ax.bar_label(b, fmt="%.2f", padding=3)
ax.set_xticks(x, ["Reduced", "Extracted"])
ax.set_ylabel("MAE (percentage points)")
ax.set_title("Structural impact error", fontsize=11)
ax.set_ylim(0, 2.9)
ax.legend(fontsize=8)
fig.suptitle("Astronomy Shop: missing-node and dependency sensitivity", fontsize=15)
fig.text(.5,.015,"All comparisons use 19 shared components (90.48% coverage); full reference contains 21.",ha="center",fontsize=10)
fig.tight_layout(rect=(0,.05,1,.92))
out = Path("figures/final/missing_node_comparison.png")
out.parent.mkdir(parents=True,exist_ok=True)
fig.savefig(out,dpi=200,bbox_inches="tight")
plt.close(fig)
print(f"Saved {out}")
