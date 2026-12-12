"""Compare real fault injection on the Astronomy Shop with the predicted risk.

Input : results/fault_injection.json   (made by fault_injection/run_faults.py)
        results/final/node_predictions.csv (made by src/experiment.py)
Output: results/final/fault_analysis.json, figures/final/fault_vs_predicted.png

Observed impact of a component = share of the 12 user journeys that fail while
its container is stopped. It is compared (Spearman, top-5 overlap) with:
    label_all_edges   simulation treating every dependency as hard
    label_hard_only   simulation without the 13 soft edges (the training label)
    graphgps / gcn / gin / random_forest   model predictions (mean over seeds)
    composite, in_degree                   graph heuristics
It also checks each soft-edge claim from slide 13: stopping flagd, email or
kafka should not make checkout or browsing fail.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import build_graph as bg
import risk_data as rd

SOFT_CHECKS = {   # provider -> journeys that must still pass if the edge is truly soft
    "flagd": ["home_page", "list_products", "product_detail", "add_to_cart", "view_cart",
              "checkout", "recommendations", "ads", "shipping_quote", "currency_list"],
    "email": ["checkout"],
    "kafka": ["checkout"],
}


def predictions(path="results/final/node_predictions.csv"):
    p = pd.read_csv(path)
    p = p[p.system == "astronomy_shop"]
    cols = [c for c in p.columns if c.startswith("pred_")]
    return p.groupby("component")[cols].mean()


def analyse(fi, preds, out_json=None, out_fig=None):
    truth = rd.load_truth("astronomy_shop")
    comps = [c for c in truth.nodes if c in fi["outage"]]
    n_j = len(fi["baseline"])
    observed = {c: len(fi["outage"][c]["failed"]) / n_j for c in comps}
    hard = truth.label()
    allg = {v: len(nx.ancestors(truth.g, v)) / (len(truth.nodes) - 1) for v in truth.g}
    comp = bg.composite(truth.g)
    ind = dict(truth.g.in_degree())
    series = {"label_all_edges": allg, "label_hard_only": hard, "composite": comp,
              "in_degree": ind}
    for col in preds.columns:
        series[col.replace("pred_", "")] = preds[col].to_dict()
    obs = np.array([observed[c] for c in comps])
    out = {"components_tested": len(comps), "journeys": n_j,
           "baseline_all_pass": all(fi["baseline"].values()),
           "observed_impact": observed, "agreement_with_observed": {}}
    for name, s in series.items():
        v = np.array([s.get(c, 0.0) for c in comps], float)
        rho = spearmanr(v, obs).statistic if len(set(v)) > 1 and len(set(obs)) > 1 else 0.0
        a = bg.agreement({c: observed[c] for c in comps}, {c: s.get(c, 0.0) for c in comps})
        out["agreement_with_observed"][name] = {"spearman": round(float(rho), 3),
                                                "top5_jaccard": a["top5_jaccard"]}
    checks = {}
    for prov, must in SOFT_CHECKS.items():
        if prov in fi["outage"]:
            failed = set(fi["outage"][prov]["failed"]) & set(must)
            checks[prov] = {"journeys_that_should_pass": must,
                            "failed_anyway": sorted(failed),
                            "soft_claim_holds": not failed}
    out["soft_edge_checks"] = checks
    out["flags"] = {f: v["failed"] for f, v in fi.get("flags", {}).items()}
    if out_json:
        Path(out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    if out_fig:
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
        for ax, key, title in [(axes[0], "label_hard_only", "Simulated impact (hard edges)"),
                               (axes[1], "graphgps", "GraphGPS predicted impact")]:
            if key not in series:
                continue
            x = [series[key].get(c, 0.0) for c in comps]
            ax.scatter(x, obs, s=60, color="#2a78d6", edgecolors="white", linewidths=1.5)
            for c, xi, yi in zip(comps, x, obs):
                if yi > 0 or xi > 0.2:
                    ax.annotate(c, (xi, yi), xytext=(4, 4), textcoords="offset points", fontsize=8)
            rho = out["agreement_with_observed"][key]["spearman"]
            ax.set_title(f"{title}  (Spearman {rho:.2f})", loc="left", fontsize=11)
            ax.set_xlabel("predicted / simulated")
            ax.grid(alpha=0.3)
        axes[0].set_ylabel("Share of user journeys that failed")
        fig.suptitle("Real outages on the Astronomy Shop vs predicted risk", x=0.01, ha="left")
        fig.tight_layout()
        Path(out_fig).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_fig, dpi=160)
        plt.close(fig)
    return out


def main():
    p = Path("results/fault_injection.json")
    if not p.exists():
        raise SystemExit("results/fault_injection.json not found. Run fault_injection/run_faults.py "
                         "on a machine with Docker first (see fault_injection/README.md).")
    out = analyse(json.loads(p.read_text(encoding="utf-8")), predictions(),
                  "results/final/fault_analysis.json", "figures/final/fault_vs_predicted.png")
    for k, v in out["agreement_with_observed"].items():
        print(f"  {k:18s} Spearman {v['spearman']:+.2f}  top-5 Jaccard {v['top5_jaccard']:.2f}")
    for k, v in out["soft_edge_checks"].items():
        print(f"  soft edges into {k}: {'hold' if v['soft_claim_holds'] else 'FAIL ' + str(v['failed_anyway'])}")


if __name__ == "__main__":
    main()
