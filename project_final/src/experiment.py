"""Train and evaluate the risk models: leave-one-system-out, several seeds.

For every seed and every held-out system S:
  train  : true graphs + variants of the other four systems
  test   : S's true graph + S's variants (never seen in training)
  models : RandomForest (features only), GCN, GIN (ablation), GraphGPS
  heuristics (no training): composite score (0.4 in + 0.2 out + 0.4 betweenness)
             and in-degree (number of direct dependents)
  metrics per test graph: MAE (models only), Spearman, Kendall tau-b and
             tie-aware top-5 Jaccard against the hard-edge failure-impact label
Extra analyses on S's true graph: GraphGPS attention ranking, K-means risk
tiers on GraphGPS node embeddings, and the end-to-end pipeline test (models
applied to the LLM-extracted graph, scored against the true label).

Usage: python src/experiment.py [--seeds 5] [--variants 30] [--quick] [--out results/final]
Writes results/final/*.csv|json
"""
import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

import build_graph as bg
import risk_data as rd
import risk_models as rm

OUT = Path("results/final")
EXTRACTED = ["online_boutique", "astronomy_shop", "bank_of_anthos", "social_network"]
MODELS = ["random_forest", "gcn", "gin", "graphgps"]
HEURISTICS = ["composite", "in_degree"]


def safe(f, a, b):
    if len(set(np.round(a, 9))) < 2 or len(set(np.round(b, 9))) < 2:
        return 0.0
    return float(f(a, b).statistic)


def metrics(pred, true, with_mae=True):
    pred, true = np.asarray(pred, float), np.asarray(true, float)
    nodes = range(len(true))
    tp = bg.top_k_with_ties({i: pred[i] for i in nodes})
    tt = bg.top_k_with_ties({i: true[i] for i in nodes})
    return {"mae": float(np.mean(np.abs(pred - true))) if with_mae else np.nan,
            "spearman": safe(spearmanr, pred, true),
            "kendall": safe(kendalltau, pred, true),
            "top5_jaccard": len(tp & tt) / len(tp | tt)}


def heuristic_scores(ag, kind):
    if kind == "composite":
        s = bg.composite(ag.g)
    else:
        s = dict(ag.g.in_degree())
    return np.array([s[n] for n in ag.nodes], float)


def tiers_from(values, k=3, seed=0):
    """K-means on values (n x d); clusters renamed 2=high, 1=medium, 0=low by
    the mean of the first column."""
    values = np.asarray(values, float)
    if values.ndim == 1:
        values = values[:, None]
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(values)
    means = [values[km.labels_ == c, 0].mean() for c in range(k)]
    rank = {c: r for r, c in enumerate(np.argsort(means))}
    return np.array([rank[c] for c in km.labels_])


def run(seeds, n_var, quick=False):
    OUT.mkdir(parents=True, exist_ok=True)
    truths = {s: rd.load_truth(s) for s in rd.SYSTEMS}
    rows, node_rows, att_rows, tier_rows, pipe_rows = [], [], [], [], []
    t0 = time.time()
    for seed in seeds:
        graphs = {s: [truths[s]] + rd.variants(truths[s], n_var, seed) for s in rd.SYSTEMS}
        for held in rd.SYSTEMS:
            train_ags = [ag for s in rd.SYSTEMS if s != held for ag in graphs[s]]
            emb = rd.TextEmbedder(seed=seed).fit(
                [rd.node_text(ag, n) for ag in train_ags for n in ag.nodes])
            train = [rm.to_data(ag, emb) for ag in train_ags]
            test_ags = graphs[held]
            test = [rm.to_data(ag, emb) for ag in test_ags]
            fitted = {"random_forest": rm.train_rf(train, seed)}
            for kind in ("gcn", "gin", "graphgps"):
                fitted[kind] = rm.train_gnn(kind, train, seed, epochs=60 if quick else 300)

            def predict(name, d):
                m = fitted[name]
                return m.predict(d.x.numpy()) if name == "random_forest" else rm.predict_gnn(m, d)

            for ag, d in zip(test_ags, test):
                y = d.y.numpy()
                for name in MODELS:
                    rows.append({"seed": seed, "held_out": held, "graph": ag.name, "method": name,
                                 **metrics(predict(name, d), y)})
                for h in HEURISTICS:
                    rows.append({"seed": seed, "held_out": held, "graph": ag.name, "method": h,
                                 **metrics(heuristic_scores(ag, h), y, with_mae=False)})

            # ---- analyses on the true graph of the held-out system
            ag, d = test_ags[0], test[0]
            y = d.y.numpy()
            preds = {name: predict(name, d) for name in MODELS}
            for i, n in enumerate(ag.nodes):
                node_rows.append({"seed": seed, "system": held, "component": n,
                                  "type": ag.attrs[n]["type"], "label": y[i],
                                  **{f"pred_{k}": float(v[i]) for k, v in preds.items()}})
            att = fitted["graphgps"].attention_received(d)
            comp = heuristic_scores(ag, "composite")
            att_rows.append({"seed": seed, "system": held,
                             "attention_vs_label": safe(spearmanr, att, y),
                             "attention_vs_composite": safe(spearmanr, att, comp),
                             "composite_vs_label": safe(spearmanr, comp, y),
                             "graphgps_pred_vs_label": safe(spearmanr, preds["graphgps"], y)})
            for i, n in enumerate(ag.nodes):
                node_rows[-len(ag.nodes) + i]["attention"] = float(att[i])
            emb_g = rm.torch.no_grad()(fitted["graphgps"].embed)(d).numpy()
            pred_t = tiers_from(np.column_stack([preds["graphgps"], emb_g]), seed=seed)
            true_t = tiers_from(y, seed=seed)
            tier_rows.append({"seed": seed, "system": held,
                              "ari": adjusted_rand_score(true_t, pred_t),
                              "high_tier_recall": float(np.mean(pred_t[true_t == 2] == 2))})
            for i, n in enumerate(ag.nodes):
                node_rows[-len(ag.nodes) + i]["tier_pred"] = int(pred_t[i])
                node_rows[-len(ag.nodes) + i]["tier_true"] = int(true_t[i])

            # ---- end-to-end: models on the LLM-extracted graph
            if held in EXTRACTED:
                ex = rd.load_extracted(held, "run1")
                dx = rm.to_data(ex, emb)
                lab = ag.label()
                shared = [i for i, n in enumerate(ex.nodes) if n in lab]
                yt = np.array([lab[ex.nodes[i]] for i in shared])
                exact = ex.label()
                for name in MODELS:
                    p = predict(name, dx)[shared]
                    pipe_rows.append({"seed": seed, "system": held, "method": name,
                                      "shared_nodes": len(shared), **metrics(p, yt)})
                p = np.array([exact[ex.nodes[i]] for i in shared])
                pipe_rows.append({"seed": seed, "system": held, "method": "simulation_on_extracted",
                                  "shared_nodes": len(shared), **metrics(p, yt)})
            print(f"seed {seed} held-out {held:18s} done  ({time.time() - t0:.0f}s)", flush=True)

    pd.DataFrame(rows).to_csv(OUT / "metrics_per_graph.csv", index=False)
    pd.DataFrame(node_rows).to_csv(OUT / "node_predictions.csv", index=False)
    pd.DataFrame(att_rows).to_csv(OUT / "attention.csv", index=False)
    pd.DataFrame(tier_rows).to_csv(OUT / "tiers.csv", index=False)
    pd.DataFrame(pipe_rows).to_csv(OUT / "pipeline_on_extracted.csv", index=False)
    summarize()


def mean_sd(series):
    return {"mean": round(float(np.mean(series)), 3), "sd": round(float(np.std(series, ddof=1)), 3)
            if len(series) > 1 else 0.0}


def summarize():
    m = pd.read_csv(OUT / "metrics_per_graph.csv")
    cols = ["mae", "spearman", "kendall", "top5_jaccard"]
    per_seed = m.groupby(["seed", "method"])[cols].mean().reset_index()     # avg over systems+graphs
    overall = {meth: {c: mean_sd(g[c].dropna()) if g[c].notna().any() else None for c in cols}
               for meth, g in per_seed.groupby("method")}
    per_sys_seed = m.groupby(["seed", "held_out", "method"])[cols].mean().reset_index()
    per_system = defaultdict(dict)
    for (s, meth), g in per_sys_seed.groupby(["held_out", "method"]):
        per_system[s][meth] = {c: mean_sd(g[c].dropna()) if g[c].notna().any() else None for c in cols}
    truth_only = m[m.graph == "truth"].groupby(["seed", "method"])[cols].mean().reset_index()
    truth = {meth: {c: mean_sd(g[c].dropna()) if g[c].notna().any() else None for c in cols}
             for meth, g in truth_only.groupby("method")}
    att = pd.read_csv(OUT / "attention.csv")
    tiers = pd.read_csv(OUT / "tiers.csv")
    pipe = pd.read_csv(OUT / "pipeline_on_extracted.csv")
    pipe_s = defaultdict(dict)
    for (s, meth), g in pipe.groupby(["system", "method"]):
        pipe_s[s][meth] = {c: mean_sd(g[c]) for c in cols}
    summary = {
        "n_seeds": int(m.seed.nunique()),
        "test_graphs_per_system": int(m[(m.seed == m.seed.min()) & (m.method == "gcn")]
                                      .groupby("held_out").size().iloc[0]),
        "overall_mean_over_systems": overall,
        "true_graphs_only": truth,
        "per_held_out_system": per_system,
        "attention": {s: {c: mean_sd(g[c]) for c in att.columns if c not in ("seed", "system")}
                      for s, g in att.groupby("system")},
        "tiers": {s: {c: mean_sd(g[c]) for c in ("ari", "high_tier_recall")}
                  for s, g in tiers.groupby("system")},
        "pipeline_on_extracted": pipe_s,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("\nOverall (mean over held-out systems, mean ± sd over seeds):")
    for meth, v in overall.items():
        print(f"  {meth:14s} " + "  ".join(
            f"{c} {v[c]['mean']:.3f}±{v[c]['sd']:.3f}" for c in cols if v[c]))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--variants", type=int, default=30)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--out", default="results/final")
    a = ap.parse_args()
    OUT = Path(a.out)
    run(list(range(a.seeds)), a.variants, a.quick)
