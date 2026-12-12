"""Why GraphGPS attention came out uniform (diagnostic, not model selection).

In the main experiment every node received exactly the same attention (1/N),
so an attention-based ranking carries no information. This script retrains
GraphGPS on one fold (Astronomy Shop held out, seed 0) twice: with the weight
decay used in the experiment (5e-4) and with none, and reports
  * the size of the query and key projection weights,
  * how far the attention is from uniform (max |w - 1/N|),
  * Spearman between attention received and the label / composite score,
  * the held-out Spearman of the predictions.
The main results are NOT changed by this script.

Writes results/final/attention_diagnostic.json
"""
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

import build_graph as bg
import risk_data as rd
import risk_models as rm


def run(weight_decay, seed=0, held="astronomy_shop"):
    truths = {s: rd.load_truth(s) for s in rd.SYSTEMS}
    graphs = {s: [truths[s]] + rd.variants(truths[s], 30, seed) for s in rd.SYSTEMS}
    tr_ags = [ag for s in rd.SYSTEMS if s != held for ag in graphs[s]]
    emb = rd.TextEmbedder(seed=seed).fit([rd.node_text(a, n) for a in tr_ags for n in a.nodes])
    train = [rm.to_data(a, emb) for a in tr_ags]
    m = rm.train_gnn("graphgps", train, seed, weight_decay=weight_decay)
    d = rm.to_data(truths[held], emb)
    att = m.attention_received(d)
    y = d.y.numpy()
    comp = np.array([bg.composite(truths[held].g)[n] for n in truths[held].nodes])
    n = len(y)
    qk = []
    for conv in m.layers:
        w = conv.attn.in_proj_weight.detach()
        h = w.shape[0] // 3
        qk.append({"query_norm": round(float(w[:h].norm()), 4),
                   "key_norm": round(float(w[h:2 * h].norm()), 4),
                   "max_dev_from_uniform": float(np.abs(conv.attn.last[0].numpy() - 1 / n).max())})
    sp = lambda a, b: round(float(spearmanr(a, b).statistic), 3) if np.ptp(a) > 1e-9 else None
    return {"weight_decay": weight_decay, "layers": qk,
            "attention_vs_label": sp(att, y), "attention_vs_composite": sp(att, comp),
            "prediction_spearman": round(float(spearmanr(rm.predict_gnn(m, d), y).statistic), 3)}


if __name__ == "__main__":
    out = [run(5e-4), run(0.0)]
    Path("results/final/attention_diagnostic.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
