"""Subject-matter-expert (SME) review of the model's risk tiers.

The assignment asks the student to act as SME and compare the model's
high-risk components with an expert view. This script only prepares the sheet
and scores it; the SME column must be filled in by a person.

  python src/sme_review.py make    -> results/final/sme_review.csv
      one row per component of Online Boutique and the Astronomy Shop, with the
      model's tier and predicted impact. The columns sme_tier (high / medium /
      low) and sme_reason are left empty for the SME.
      Fill sme_tier WITHOUT looking at the model columns first if you can
      (cover them, or sort the sheet by component name).
  python src/sme_review.py score   -> results/final/sme_review_score.json
      agreement between the SME tiers and (a) the model tiers, (b) the
      simulation-label tiers: share of matching rows, Cohen's kappa, and how
      many SME "high" components the model also puts in "high".
"""
import json
import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import cohen_kappa_score

SHEET = Path("results/final/sme_review.csv")
SYSTEMS = ["online_boutique", "astronomy_shop"]
TIER = {2: "high", 1: "medium", 0: "low"}


def make():
    p = pd.read_csv("results/final/node_predictions.csv")
    p = p[p.system.isin(SYSTEMS)]
    g = p.groupby(["system", "component", "type"]).agg(
        predicted_impact=("pred_graphgps", "mean"), simulation_label=("label", "mean"),
        model_tier=("tier_pred", lambda s: TIER[int(s.mode().iloc[0])]),
        label_tier=("tier_true", lambda s: TIER[int(s.mode().iloc[0])])).reset_index()
    g["predicted_impact"] = g.predicted_impact.round(2)
    g["simulation_label"] = g.simulation_label.round(2)
    g["sme_tier"], g["sme_reason"] = "", ""
    cols = ["system", "component", "type", "sme_tier", "sme_reason", "model_tier",
            "predicted_impact", "label_tier", "simulation_label"]
    g.sort_values(["system", "component"])[cols].to_csv(SHEET, index=False)
    print(f"Wrote {SHEET} ({len(g)} rows). Fill sme_tier with high, medium or low.")


def score():
    s = pd.read_csv(SHEET).fillna("")
    s = s[s.sme_tier.str.strip() != ""]
    if s.empty:
        raise SystemExit("No sme_tier values filled in yet.")
    s["sme_tier"] = s.sme_tier.str.strip().str.lower()
    out = {"rows_scored": len(s)}
    for col in ("model_tier", "label_tier"):
        out[f"sme_vs_{col}"] = {
            "agreement": round(float((s.sme_tier == s[col]).mean()), 3),
            "cohen_kappa": round(float(cohen_kappa_score(s.sme_tier, s[col])), 3),
            "sme_high_also_high": f"{int(((s.sme_tier == 'high') & (s[col] == 'high')).sum())}"
                                  f"/{int((s.sme_tier == 'high').sum())}",
        }
    out["disagreements"] = s[s.sme_tier != s.model_tier][
        ["system", "component", "sme_tier", "model_tier", "sme_reason"]].to_dict("records")
    Path("results/final/sme_review_score.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "disagreements"}, indent=2))


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "make"]()
