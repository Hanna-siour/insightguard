# Order ledger and metric contracts

~~~mermaid
erDiagram
  raw_orders ||--o{ fact_items : contains
  dim_products ||--o{ fact_items : identifies
  raw_order_payments }o--|| tenders : grouped
  tenders |o--o| fact_orders : attaches
  dim_customers ||--o{ fact_orders : resolves
  fact_items }|--|| fact_orders : summed
  fact_orders ||--o| study : restricted
  dim_dates ||--o{ study : calendars
  study }o--|| daily : aggregated
  study }|--|| segments : partitions
  fact_orders }|--|{ cohorts : membership
~~~

## SQL reading order and data dictionary

The raw tables preserve publisher strings. Required columns bind during SQL compilation. Malformed timestamps or monetary fields fail casting. Each load replaces the local database tables in a transaction. Only the project database belongs at this path.

|Analysis|Output grain and fields|Business use|
|---|---|---|
|[1. Identity](../sql/staging.sql)|dim_customers per customer_id, buyer is customer_unique_id, state is delivery customer state|De-duplicate buyers across orders|
|2. Catalog|dim_products per product_id, category with language fallback|Maintain coverage of unnamed products|
|3. Line ledger|fact_items per order_id and order_item_id, seller_id, product_id, price, freight|Attribute seller sales before aggregating|
|4. Payment splits|tenders per order_id, paid and splits|Avoid multiplying orders by installments or tender rows|
|5. Basket attribution|fact_orders per priced order, ts, date, gmv, units, order_status, kind, buyer, state, category, paid, splits|Choose highest merchandise subtotal, break ties alphabetically. First order uses timestamp then order_id|
|[6. Daily trend](../sql/marts.sql)|daily per dim_dates.date, totals and ratios below|Compare same weekdays, audit volume against previous 28 rows|
|7. Retention|cohorts by cohort month and age_month|Count distinct buyers active in a month relative to inception|
|8. Segment drill-down|segments by date, state, kind, category|Sum mutually exclusive basket assignments|
|9. Seller concentration|seller_rank by month and seller, sales, share, position_in_month|Rank line GMV with ties|
|10. Category loss|category_gaps by day and category|Identify no baskets despite prior 14-day average of at least five|
|11. Seasonality|weekday_profile by ISO weekday|Mean orders and median daily GMV outside Critical days|
|12. Weekly scale|weekly by Monday, days_seen|Assess density and edge weeks|
|[13. Missing matches](../sql/checks.sql)|checks by rule, severity, failures|Anti-join orphan lines and unpriced orders|
|14. Join inflation|fanout for matched orders|Compare semi-join with raw inner join|
|15. Control totals|profile for the extract|Reconcile warehouse coverage|

## Metric tree

**GMV = distinct active buyers × orders per buyer × average order value.** Gross demand at timestamp printed by the source. No timezone conversion. Study includes all priced orders from January 2017 through August 2018 inclusive. Exclude 775 orders without items from the full source. Later cancellations remain in the purchase series. Do not interpret GMV as revenue, profit, payments collected or net sales.

|Measure|Numerator / denominator and grain|Source, exclusions and bias|
|---|---|---|
|GMV, BRL|SUM(price) per order, sum across window|fact_items → study. Excludes freight. Extreme baskets influence totals|
|Orders|COUNT(order_id) per period|study, one priced basket per key. Split checkouts can count twice|
|Active buyers|COUNT(DISTINCT buyer) per window|study. Recalculate across dates. Shared accounts are indistinguishable|
|Frequency|orders / active buyers|diagnostics.metrics on study export. Window length changes exposure|
|AOV, BRL|GMV / orders|daily or recompute on study. Mix-sensitive, never average daily ratios|
|Growth|current / reference − 1|daily.week_ago via LAG or shifted equal-length study window. Suppress undefined growth|
|First and repeat orders|COUNTIF(kind='New') and orders minus first orders|daily.new_buyers and segments. First observed is left-censored. One buyer may place both kinds|
|Repeat order share|returning orders / orders|segments. Different from the share of buyers purchasing twice|
|Cancellation share|canceled baskets / priced orders|daily.canceled_share, retrospective only. Unpriced cancellations excluded|
|Month retention|distinct active cohort members / original cohort size|cohorts. No August 2018. Absent cells need a separate exposure calendar to distinguish zero and future|
|Seller share|seller sales / monthly merchandise total|seller_rank. Partial months reduce comparability|
|Category or state contribution|current group sum − reference group sum|segments. Basket allocation differs from line mix. Never sum across partitions|
|Alarm score|absolute standardized deviation or smoothed residual|[protocol](benchmark.md). No probability interpretation|

Empty periods have undefined rates. The decomposition uses zero placeholders for empty endpoint factors only to preserve the identity. Log allocation is unavailable then. Critical dates block business reporting. If just one group appears or disappears, its observed AOV is carried to the absent side for the mix calculation. Fisher exact tests compare segment vs rest **order shares**, with BH adjustment over all observed groups of one partition. Suppress tests for overlapping windows. Dependence, repeated searches and selection after an alert make q values exploratory. Five prior orders is a ranking screen, not a guarantee of precision.

## Response to data quality findings

- **Critical build failure** on keys, invalid amounts, missing links or failed reconciliation. Stop publication and compare line and tender manifests. Previously built files can remain on disk. Restart the server only after a successful rebuild.
- **Critical date** on empty days or after August 28. Withhold explanations for both comparison windows. Confirm upstream completeness and source cutoff.
- **Warning** on volume below 35% or above 300% of trailing mean, missing-category share up over ten percentage points, or category loss. Inspect source counts, mapping version and campaign logs. These are heuristics, and true spikes also trigger them.
- **Source exceptions** include one priced basket without payment and 1,418 study baskets with Unknown as dominant category. Retain the price and audit payment coverage separately. The 53 category-day gaps warrant review. A quality pass cannot detect all delayed or missing batches.

[16. Customer value](../sql/profile.sql) computes days since the last basket, purchase count, mean inter-order gap and merchandise spend through July 31, 2018 including pre-study history. Spend quintiles split ties by buyer ID. The top fifth accounts for 56.76% of value in that different window. Repeat buyer rate counts buyers with at least two purchases divided by buyers in the quintile. This retrospective summary is excluded from prediction. See [all columns and types](../results/columns.csv) and [source column contract](../sql/schema.json).
