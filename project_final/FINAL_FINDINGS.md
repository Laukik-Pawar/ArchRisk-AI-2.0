# Final empirical findings

The supplied Astronomy Shop experiment reported 21 component outages and nine feature-flag scenarios, with all 12 baseline journeys passing. Observed impact is the fraction of tested journeys failing, not production outage probability.

Reported Spearman correlations with observed impact: hard-edge simulation 0.556, GIN 0.449, GraphGPS 0.435, composite 0.414, in-degree 0.385, all-edge simulation 0.341, GCN 0.224, Random Forest -0.064. The original raw evidence is committed and the analysis was reproduced locally on the final-validation branch.

The supplemental AI review is non-blind and subjective. It is not an independent human SME assessment. Run python src/ai_review.py from project_final to compute agreement with the saved comparison tiers. Verify the snapshot tiers against current model outputs before interpreting results. Keep sme_review.csv separate.

Structural reachability and functional impact are distinct targets. The reported experiment motivates journey-aware labels, explicit dependency semantics and gateway roles. Do not claim GraphGPS outperformed hard-edge simulation on real outages.

## Verification and limitations

The user reproduced both evaluation scripts locally and reported 82 tests passed, 5 skipped, no failures. A subsequent local quick end-to-end smoke run was reported successful; a fresh full run after the latest changes has not been verified.

Human SME review and arbitrary repository scanning are outside submission scope. The AI comparison is supplementary, non-blind and not independent validation. Synthetic variants are not independent real systems. Real outage evidence covers one demo architecture and a bounded set of journeys.

## Completed Gemini extraction comparison

Gemini `gemini-3.8-flash` completed three validated runs each on Bank of Anthos and Social Network, using the original extraction prompt. Bank of Anthos edge F1 was 1.000 in every run; Social Network edge F1 was 0.024, 0.025 and 0.453 (mean 0.167, sample SD 0.247). Social Network mean precision was 0.149 and recall 0.192; pairwise edge Jaccard was 0.155. Claude mean edge F1 on these systems was 1.00 and approximately 0.42, respectively. Naming mismatches (e.g. `compose_post` versus `compose-post-service`) contribute to the strict matching errors alongside diagram/deployment discrepancies. These are conditional results for validated extractions; API and schema failures required retries and were not counted as scored runs. No alias-aware re-scoring has been performed. See `project_final/results/gemini_runs_more.json` from the repository root.
