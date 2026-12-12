# Final empirical findings

The supplied Astronomy Shop experiment reported 21 component outages and nine feature-flag scenarios, with all 12 baseline journeys passing. Observed impact is the fraction of tested journeys failing, not production outage probability.

Reported Spearman correlations with observed impact: hard-edge simulation 0.556, GIN 0.449, GraphGPS 0.435, composite 0.414, in-degree 0.385, all-edge simulation 0.341, GCN 0.224, Random Forest -0.064. The original raw evidence is committed and the analysis was reproduced locally on the final-validation branch.

The supplemental AI review is non-blind and subjective. It is not an independent human SME assessment. Run python src/ai_review.py from project_final to compute agreement with the saved comparison tiers. Verify the snapshot tiers against current model outputs before interpreting results. Keep sme_review.csv separate.

Structural reachability and functional impact are distinct targets. The reported experiment motivates journey-aware labels, explicit dependency semantics and gateway roles. Do not claim GraphGPS outperformed hard-edge simulation on real outages.

## Verification and limitations

The user reproduced both evaluation scripts locally and reported 82 tests passed, 5 skipped, no failures. Full end-to-end smoke testing after final documentation and runner changes remains pending.

Human SME review and arbitrary repository scanning are outside submission scope. The AI comparison is supplementary, non-blind and not independent validation. Synthetic variants are not independent real systems. Real outage evidence covers one demo architecture and a bounded set of journeys.
