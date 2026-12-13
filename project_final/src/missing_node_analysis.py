import json
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import risk_data as rd

truth = rd.load_truth("astronomy_shop")

missing = ["flagd-ui", "image-provider"]

full = truth.g.copy()
full.remove_edges_from(truth.soft)

assert all(n in full for n in missing)

reduced = full.copy()
reduced.remove_nodes_from(missing)


def impact(graph, denominator):
    return {
        n: len(nx.ancestors(graph, n)) / denominator
        for n in graph
    }


baseline = impact(full, len(full) - 1)
partial = impact(reduced, len(reduced) - 1)
fixed = impact(reduced, len(full) - 1)

shared = sorted(reduced.nodes())

df = pd.DataFrame([
    {
        "component": n,
        "full_impact": baseline[n],
        "reduced_impact": partial[n],
        "fixed_denominator_impact": fixed[n],
        "absolute_difference": abs(
            baseline[n] - partial[n]
        )
    }
    for n in shared
])

df["full_rank"] = df.full_impact.rank(
    ascending=False, method="min"
)
df["reduced_rank"] = df.reduced_impact.rank(
    ascending=False, method="min"
)
df["rank_change"] = df.reduced_rank - df.full_rank


def top5(scores):
    threshold = sorted(
        scores.values(), reverse=True
    )[4]
    return {n for n, v in scores.items()
            if v >= threshold}


a = top5(baseline)
b = top5(partial)

faults = json.loads(
    Path("results/fault_injection.json").read_text(
        encoding="utf-8"
    )
)

summary = {
    "reference_nodes": len(full),
    "remaining_nodes": len(reduced),
    "node_coverage": len(reduced) / len(full),
    "missing_nodes": missing,
    "removed_hard_edges":
        full.number_of_edges() - reduced.number_of_edges(),
    "shared_node_spearman": float(
        spearmanr(
            df.full_impact,
            df.reduced_impact
        ).statistic
    ),
    "mean_absolute_difference": float(
        df.absolute_difference.mean()
    ),
    "fixed_denominator_mae": float(
        np.mean([
            abs(baseline[n] - fixed[n])
            for n in shared
        ])
    ),
    "top5_jaccard": len(a & b) / len(a | b),
    "missing_node_effects": {
        n: {
            "structural_impact": baseline[n],
            "failed_journeys":
                faults["outage"][n]["failed"],
            "observed_impact":
                len(faults["outage"][n]["failed"])
                / len(faults["baseline"])
        }
        for n in missing
    }
}

out = Path("results/final")
out.mkdir(parents=True, exist_ok=True)

df.to_csv(
    out / "missing_node_analysis.csv",
    index=False
)

(out / "missing_node_analysis.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print(json.dumps(summary, indent=2))
print("\nComponent-level results:")
print(df.to_string(index=False))