"""Stage 6: plain-English design advice, drafted by an LLM and checked
against the model results.

Three steps:
  evidence : turn the results into a numbered fact list per system
             (results/final/evidence_<system>.json)
  draft    : send prompts/advice_prompt.md + the evidence to an LLM API
             (LLM_PROVIDER / LLM_MODEL / key in .env, as in extractor.py), or
             --draft-file to check a draft made elsewhere
  check    : deterministic grounding check of every recommendation:
               - the component exists in the evidence
               - the action is one of the allowed actions
               - every cited key exists, and at least one is cited
               - every cited fact mentions the component
               - every number in the text appears in a cited fact
             writes results/final/advice_<system>.md with a pass/fail table

Usage:
  python src/advice.py evidence
  python src/advice.py draft --system astronomy_shop
  python src/advice.py check --system astronomy_shop --draft-file results/final/advice_draft_astronomy_shop.json
"""
import argparse
import json
import re
from pathlib import Path

import networkx as nx
import pandas as pd

import risk_data as rd

OUT = Path("results/final")
ACTIONS = {"add_redundancy", "add_fallback_or_timeout", "make_dependency_optional",
           "reduce_fan_out", "document_dependency", "monitor_closely"}
TIER = {2: "high", 1: "medium", 0: "low"}


def pct(x):
    return f"{round(100 * x)}%"


def build_evidence(system, preds_path=OUT / "node_predictions.csv",
                   extraction_paths=("results/blind_runs.json", "results/extraction_more.json")):
    truth = rd.load_truth(system)
    p = pd.read_csv(preds_path)
    p = p[p.system == system]
    g = p.groupby("component").agg(label=("label", "mean"), gps=("pred_graphgps", "mean"),
                                   tier=("tier_pred", lambda s: int(s.mode().iloc[0])))
    g = g.sort_values("gps", ascending=False)
    hard = truth.g.copy()
    hard.remove_edges_from([e for e in truth.soft if hard.has_edge(*e)])
    facts, k = [], 1

    def add(text, comps):
        nonlocal k
        facts.append({"key": f"E{k}", "text": text, "components": sorted(set(comps))})
        k += 1

    n = len(truth.nodes)
    add(f"The system has {n} components and {truth.g.number_of_edges()} dependencies "
        f"(edges point from the consumer to the provider).", [])
    for comp, r in g.head(6).iterrows():
        deps = sorted(nx.ancestors(hard, comp))
        add(f"{comp} ({truth.attrs[comp]['type']}): the GraphGPS model predicts that a failure "
            f"takes down {pct(r.gps)} of the other components; the simulation label is "
            f"{pct(r.label)}; risk tier {TIER[r.tier]}.", [comp])
        if deps:
            add(f"If {comp} fails, these {len(deps)} components fail with it: "
                f"{', '.join(deps)}.", [comp] + deps)
    for comp in truth.nodes:
        users = sorted(truth.g.predecessors(comp))
        if len(users) >= 3:
            add(f"{comp} is called directly by {len(users)} components: {', '.join(users)}.",
                [comp] + users)
        fan = sorted(truth.g.successors(comp))
        if len(fan) >= 5:
            add(f"{comp} calls {len(fan)} other components directly: {', '.join(fan)}.",
                [comp] + fan)
    soft = sorted(truth.soft)
    if soft:
        by_target = {}
        for u, v in soft:
            by_target.setdefault(v, []).append(u)
        for v, us in sorted(by_target.items()):
            add(f"Source code shows that {len(us)} dependencies on {v} are soft: the callers "
                f"keep working if {v} fails ({', '.join(sorted(us))}).", [v] + us)
    for path in extraction_paths:
        if not Path(path).exists():
            continue
        d = json.loads(Path(path).read_text(encoding="utf-8")).get(system)
        if not d:
            continue
        run = (d.get("blind_runs") or d.get("runs"))[0]
        missed = run.get("missed_edges", [])
        if missed:
            targets = {}
            for u, v in missed:
                targets.setdefault(v, []).append(u)
            for v, us in sorted(targets.items(), key=lambda kv: -len(kv[1]))[:3]:
                add(f"The design document does not mention that {len(us)} components depend on "
                    f"{v} ({', '.join(sorted(us))}); the LLM extraction missed these links.",
                    [v] + us)
    ev = {"system": rd.NAMES[system], "facts": facts}
    (OUT / f"evidence_{system}.json").write_text(json.dumps(ev, indent=2) + "\n", encoding="utf-8")
    return ev


def has_number(num, text):
    """True if num (e.g. '60%' or '12') appears in text as a whole number."""
    return re.search(rf"(?<![\d.]){re.escape(num)}(?![\d])", text) is not None


def check(draft, evidence):
    facts = {f["key"]: f for f in evidence["facts"]}
    known = {c for f in evidence["facts"] for c in f["components"]}
    rows = []
    for i, r in enumerate(draft.get("recommendations", []), 1):
        comp, act, why = r.get("component", ""), r.get("action", ""), r.get("why", "")
        cited = [k for k in r.get("evidence", [])]
        problems = []
        if comp not in known:
            problems.append(f"component {comp!r} not in the evidence")
        if act not in ACTIONS:
            problems.append(f"action {act!r} not allowed")
        if not cited:
            problems.append("no evidence cited")
        bad = [k for k in cited if k not in facts]
        if bad:
            problems.append(f"unknown keys {bad}")
        good = [facts[k] for k in cited if k in facts]
        if good and not any(comp in f["components"] for f in good):
            problems.append("no cited fact mentions this component")
        cited_text = " ".join(f["text"] for f in good)
        for num in re.findall(r"\d+(?:\.\d+)?%?", why):
            if not has_number(num, cited_text):
                problems.append(f"number {num} not in the cited facts")
        if len(why.split()) > 60:
            problems.append("explanation longer than 60 words")
        rows.append({"n": i, "component": comp, "action": act, "evidence": cited,
                     "grounded": not problems, "problems": problems, "why": why})
    for num in re.findall(r"\d+(?:\.\d+)?%?", draft.get("summary", "")):
        if not any(has_number(num, f["text"]) for f in evidence["facts"]):
            rows.append({"n": "summary", "component": "", "action": "", "evidence": [],
                         "grounded": False, "problems": [f"number {num} not in the evidence"],
                         "why": draft["summary"]})
    return rows


def render(system, draft, rows, source):
    ok = sum(r["grounded"] for r in rows)
    lines = [f"# Design advice: {rd.NAMES[system]}", "",
             f"Drafted by: {source}. Checked by `src/advice.py check` against "
             f"`results/final/evidence_{system}.json`: {ok} of {len(rows)} items grounded.", ""]
    for r in draft["recommendations"]:
        row = next(x for x in rows if x["component"] == r["component"] and x["why"] == r["why"])
        mark = "grounded" if row["grounded"] else "NOT grounded: " + "; ".join(row["problems"])
        lines += [f"**{r['component']}** ({r['action'].replace('_', ' ')}): {r['why']}",
                  f"Evidence {', '.join(r['evidence'])} ({mark})", ""]
    lines += ["**Summary.** " + draft.get("summary", ""), ""]
    (OUT / f"advice_{system}.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / f"advice_check_{system}.json").write_text(json.dumps(
        {"source": source, "grounded": ok, "items": len(rows), "rows": rows}, indent=2) + "\n", encoding="utf-8")
    return ok, len(rows)


def draft_with_api(system):
    import extractor as ex
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    ev = json.loads((OUT / f"evidence_{system}.json").read_text(encoding="utf-8"))
    template = Path("prompts/advice_prompt.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
    text, model = ex.call_llm(template.replace("{EVIDENCE}", json.dumps(ev, indent=2)))
    d = ex.parse_json(text)
    path = OUT / f"advice_draft_{system}.json"
    path.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
    return d, f"{model} through the API"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["evidence", "draft", "check"])
    ap.add_argument("--system", default="astronomy_shop")
    ap.add_argument("--draft-file")
    ap.add_argument("--source", default="saved draft")
    a = ap.parse_args()
    if a.step == "evidence":
        for s in rd.SYSTEMS:
            ev = build_evidence(s)
            print(f"{s}: {len(ev['facts'])} facts")
        return
    ev = json.loads((OUT / f"evidence_{a.system}.json").read_text(encoding="utf-8"))
    if a.step == "draft":
        d, source = draft_with_api(a.system)
    else:
        d, source = json.loads(Path(a.draft_file).read_text(encoding="utf-8")), a.source
    ok, n = render(a.system, d, check(d, ev), source)
    print(f"{a.system}: {ok}/{n} items grounded -> results/final/advice_{a.system}.md")


if __name__ == "__main__":
    main()
