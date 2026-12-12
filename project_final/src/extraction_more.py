"""Score the blind extraction runs for the systems added after the midterm.

Same scoring as blind_runs.py, plus two checks that matter for the
diagram-based Social Network document:
  * direction-agnostic recall: a true edge counts as found if the LLM drew it
    in either direction (architecture diagrams often draw data flow, not calls)
  * design-only components: components the document shows that are not in the
    deployment (the design and the running system have drifted apart)

Inputs : extracted_blind/run1..3/<system>.json, data/ground_truth/<system>.json
Output : results/extraction_more.json
"""
import json
from pathlib import Path

import blind_runs as br
import evaluate_extraction as ev

SYSTEMS = ["bank_of_anthos", "social_network"]
RUNS = ["run1", "run2", "run3"]
ROOT = Path(".")


def undirected_recall(key, folder):
    ext = json.loads((ROOT / folder / f"{key}.json").read_text(encoding="utf-8"))
    gt = json.loads((ROOT / "data" / "ground_truth" / f"{key}.json").read_text(encoding="utf-8"))
    c = lambda n: ev.canonical(key, n)
    pred = {frozenset((c(d["source"]), c(d["target"]))) for d in ext["dependencies"]}
    true = [tuple(e) for e in gt["edges"]]
    found = sum(1 for e in true if frozenset(e) in pred)
    directed = {(c(d["source"]), c(d["target"])) for d in ext["dependencies"]}
    reversed_ = sorted([list(e) for e in true if e not in directed and (e[1], e[0]) in directed])
    return round(found / len(true), 3), reversed_


def main():
    out = {}
    for key in SYSTEMS:
        rows = []
        for r in RUNS:
            folder = f"extracted_blind/{r}"
            m = br.run_metrics(key, folder)
            full = ev.evaluate(key, ROOT, extracted_dir=folder)
            m["undirected_recall"], m["reversed_edges"] = undirected_recall(key, folder)
            m["design_only_components"] = full["invented_nodes"]
            m["missed_components"] = full["missed_nodes"]
            rows.append(m)
        fields = ["node_f1", "edge_precision", "edge_recall", "edge_f1", "undirected_recall",
                  "rank_spearman_vs_truth"]
        out[key] = {"runs": rows,
                    "summary": {f: br.summary(rows, f) for f in fields},
                    "consistency": br.consistency(key, [f"extracted_blind/{r}" for r in RUNS])}
        s = out[key]["summary"]
        print(f"{key}: P {s['edge_precision']['mean']} R {s['edge_recall']['mean']} "
              f"F1 {s['edge_f1']['mean']} undirected R {s['undirected_recall']['mean']} "
              f"rank rho {s['rank_spearman_vs_truth']['mean']}")
    Path("results/extraction_more.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
