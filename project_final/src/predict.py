"""Use the pipeline on a design document: from text to a risk report.

This is the "inference" path of the final system. The evaluation in
src/experiment.py measures how good the models are; this script applies them.

  1. extraction : either read an existing extraction JSON (--extraction), or
                  send a design document to the LLM (--doc; needs LLM_PROVIDER,
                  LLM_MODEL and a key in .env, see src/extractor.py)
  2. graph      : directed dependency graph from the extraction
  3. model      : GraphGPS trained on the true graphs and variants of the five
                  systems, leaving out --exclude (the system being analysed,
                  if it is one of the five) so it never sees the answer
  4. outputs    : results/predictions/<name>.csv  per component: predicted
                  impact, rank, risk tier, the exact simulation on the
                  extracted graph, type
                  figures/predictions/<name>.png  risk over the network

Examples:
  python src/predict.py --extraction extracted_blind/run1/astronomy_shop.json --exclude astronomy_shop
  python src/predict.py --doc my_design.md --name my_system
"""
import argparse
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

import build_graph as bg
import risk_data as rd
import risk_models as rm
from components import TYPES, comp_type
from experiment import tiers_from

TIER = {2: "high", 1: "medium", 0: "low"}


def graph_from_extraction(ext, name):
    """ArchGraph from an extraction JSON of any system (names used as given)."""
    norm = lambda s: re.sub(r"\s+", "-", s.strip().lower())
    g, attrs = nx.DiGraph(), {}
    for c in ext["components"]:
        n = norm(c["id"])
        t = c.get("type") if c.get("type") in TYPES else comp_type(n)
        attrs[n] = {"type": t, "stateful": bool(c.get("stateful")),
                    "interfaces": int(c.get("interfaces", 1) or 1),
                    "description": c.get("description", "")}
        g.add_node(n)
    for d in ext["dependencies"]:
        u, v = norm(d["source"]), norm(d["target"])
        if u == v:
            continue
        for x in (u, v):
            if x not in attrs:
                attrs[x] = {"type": comp_type(x), "stateful": False, "interfaces": 1,
                            "description": ""}
        g.add_edge(u, v)
    return rd.ArchGraph(name, "extracted", g, set(), attrs)


def train_model(exclude, seed=0, n_var=30, epochs=300):
    train_ags = []
    for s in rd.SYSTEMS:
        if s == exclude:
            continue
        t = rd.load_truth(s)
        train_ags += [t] + rd.variants(t, n_var, seed)
    emb = rd.TextEmbedder(seed=seed).fit([rd.node_text(a, n) for a in train_ags for n in a.nodes])
    model = rm.train_gnn("graphgps", [rm.to_data(a, emb) for a in train_ags], seed, epochs=epochs)
    return model, emb


def predict(ag, model, emb, seed=0):
    d = rm.to_data(ag, emb)
    pred = rm.predict_gnn(model, d)
    emb_g = rm.torch.no_grad()(model.embed)(d).numpy()
    tiers = tiers_from(np.column_stack([pred, emb_g]), seed=seed) if len(pred) >= 3 \
        else np.zeros(len(pred), int)
    sim = ag.label()
    df = pd.DataFrame({"component": ag.nodes, "type": [ag.attrs[n]["type"] for n in ag.nodes],
                       "predicted_impact": np.round(pred, 3),
                       "risk_tier": [TIER[int(t)] for t in tiers],
                       "simulated_impact_on_extracted_graph": [round(sim[n], 3) for n in ag.nodes]})
    df = df.sort_values("predicted_impact", ascending=False).reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))
    return df


def draw(ag, df, title, path):
    pred = dict(zip(df.component, df.predicted_impact))
    tier = dict(zip(df.component, df.risk_tier))
    pos = bg.dot_layout(ag.g)
    fig, ax = plt.subplots(figsize=(12, 7.2))
    nx.draw_networkx_edges(ag.g, pos, ax=ax, edge_color="#b9b8b2", width=1.2, arrowsize=11,
                           node_size=1500)
    ring = {"high": "#eb6834", "medium": "#f2c19f", "low": "#fcfcfb"}
    nx.draw_networkx_nodes(ag.g, pos, ax=ax, node_color=[pred[n] for n in ag.g], cmap=bg.SEQ,
                           vmin=0, vmax=max(0.6, max(pred.values())),
                           node_size=[600 + 2600 * pred[n] for n in ag.g],
                           edgecolors=[ring[tier[n]] for n in ag.g], linewidths=3)
    for n, (x, y) in pos.items():
        ax.annotate(n, (x, y), xytext=(0, -22 - 20 * pred[n]), textcoords="offset points",
                    ha="center", va="top", fontsize=8.5)
    ax.set_title(title, loc="left", fontsize=12)
    ax.axis("off")
    ax.margins(0.06)
    fig.tight_layout()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--extraction", help="existing extraction JSON")
    src.add_argument("--doc", help="design document to send to the LLM")
    ap.add_argument("--name", help="name for the outputs (default: file name)")
    ap.add_argument("--exclude", choices=rd.SYSTEMS, help="system to leave out of training")
    ap.add_argument("--quick", action="store_true", help="tiny training run (smoke test)")
    a = ap.parse_args()
    name = a.name or Path(a.extraction or a.doc).stem
    if a.doc:
        import extractor as ex
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        out_dir = Path("extracted_new")
        ex.extract(name, a.doc, out_dir)
        ext_path = out_dir / f"{name}.json"
    else:
        ext_path = Path(a.extraction)
    ext = json.loads(ext_path.read_text(encoding="utf-8"))
    ag = graph_from_extraction(ext, name)
    print(f"{name}: {ag.g.number_of_nodes()} components, {ag.g.number_of_edges()} dependencies "
          f"(from {ext_path})")
    model, emb = train_model(a.exclude, n_var=2 if a.quick else 30, epochs=5 if a.quick else 300)
    df = predict(ag, model, emb)
    out = Path("results/predictions") / f"{name}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    draw(ag, df, f"{name}: predicted failure impact (GraphGPS)",
         Path("figures/predictions") / f"{name}.png")
    print(df.head(8).to_string(index=False))
    print(f"\nSaved {out} and figures/predictions/{name}.png")


if __name__ == "__main__":
    main()
