"""Compare original midterm extraction with controlled node removal."""
import json
from pathlib import Path
import networkx as nx
import pandas as pd
from scipy.stats import spearmanr
import risk_data as rd
from evaluate_extraction import canonical, prf

key = "astronomy_shop"
truth = rd.load_truth(key)
source = Path("../midterm_research/extracted/astronomy_shop.json")
ext = json.loads(source.read_text(encoding="utf-8"))
canon = lambda n: canonical(key, n)
g = nx.DiGraph()
g.add_nodes_from(canon(c["id"]) for c in ext["components"])
g.add_edges_from((canon(d["source"]), canon(d["target"])) for d in ext["dependencies"])
assert len(g) == 19 and g.number_of_edges() == 28
shared = sorted(set(g) & set(truth.g))
missing = sorted(set(truth.g) - set(g))
assert missing == ["flagd-ui", "image-provider"]
full = truth.g.copy()
full.remove_edges_from(truth.soft)
reduced = full.subgraph(shared).copy()
extracted = g.copy()
extracted.remove_edges_from(truth.soft)
faults = json.loads(Path("results/fault_injection.json").read_text(encoding="utf-8"))
observed = {n: len(faults["outage"][n]["failed"]) / len(faults["baseline"]) for n in full}
def scores(graph, denominator):
    return {n: len(nx.ancestors(graph, n)) / denominator for n in graph}
baseline = scores(full, len(full)-1)
df = pd.DataFrame({"component": shared})
df["observed"] = df.component.map(observed)
df["full"] = df.component.map(baseline)
for name, graph in [("reduced", reduced), ("extracted", extracted)]:
    df[name] = df.component.map(scores(graph, len(graph)-1))
    df[name+"_fixed"] = df.component.map(scores(graph, len(full)-1))
def top5(s):
    threshold = sorted(s.values(), reverse=True)[4]
    return {n for n,v in s.items() if v >= threshold}
def rho(a,b):
    v = float(spearmanr(a,b).statistic)
    return v if pd.notna(v) else None
summary = {"source": str(source), "node_coverage": len(shared)/len(full),
           "missing_nodes": missing, "edge_metrics": prf(set(g.edges),set(truth.g.edges)),
           "missing_edges": sorted(set(truth.g.edges)-set(g.edges)),
           "invented_edges": sorted(set(g.edges)-set(truth.g.edges)),
           "full_observed_spearman_21": rho([baseline[n] for n in full],[observed[n] for n in full]),
           "comparisons": {}}
for name in ["full","reduced","extracted"]:
    a = top5(baseline)
    b = top5(dict(zip(shared,df[name])))
    summary["comparisons"][name] = {
        "shared_spearman": rho(df.full,df[name]),
        "shared_observed_spearman": rho(df.observed,df[name]),
        "shared_mae": float((df.full-df[name]).abs().mean()),
        "top5_jaccard_vs_full": len(a&b)/len(a|b)}
    if name != "full":
        summary["comparisons"][name]["fixed_denominator_mae"] = float((df.full-df[name+"_fixed"]).abs().mean())
out = Path("results/final")
out.mkdir(parents=True,exist_ok=True)
df.to_csv(out/"midterm_comparison.csv",index=False)
(out/"midterm_comparison.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")
print(json.dumps(summary,indent=2))
