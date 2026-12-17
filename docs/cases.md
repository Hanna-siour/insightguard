# Three investigation memos

All monetary figures are BRL. Comparisons use historical orders. The experiments below are proposals with hypothetical planning assumptions. Olist lacks the visitor denominators and randomization logs to run them.

## 1. November 24, 2017 • Verify a surge before adding capacity

**Decision for operations.** Hold irreversible inventory commitments until source records and campaign calendars reconcile. GMV reached 152,653.74 versus a seasonal center of 24,385.63 and upper band of 36,946.92. The volume warning is plausible under both a real surge and a duplicate feed. Validate unique IDs against independent checkout counts by hour. Inspect retry IDs and split-tender counts. Require support from acquisition or promotion records before crediting marketing.

**Comparison against November 17.** Orders rose from 189 to 1,166. Buyers increased from 187 to 1,151 and AOV fell from 154.55 to 130.92. The Shapley bridge assigns +139,222.66 to buyers, +218.72 to frequency and −15,996.71 to basket size. The net increase is 123,444.67. SP contributes +36,977.40 while its order share falls from 44.44% to 38.77% (BH q = 1). A large absolute contributor need not show unusual share growth. The date lies in the calibration quarter. Its online alert used earlier observations only.

**Proposed test.** If a promotion is verified, randomize eligible accounts to early access or standard access. Hypothesis: early access increases seven-day purchase probability. Monitor contribution margin after discounts, fulfillment delay and cancellation. Shared inventory can induce spillovers. Reserve comparable stock by arm or use market clusters and recompute power. Under independent accounts, a 10% baseline and 1 percentage point minimum detectable effect require about 14,112 accounts per arm.

## 2. May 23, 2018 • Separate a platform decline from regional share

**Decision for growth.** Check acquisition volume, stock and checkout errors across regions before reducing spend in SP. The seasonal band starts at 18,074.07. Observed GMV of 17,501.05 sits just below it. Relative to the seasonal center of 43,211.61 the shortfall is 25,710.56. Available quality checks passed. Missing traffic logs prevent separating weaker acquisition from weaker checkout completion.

**Comparison against May 16.** GMV fell by 38,782.68. A decline from 356 to 132 buyers accounts for −32,553.99. Frequency and AOV contribute −100.78 and −6,127.91. SP lost 13,757.89 but gained order share, from 49.02% to 59.85% (BH q = 0.907). RJ lost 5,972.35. Raw losses prioritize record checks. Neither comparison demonstrates a region-specific intervention effect.

**Proposed test.** If independent traces show failed checkout requests, test an idempotent retry path against the current path. Randomize signed-in buyers persistently before checkout. Primary outcome is any successful order within 24 hours. Guardrails cover duplicate charges, latency and cancellations. At a 20% baseline and 1 point effect, plan for 25,088 per arm. Suspend immediately for confirmed duplicate charges.

## 3. July 13–19, 2018 • Do smaller baskets signal a worse experience?

**Decision for merchandising.** Withhold a sitewide basket incentive. Relative to July 6–12, AOV goes from 148.717 to 148.604. Both first-order AOV (149.739 to 149.939) and repeat-order AOV (118.276 to 119.777) rise. Repeat orders grow from 28 of 862 to 66 of 1,491. Their lower mean pulls down the combined result. Share q is 0.190. Verify account-linking consistency, refresh on later weeks and request order-level discounts and margins.

**Magnitude and selection.** The symmetric within-group gain is 0.250 and mix effect is −0.363. The strict reversal is mathematically exact but commercially tiny. Of 589 rolling comparisons, 570 passed support and completeness checks. This was the only qualifying reversal. Repeated windows invalidate a naive binomial prevalence interval.

**Proposed test.** Only if future evidence indicates a meaningful margin opportunity, randomize returning accounts at session entry to a relevant bundle suggestion or the standard catalog. Test a seven-day purchase rate increase from 15% with a 1.5 point minimum effect, about 8,886 accounts per arm. Track margin per assigned account, cancellations and unsubscribe rates. Avoid conditioning evaluation on completing a purchase.

## Shared decision rule

Before enrollment, freeze eligibility, margins for guardrail noninferiority and attribution horizon. Each proposal is a separate trial. For two equal arms the local normal approximation gives n per arm = ceiling[2p(1−p)(1.96+0.84)² / d²]. These are planning estimates for two-sided 5% size and 80% power. Re-estimate with pilot rates, clustering and attrition. Check assignment ratios and wait for complete follow-up. Analyze by intention to treat using a two-sample proportion test and 95% interval. Roll out only with positive lower bound, economic relevance and guardrail compliance. The minimum detectable effect is a power assumption.
