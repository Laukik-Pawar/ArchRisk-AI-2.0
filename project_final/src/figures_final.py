"""Figures for the final report (read from results/, write to figures/final/)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

import build_graph as bg
import risk_data as rd

FIG = Path("figures/final")
RES = Path("results/final")
BLUE, ORANGE, GREY, INK = "#2a78d6", "#eb6834", "#898781", "#0b0b0b"
METHOD_LABEL = {"composite": "Composite formula", "in_degree": "In-degree count",
                "random_forest": "Random forest (no graph)", "gcn": "GCN",
                "gin": "GIN (GraphGPS without attention)", "graphgps": "GraphGPS"}
ORDER = ["composite", "in_degree", "random_forest", "gcn", "gin", "graphgps"]


def model_comparison(summary):
    o = summary["overall_mean_over_systems"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.4), sharey=True, layout="constrained")
    y = np.arange(len(ORDER))
    for ax, metric, title in [(axes[0], "spearman", "Rank agreement (Spearman), higher is better"),
                              (axes[1], "top5_jaccard", "Top-5 overlap, higher is better"),
                              (axes[2], "mae", "Mean absolute error, lower is better")]:
        top = max(o[m][metric]["mean"] + o[m][metric]["sd"] for m in ORDER if o[m].get(metric))
        for yi, m in zip(y, ORDER):
            v = o[m].get(metric)
            color = BLUE if m == "graphgps" else (GREY if m in ("composite", "in_degree") else "#86b6ef")
            if not v:
                ax.text(0.01 * top, yi, "n/a (not a 0-1 prediction)", va="center", fontsize=8.5,
                        color=GREY)
                continue
            ax.barh(yi, v["mean"], xerr=v["sd"], color=color, capsize=3)
            ax.text(v["mean"] + v["sd"] + 0.02 * top, yi, f"{v['mean']:.2f}", va="center", fontsize=9)
        ax.set_xlim(0, top * 1.18)
        ax.set_title(title, loc="left", fontsize=10.5)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_yticks(y, [METHOD_LABEL[m] for m in ORDER])
    axes[0].invert_yaxis()
    fig.suptitle("Held-out systems, mean over 5 systems; error bars = sd over 5 seeds "
                 "(grey = heuristics, no training)", x=0.01, ha="left", fontsize=12)
    fig.savefig(FIG / "model_comparison.png", dpi=170)
    plt.close(fig)


def per_system(summary):
    ps = summary["per_held_out_system"]
    systems = rd.SYSTEMS
    meths = ["composite", "random_forest", "gcn", "gin", "graphgps"]
    colors = [GREY, "#cde2fb", "#86b6ef", "#3987e5", "#0d366b"]
    fig, ax = plt.subplots(figsize=(12, 4.4))
    w = 0.16
    for i, (m, c) in enumerate(zip(meths, colors)):
        vals = [ps[s][m]["spearman"]["mean"] for s in systems]
        sds = [ps[s][m]["spearman"]["sd"] for s in systems]
        ax.bar(np.arange(len(systems)) + (i - 2) * w, vals, w, yerr=sds, color=c, capsize=2,
               label=METHOD_LABEL[m])
    ax.set_xticks(range(len(systems)), [rd.NAMES[s] for s in systems])
    ax.set_ylabel("Spearman vs simulated impact")
    ax.axhline(0, color=GREY, lw=0.8)
    ax.legend(frameon=False, ncol=5, fontsize=9, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "per_system_spearman.png", dpi=170)
    plt.close(fig)


def risk_network(system):
    truth = rd.load_truth(system)
    p = pd.read_csv(RES / "node_predictions.csv")
    p = p[p.system == system].groupby("component").agg(
        gps=("pred_graphgps", "mean"), tier=("tier_pred", lambda s: int(s.mode().iloc[0])))
    g = truth.g
    pos = bg.dot_layout(g)
    fig, ax = plt.subplots(figsize=(12, 7.4))
    soft = [e for e in g.edges() if e in truth.soft]
    nx.draw_networkx_edges(g, pos, ax=ax, edgelist=[e for e in g.edges() if e not in truth.soft],
                           edge_color="#b9b8b2", width=1.2, arrowsize=11, node_size=1500)
    if soft:
        nx.draw_networkx_edges(g, pos, ax=ax, edgelist=soft, edge_color="#b9b8b2", width=1.0,
                               style="dotted", arrowsize=9, node_size=1500)
    ring = {2: ORANGE, 1: "#f2c19f", 0: "#fcfcfb"}
    nx.draw_networkx_nodes(g, pos, ax=ax, node_color=[p.gps[n] for n in g], cmap=bg.SEQ,
                           vmin=0, vmax=max(0.6, p.gps.max()),
                           node_size=[600 + 2600 * p.gps[n] for n in g],
                           edgecolors=[ring[p.tier[n]] for n in g], linewidths=3)
    for n, (x, y) in pos.items():
        ax.annotate(n, (x, y), xytext=(0, -22 - 20 * p.gps[n]), textcoords="offset points",
                    ha="center", va="top", fontsize=8.5, color=INK)
    sm = plt.cm.ScalarMappable(cmap=bg.SEQ, norm=plt.Normalize(0, max(0.6, p.gps.max())))
    cb = fig.colorbar(sm, ax=ax, shrink=0.5, pad=0.01)
    cb.set_label("GraphGPS predicted failure impact (held-out, mean of 5 seeds)")
    cb.outline.set_visible(False)
    from matplotlib.lines import Line2D
    h = [Line2D([0], [0], marker="o", color="w", markeredgecolor=ORANGE, markeredgewidth=3,
                markersize=12, label="K-means tier: high"),
         Line2D([0], [0], marker="o", color="w", markeredgecolor="#f2c19f", markeredgewidth=3,
                markersize=12, label="tier: medium")]
    if soft:
        h.append(Line2D([0], [0], color="#b9b8b2", ls=":", label="soft dependency (code-verified)"))
    ax.legend(handles=h, frameon=False, loc="upper left", fontsize=9)
    ax.set_title(f"{rd.NAMES[system]}: predicted risk over the network (model never trained on "
                 f"this system)", loc="left", fontsize=12)
    ax.axis("off")
    ax.margins(0.06)
    fig.tight_layout()
    fig.savefig(FIG / f"risk_network_{system}.png", dpi=160)
    plt.close(fig)


def attention_plot(system="astronomy_shop"):
    p = pd.read_csv(RES / "node_predictions.csv")
    p = p[p.system == system]
    g = p.groupby("component").agg(att=("attention", "mean"), label=("label", "mean"))
    comp = bg.composite(rd.load_truth(system).g)
    g["composite"] = [comp[c] for c in g.index]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, col, title in [(axes[0], "label", "Simulated impact (label)"),
                           (axes[1], "composite", "Composite formula")]:
        ax.scatter(g[col], g.att, color=BLUE, s=45, edgecolors="white")
        for c, r in g.iterrows():
            if r.att >= g.att.quantile(0.75) or r[col] >= g[col].quantile(0.85):
                ax.annotate(c, (r[col], r.att), xytext=(3, 3), textcoords="offset points", fontsize=8)
        ax.set_xlabel(title)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Mean attention received (GraphGPS)")
    fig.suptitle(f"{rd.NAMES[system]}: which components GraphGPS attends to", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(FIG / f"attention_{system}.png", dpi=160)
    plt.close(fig)


def extraction_overview():
    rows = []
    br = json.loads(Path("results/blind_runs.json").read_text(encoding="utf-8"))
    em = json.loads(Path("results/extraction_more.json").read_text(encoding="utf-8"))
    for s in ("online_boutique", "astronomy_shop"):
        sm = br[s]["blind_summary"]
        rows.append((s, "Claude (3 blind runs)", sm["edge_precision"]["mean"], sm["edge_recall"]["mean"]))
    for s in ("bank_of_anthos", "social_network"):
        sm = em[s]["summary"]
        rows.append((s, "Claude (3 blind runs)", sm["edge_precision"]["mean"], sm["edge_recall"]["mean"]))
    for path in ("results/gemini_runs.json", "results/gemini_runs_more.json"):
        if Path(path).exists():
            gr = json.loads(Path(path).read_text(encoding="utf-8"))
            for s in rd.SYSTEMS:
                if s in gr and "summary" in gr[s]:
                    sm = gr[s]["summary"]
                    rows.append((s, "Gemini (3 runs)", sm["edge_precision"]["mean"],
                                 sm["edge_recall"]["mean"]))
    df = pd.DataFrame(rows, columns=["system", "model", "precision", "recall"])
    df.to_csv(RES / "extraction_overview.csv", index=False)
    systems = [s for s in rd.SYSTEMS if s in set(df.system)]
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
    for ax, col in zip(axes, ["recall", "precision"]):
        for j, (model, c) in enumerate([("Claude (3 blind runs)", BLUE), ("Gemini (3 runs)", ORANGE)]):
            d = df[df.model == model].set_index("system")
            vals = [d[col].get(s, np.nan) for s in systems]
            ax.barh(np.arange(len(systems)) + (j - 0.5) * 0.38, vals, 0.38, color=c, label=model)
        ax.set_yticks(range(len(systems)), [rd.NAMES[s] for s in systems])
        ax.set_xlim(0, 1.05)
        ax.set_title(f"Edge {col}", loc="left")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].invert_yaxis()          # shared y-axis: invert once
    axes[0].legend(frameon=False, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG / "extraction_overview.png", dpi=160)
    plt.close(fig)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    summary = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    model_comparison(summary)
    per_system(summary)
    for s in rd.SYSTEMS:
        risk_network(s)
    extraction_overview()
    print("Figures in", FIG)


if __name__ == "__main__":
    main()
