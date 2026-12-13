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


Evidence: [comparison results](results/final/midterm_comparison.json), [component-level CSV](results/final/midterm_comparison.csv).
