"""Risk tiers: K-means on GraphGPS embeddings (the reported method, fixed on
the midterm slides) compared with K-means on the predicted risk score alone.

Added after the main results, as a check, not to replace the method: the
embedding tiers put about half of all components in "high". Both tierings
are scored against tiers of the simulation label (adjusted Rand index), with
the recall of the true high tier and the share of components called high.
Reads results/final/node_predictions.csv; writes results/final/tier_comparison.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from experiment import tiers_from


def compare(path="results/final/node_predictions.csv"):
    p = pd.read_csv(path)
    rows = []
    for (system, seed), g in p.groupby(["system", "seed"]):
        true = g.tier_true.values
        variants = {"embedding_kmeans (reported)": g.tier_pred.values}
        for col in ("pred_graphgps", "pred_gin", "pred_gcn", "pred_random_forest"):
            variants[f"score_kmeans ({col[5:]})"] = tiers_from(g[col].values, seed=int(seed))
        for name, t in variants.items():
            rows.append({"system": system, "seed": seed, "method": name,
                         "ari": adjusted_rand_score(true, t),
                         "high_tier_recall": float(np.mean(t[true == 2] == 2)),
                         "share_called_high": float(np.mean(t == 2))})
    d = pd.DataFrame(rows)
    per_seed = d.groupby(["seed", "method"])[["ari", "high_tier_recall", "share_called_high"]].mean()
    out = {}
    for m, g in per_seed.groupby(level="method"):
        out[m] = {c: {"mean": round(float(g[c].mean()), 3), "sd": round(float(g[c].std(ddof=1)), 3)}
                  for c in g.columns}
    out["share_high_in_label_tiers"] = round(float((p.tier_true == 2).mean()), 3)
    return out


if __name__ == "__main__":
    res = compare()
    Path("results/final/tier_comparison.json").write_text(json.dumps(res, indent=2) + "\n",
                                                          encoding="utf-8")
    for k, v in res.items():
        if isinstance(v, dict):
            print(f"  {k:36s} ARI {v['ari']['mean']:.2f}  high recall {v['high_tier_recall']['mean']:.2f}"
                  f"  called high {v['share_called_high']['mean']:.2f}")
