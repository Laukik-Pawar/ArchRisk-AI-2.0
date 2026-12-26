# ArchRisk-AI 2.0

**Which services matter most when a distributed system fails, and can we identify them from its architecture before running failure experiments?**

An engineering research project for EM 626 at Stevens Institute of Technology.

## The problem

A microservice may have few direct callers but still sit on the critical path of several user journeys. Architecture documents can also disagree with deployed dependencies. A risk ranking based on an incomplete graph can therefore look convincing while missing a consequential failure.

This project investigates whether evidence-backed dependency extraction and graph learning can help prioritize components for reliability review. It is a research prototype, not a production outage predictor.

## How the system works

```mermaid
flowchart LR
    A[Architecture documents] --> B[LLM extraction]
    B --> C[Schema-validated dependency graph]
    C --> D[Structural impact and graph models]
    D --> E[Component risk ranking]
    E --> F[Evidence-backed design advice]
    G[Deployment configs and source code] --> H[Reference dependency graph]
    H --> I[Extraction and ranking evaluation]
    C --> I
    D --> I
    J[Docker fault injection] --> K[Observed user-journey failures]
    K --> I
```

## Engineering decisions

| Challenge | Approach |
|---|---|
| LLM-generated graphs may omit or invent dependencies | Validate structured extraction and compare it with reference graphs built from deployment configs and source code. |
| Direct dependency count can miss transitive exposure | Compare simple heuristics, a random forest and graph models including GCN, GIN and GraphGPS. |
| A model evaluated on the same architecture may not generalize | Use leave-one-system-out evaluation across five benchmark architectures and five seeds. |
| Simulated structural impact is not the same as actual user impact | Compare rankings with Docker fault experiments and observed failures across 12 user journeys. |
| Generated recommendations can overstate the evidence | Use numbered evidence and deterministic citation/claim-field checks; semantic correctness is not guaranteed. |

## What the experiments established

| Result | Interpretation |
|---|---|
| 91 components and 129 reference dependencies across five architectures | Benchmark scope for structural-risk evaluation. Four systems were used for LLM extraction. |
| GraphGPS mean Spearman 0.857 | Ranked simulated structural impact well on held-out benchmark systems. |
| 21 component outages and nine feature-flag scenarios in Astronomy Shop | Bounded real fault-injection evidence covering 12 user journeys. |
| Hard-edge simulation Spearman 0.556; GraphGPS 0.435 against observed journey impact | GraphGPS did **not** outperform the simpler hard-edge method on this observed-failure target. |
| 82 tests passed; five skipped | Reported local verification, not a fresh CI run. |

**Key lesson:** Strong correlation with a simulated graph target does not establish strong correlation with real functional impact. Dependency semantics, missing edges and user journeys matter. The project preserves negative results so the distinction is visible.

See the [final empirical findings](project_final/FINAL_FINDINGS.md) for evidence and limitations.

## Project status

Research evaluation and saved fault evidence are available. The Streamlit interface is a local research demonstration; frontend runtime verification is pending. The dashboard displays saved fault experiments, rather than executing them live. Independent human SME review and arbitrary repository scanning are outside scope.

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

## Missing-node and dependency sensitivity (Astronomy Shop)

The original midterm extraction recovered 19 of 21 reference nodes (90.48% coverage) and 28 of 37 edges (precision 1.000, recall 0.757, F1 0.862). Seven of the nine omitted edges involved flagd; the other two targeted flagd-ui and image-provider. No invented edges were found under the existing canonical-name mapping.

Using the final hard-edge impact definition, we compared the complete reference, its induced subgraph after removing the two omitted nodes, and the original extraction. All shared-node comparisons use the same 19 components.

| Metric | Full reference | Reduced reference | Original extraction |
|---|---:|---:|---:|
| Shared-node Spearman vs reference | 1.000 | 1.000 | 0.979 |
| MAE vs reference | 0 | 0.01579 | 0.02047 |
| MAE with fixed denominator of 20 | 0 | 0 | 0.00526 |
| Tie-aware top-five Jaccard | 1.000 | 1.000 | 1.000 |
| Spearman vs observed failures (19 nodes) | 0.530 | 0.530 | 0.488 |

Removing the two nodes alone preserved all remaining hard-edge ancestor counts. Changing the denominator from 20 to 18 inflated nonzero scores by 11.11% relative; the fixed-denominator error was zero. The original extraction introduced additional reachability error. The 0.979 result uses the final hard-edge definition and is not an exact reproduction of the earlier midterm ranking metric.

Both omitted nodes had structural impact 0.10 and each caused one of 12 tested journeys to fail (observed impact 0.0833): flagd-ui affected flag administration and image-provider affected product image retrieval. The complete reference's correlation with observed impact across all 21 nodes was 0.556. Perfect shared-node ranking therefore does not establish complete coverage or functional validity. Observed impact measures the tested journeys, not production outage probability.


Evidence: [comparison results](project_final/results/final/midterm_comparison.json), [component-level CSV](project_final/results/final/midterm_comparison.csv).
