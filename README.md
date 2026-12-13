# ArchRisk-AI 2.0

LLM-assisted architecture extraction, knowledge graphs and graph learning for system integration risk assessment. EM 626 research project.

## Interactive dashboard

Explore five benchmark architectures, inspect component risk rankings and network visualizations, analyze new designs, compare models and review real fault-injection evidence.

### Quick start

Clone the repository and run these commands from its root:

```powershell
cd project_final
python -m pip install -r requirements.txt
python -m pip install streamlit
python -m streamlit run app.py
```

Open http://localhost:8501. Graphviz is required for graph rendering; see the [setup guide](project_final/README.md).

Saved results and saved-extraction analysis work without an API key. To analyze a new text or Markdown design document, copy `project_final/.env.example` to `project_final/.env` and configure the provider, available model and API key locally. Never commit the key.

## Research highlights

- Five benchmark architectures: 91 components and 129 reference dependencies.
- GraphGPS achieved mean Spearman 0.857 against simulated structural impact.
- Real Astronomy Shop experiments: 21 component outages and nine feature-flag scenarios.
- Hard-edge simulation achieved Spearman 0.556 against observed journey failures.
- 82 tests passed and five skipped in the reported local verification.

Structural impact is not a production outage probability. The dashboard displays saved fault experiments and advice, rather than running them live. Frontend runtime verification is pending.

## Reproduce the research

From `project_final/`:

```powershell
python run_final.py --quick
# Full evaluation:
python run_final.py
```

Quick mode uses reduced training and saved evidence; it does not repeat fresh LLM calls or Docker experiments.

## Documentation

- [Detailed setup, methodology and frontend guide](project_final/README.md)
- [Final empirical findings](project_final/FINAL_FINDINGS.md)
- [Original fault-injection evidence](project_final/results/fault_injection.json)
- [Empirical analysis](project_final/results/final/fault_analysis.json)

Repository scanning and independent human SME review are outside the final submission scope.

## Completed Gemini extraction comparison

Gemini `gemini-3.8-flash` completed three validated runs each on Bank of Anthos and Social Network, using the original extraction prompt. Bank of Anthos edge F1 was 1.000 in every run; Social Network edge F1 was 0.024, 0.025 and 0.453 (mean 0.167, sample SD 0.247). Social Network mean precision was 0.149 and recall 0.192; pairwise edge Jaccard was 0.155. Claude mean edge F1 on these systems was 1.00 and approximately 0.42, respectively. Naming mismatches (e.g. `compose_post` versus `compose-post-service`) contribute to the strict matching errors alongside diagram/deployment discrepancies. These are conditional results for validated extractions; API and schema failures required retries and were not counted as scored runs. No alias-aware re-scoring has been performed. See `project_final/results/gemini_runs_more.json` from the repository root.
