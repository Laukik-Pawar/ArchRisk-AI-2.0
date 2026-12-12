"""Agreement with non-blind AI ratings, not independent expert validation."""
import argparse
import csv
import json
from pathlib import Path
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, confusion_matrix

ROOT = Path(__file__).resolve().parents[1]
TIERS = ["low", "medium", "high"]

def evaluate(rows, column):
    a = [r["ai_tier"] for r in rows]
    b = [r[column] for r in rows]
    k = float(cohen_kappa_score(a, b, labels=TIERS))
    return dict(n=len(rows), exact_agreement=float(accuracy_score(a,b)),
                cohen_kappa=k if k == k else None,
                macro_f1=float(f1_score(a,b,labels=TIERS,average="macro",zero_division=0)),
                confusion_matrix=confusion_matrix(a,b,labels=TIERS).tolist(),
                disagreements=[dict(system=r["system"],component=r["component"],ai_tier=r["ai_tier"],comparison_tier=r[column],ai_reason=r["ai_reason"]) for r in rows if r["ai_tier"] != r[column]])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=ROOT/"results/final/ai_review.csv")
    p.add_argument("--output", type=Path, default=ROOT/"results/final/ai_review_analysis.json")
    args = p.parse_args()
    with args.input.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("Empty review")
    seen = set()
    for r in rows:
        key = (r["system"],r["component"])
        if key in seen or not r["ai_reason"].strip():
            raise ValueError(f"Duplicate component or missing reason: {key}")
        seen.add(key)
        for c in ("ai_tier","model_tier","label_tier"):
            r[c] = r[c].strip().lower()
            if r[c] not in TIERS:
                raise ValueError(f"Invalid tier: {key}, {c}")
    def compare(rs):
        return {n:evaluate(rs,c) for n,c in [("graphgps","model_tier"),("structural_simulation","label_tier")]}
    result = dict(review_method="AI-assisted non-blind functional criticality assessment",
                  limitation="Agreement only; not independent expert validation or predictive accuracy.",
                  matrix_labels=TIERS, matrix_orientation="rows=AI ratings; columns=comparison ratings",
                  overall=compare(rows), per_system={s:compare([r for r in rows if r["system"]==s]) for s in sorted({r["system"] for r in rows})})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({n:{k:v for k,v in m.items() if k!="disagreements"} for n,m in result["overall"].items()},indent=2))

if __name__ == "__main__":
    main()
