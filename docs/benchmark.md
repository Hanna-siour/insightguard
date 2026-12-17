# Protocol • daily merchandise GMV

## Fixed design

- The training prefix is January–September 2017. January to March serves as rolling warm-up. Models update daily from past observations only. Freeze each two-sided cutoff at the upper empirical 95th percentile (higher order statistic) of absolute scores in October–December 2017. This gives a common validation alert budget. No test labels enter tuning. Earlier dashboard readings use expanding historical quantiles after 21 prior scores. For custom short series without 60 validation scores the same expanding fallback applies.
- Test from January 1 to August 28, 2018 inclusive. Exclude the partial tail. MAE, RMSE, WAPE (sum absolute error divided by total observed) and empirical pointwise band coverage use unchanged history. Intervals are operational bands calibrated on validation, with no exchangeability guarantee. Report actual historical alert burden separately because historical flags lack truth labels.
- Fixed uses percentage deviation from the prior 28-day mean. Z-score studentizes the same residual using past sample SD. MAD uses the median and 1.4826 × median absolute deviation about that median. Seasonal multiplies the trailing 28-day median by the median of the last eight same-weekday ratios to their own prior 28-day medians (minimum four ratios), then scales by 1.4826 × trailing 42-day median absolute one-step error. EWMA smooths signed Z scores with α = 0.35 before taking magnitude. Its single-day forecast bands use Z-score calibration separately. High severity means over 1.5 times threshold, a triage convention. Missing days stay missing. Require 21 observations in rolling level/scale windows and floor denominators at 1e−8. Avoid using these approximations for sparse count segments. No explicit holiday controls.
- Historical stress tests use independent copies of the same denormalized orders. Ten calendar origins 22 days apart from January 8. At each origin run eleven interventions at magnitudes 20%, 50%, 80% and two durations per type, plus one seven-day unmodified control. Vary seeds across cells. Estimate response to the intervention as the actual difference from the untouched window, conditional on that seed. Unaffected history may already contain anomalies.
- The first alert on any day from onset through the final intervention day counts as one detection. Collapse repeats within that window. Ignore alerts outside. Delay in calendar days begins at zero and averages over hits only. Count intended interventions even if random thinning removes no records. Also report new detections absent from the untouched window. Percentile 95% intervals resample all scenarios at a calendar origin together 2,000 times. With only ten origins and shared rolling histories these describe sensitivity to origin mix, not population uncertainty.
- Localization is conditional on dimension and supplied window, independent of detection. Sort state or dominant category by descending loss vs. the same dates seven days earlier. Require five reference orders. A target not in the eligible set is a miss with reciprocal rank zero. Ground truth is the exact affected label. Compare estimated change with known injected GMV change in BRL. The difference includes ordinary historical drift. A paired quality check uses unique order IDs plus an independent upstream order-count manifest. Missing/duplicate/join faults should block reporting. The manifest represents an additional data contract, not information generally available to a downstream dashboard.
- Separately simulate 30 fully labeled daily paths with training-derived weekday means, independent lognormal noise (log SD 0.15, mean multiplier one) and six scheduled level changes per test path. Fit cutoffs on each path's own preceding validation period. Only here are untouched test days known negatives. Compute daily micro precision, recall, F1, false-positive fraction and 30 times this fraction. Adaptation alarms after events count against the model. Sensitivity multiplies all locked cutoffs by 0.75, 1 and 1.25. No post-test model selection.

## Reproduce and audit

After the warehouse build, run `python benchmark.py`. The [outputs](../results/benchmark/) contain only aggregates, scenario metadata and detector outcomes. Join `interventions.csv` to `detections.csv` on seed, then filter multiplier to 1 for the primary operating point. Seeds run from 1701 to 2370 and are unique to a cell. Never pool multipliers as separate trials. Timing in `forecast.csv` averages ten passes over the entire series and varies by machine.

The order stream covers merchandise GMV only. The generator never modifies the relational warehouse. Its synthetic orders reproduce value and dimensions for these stress tests only. Do not use them to infer logistics, buyer lifetimes, payments or interventions in real markets.

| Scenario | Days | Transformation on copied order rows |
|---|---:|---|
| drop / shift | 1, 5 / 7, 14 | Thin independently with probability equal to magnitude. Persistence is the only distinction. |
| gradual | 3, 7 | Ramp deletion probability linearly from magnitude divided by duration to magnitude. |
| spike | 1, 2 | Add copies with synthetic IDs. |
| region / category | 1, 5 | Thin only one label, rotating among the three largest by order count before onset. |
| multiple | 1, 5 | Thin São Paulo and Rio de Janeiro simultaneously. |
| composition | 1, 5 | Replace selected new orders by draws with replacement from returning orders in that intervention window. Total volume stays fixed. |
| missing | 1, 5 | Thin records after capturing the source count. |
| duplicates / join | 1, 5 | Append existing IDs or join to a simulated tag bridge with two matches for selected orders. |
| control | 7 | Leave the historical ledger intact. Baseline alerts are unverified. |

`expected_impact` applies the selection probabilities to eligible order values. Composition additionally credits expected replacements at the donor mean. `impact` is realized change against the original copy. For faults these values measure distortion in the ledger. No real losses are implied. Composition draws define a retrospective stress population before replay. The monitor never accesses that pool, an original counterfactual or an intervention label. Calendar gaps in arbitrary series stay missing. The Olist daily spine explicitly records zero booked value when there are no records.

The interactive lab chooses an origin from the seed and permits custom duration and segment. For windows longer than one week, localization uses a two-week lag to avoid overlap. Exact benchmark replication requires passing the recorded start to `replay` because the benchmark crosses multiple seeds at each fixed origin.

## What the numbers mean

- In 30 synthetic paths, each 240-day test has 22 affected days. Six intervention lengths are 1, 3, 7, 1, 3 and 7 days with proportional changes −20%, −50%, −80%, +80%, +50% and +20%. Starts are uniformly offset 1–14 days into successive 35-day blocks. Magnitude and duration covary, so use the historical factorial tests for magnitude comparisons. False-alert rates use 6,540 known negative days. The Seasonal method delivered 1.01 false alerts per 30 negative days versus 2.33 for Fixed. Z-score produced 0.86, with lower synthetic daily recall. Seasonal micro F1 was 0.600, while its across-seed standard deviation of per-path F1 was 0.072.
- The untouched historical series yields 21.88% Seasonal WAPE against 24.94% Fixed. Through July, excluding a possibly incomplete August, those values are 19.42% and 22.97%. The exploratory [matched ablations](../results/benchmark/ablation.csv) remove only the weekday factor or substitute trailing RMS residual scale for median absolute residual scale. Removing weekday adjustment raised WAPE to 24.72% and reduced synthetic F1 to 0.569. Substituting RMS retained the point forecast and brought empirical coverage from 99.58% to 94.17% while reducing synthetic F1 to 0.559. These auxiliary comparisons were added after the primary run and did not change its settings.
- Across 660 interventions Z-score led with 45.76% event recall versus 21.21% Seasonal. The fraction of all interventions triggering a hit with no hit in the original window was 36.36% and 16.82% respectively. For Seasonal the latter rate was zero for both targeted state and category shocks. Aggregate monitoring can conceal local damage. Supplying the window and dimension yielded top-three recovery of 90.0% for states and 76.7% for categories. These conditional numbers cannot describe end-to-end detection.
- The manifest and ID check flagged all 180 injected faults. Ignoring it would clear every one. This strong result follows directly from the simulated contract. A faulty upstream manifest could erase the signal. Counts alone cannot distinguish an incomplete extract from true order loss.

![Intervention performance](../results/benchmark/event_recall.png)

## A missed shift

Seed 2321 removed 3,068 of 3,853 orders between July 25 and August 7, 2018. The simulated ledger fell by R$438,690.33. **All five methods missed the entire interval.** Seasonal peaked at 2.963 against a cutoff of 3.813. The lower forecast bound was zero every day. The five largest Seasonal calibration scores came from November 20–26, 2017. Using that volatile quarter to calibrate both tails left little power for declines, and the rolling baseline subsequently adapted toward lower sales.

![Injected shift and normalized scores](../results/benchmark/failure_trace.png)

This example was selected retrospectively to explain failure. Next evaluate separate tail calibration and a parallel multi-day cumulative-loss rule on a fresh period. Until validated, pair statistical alerts with reconciliation checks and segment reviews. A quiet dashboard cannot certify business health.
