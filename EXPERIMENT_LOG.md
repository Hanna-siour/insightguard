# Protocol
Before scoring, split by purchase date at October 2017 and January 2018. Exclude the last three August days from held-out metrics. Match once inside the injected interval. Rank eligible segments by signed loss, requiring five prior orders. Keep synthetic precision separate from historical alert frequency. Treat post-selected historical examples as descriptive. No LLM inference.

## Executed snapshot
- Primary comparison in results/benchmark/summary.csv. Thirty synthetic paths give Seasonal F1 0.6005. On unchanged history WAPE 21.88%. Z-score leads replay hits at 45.76% versus Seasonal 21.21%. Matched weekday and RMS substitutions are in ablation.csv. Timings vary. A second benchmark run reproduced primary scores.
- Post hoc failure review of seed 2321 in failure_trace.csv. Seasonal lower band reached zero each intervention day. Keep frozen thresholds.
- Exploratory scan of 589 daily endpoints comparing adjacent seven-day windows through Aug 26. One strict reversal in 570 supported comparisons. 84 Sunday reports evaluated with five mutations each. Rejecting invalid reports reduced released report errors from 420/504 to 0/84 at 16.7% coverage. Detection precision and recall for these planted errors both 1.0, false rejection 0/84. No neural model was tested.
