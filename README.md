# InsightGuard

**[Open the live dashboard ↗](https://hanna-siour.github.io/insightguard/)** · [Two-minute walkthrough](#two-minute-demo) · [Technical report](reports/InsightGuard.pdf)

No login or installation required. Start with **Investigate change** to see how buyer count, order frequency and basket value explain the November sales spike.

**Investigate an e-commerce GMV alert from source records to a defensible business decision.** A DuckDB, Python and Plotly workspace by Hanna Zhang, developed with AI assistance.

A marketplace manager sees sales fall. Is a batch missing? Did fewer buyers order, or did baskets shrink? Which regions warrant investigation? InsightGuard combines data checks, rolling forecasts, exact attribution and claim verification on **98,353 Olist orders**.

**The best forecast missed most injected incidents.** Weekday adjustment reduced forecast WAPE from 24.72% to 21.88% against a matched baseline. Yet a rolling Z-score caught 45.76% of 660 injected events, versus 21.21% for Seasonal. A volatile calibration quarter made the latter unusually conservative. [Read the eight-page study](reports/InsightGuard.pdf) · [Inspect the benchmark](results/benchmark/summary.csv) · [Run locally](#run-locally)

[![Executive overview of the November 24 spike](docs/overview.png)](https://hanna-siour.github.io/insightguard/)

## Two-minute demo

1. **0–25 s** • Open Overview. On November 24, 2017 merchandise value reached R$152,653.74. The seasonal expectation was R$24,385.63. Check the volume warning before proposing a promotion story.
2. **25–55 s** • Click **Investigate change**. Compared with November 17, the increase was R$123,444.67. More buyers accounted for +R$139,222.66, frequency +R$218.72 and AOV −R$15,996.71. Both allocation methods reconcile before rounding. Change the partition to inspect baskets by state and category.
3. **55–80 s** • In **Composition**, load the historical reversal. July 13–19, 2018 shows higher AOV within both customer groups and a slight decline in aggregate.
4. **80–105 s** • In [Experiment lab](https://hanna-siour.github.io/insightguard/#lab), choose Level shift, 80%, 14 days and July 25, 2018. See why all five detectors missed the simulated drop in [the failure analysis](docs/benchmark.md).
5. **105–120 s** • In **AI analyst**, switch from Original to Causal assertion and inspect the rejected claim. The verifier runs without an external language model.

![Waterfall and numerical checks](docs/investigation.png)

## How the web demo works

[GitHub Pages](https://hanna-siour.github.io/insightguard/) serves the dashboard from the `gh-pages` branch. The browser computes period comparisons, Shapley allocations, composition shifts, Fisher tests with BH adjustment and claim checks from aggregate data. Distinct buyer counts use daily totals and counts of successive purchase dates, without exposing order or buyer identifiers.

The demo loads precomputed monitor histories and replays 660 interventions and 10 controls. The local Flask version supports new seeds, durations, magnitudes and target segments. To rebuild the site after the setup below, use `make pages`. To check it against the Python calculations and exercise desktop and mobile layouts in Chrome, use `make test-pages`. Changes to `main` require a separate rebuild and publication of the generated site.

## Run locally

Use Python 3.12, make and curl. Tested on macOS. No GPU, API key or database service. Run from the extracted repository root.

~~~sh
make setup PYTHON=python3.12
make data
make build
make test
make app
~~~

Open [InsightGuard locally](http://127.0.0.1:8050). Stop with Ctrl-C. On the prepared Mac, just run `make app` if the service has stopped. Restart after rebuilding because the server caches data. The ZIP includes benchmark outputs and aggregated exhibits. Rebuild the order ledger locally using the publisher download. See [data access and license](data/README.md) for the manual fallback.

- `make benchmark` regenerates trials, calibration comparisons, matched ablations and figures. CPU timings vary.
- `make audit` regenerates daily monitoring, sliding composition checks and the report mutation audit.
- `make report` typesets the pinned study. Narrative and case interpretations are specific to this snapshot.
- `make reproduce` runs data through report generation sequentially after setup. Use `make browser` for the additional Chrome acceptance test on a laptop with Chrome installed. Set SCREENSHOTS=1 to refresh captures.
- [Automated tests](results/tests.txt) and [browser run](results/browser-tests.txt) cover SQL grain, duplicate handling, temporal leakage, seeded perturbations, score calculations, decomposition, reversal, claim checks and interaction flows. The browser run includes the API test also in the main suite.

## Data and architecture

[Olist's Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) contains anonymized purchases, items, products, payments and customers. The study spans January 2017 through August 2018 and covers 95,121 distinct buyers and R$13,541,712.78 in merchandise. Sum item prices using purchase date regardless of later cancellation. Exclude freight and unpriced orders. This is gross order value. There is no defensible net sales, traffic or conversion series.

~~~mermaid
flowchart LR
  A[Olist CSVs] --> B[DuckDB ledger]
  B --> C{Integrity checks}
  C -->|Pass| D[Daily and segment marts]
  C -->|Fail| X[Stop publication]
  D --> E[One-step forecasts]
  D --> F[Historical comparisons]
  D --> G[Isolated stress tests]
  E --> H[Flask and Plotly]
  G --> H
  F --> I[Typed evidence and verifier]
  I --> H
~~~

**SQL pitfall.** Matching raw line items to split tenders generates 117,601 rows and overstates matched merchandise by 4.54%. [Run the reconciliation](sql/checks.sql) or inspect [the result](results/fanout.csv). The build aggregates sides separately, checks order keys and balances prices to cents. Six empty dates and the partial terminal window require abstention. See the [schema, SQL guide, metric dictionary and quality playbook](docs/schema.md).

## Research questions and results

|Detector|Synthetic precision|Recall|F1|False alarms / 30 negative days|Historical WAPE|Replay event recall|
|---|---:|---:|---:|---:|---:|---:|
|Fixed percentage|.430|.580|.494|2.33|24.94%|20.76%|
|Rolling Z|.607|.438|.509|0.86|24.94%|45.76%|
|Rolling MAD|.574|.521|.546|1.17|24.72%|10.15%|
|Seasonal|.631|.573|.600|1.01|21.88%|21.21%|
|EWMA|.537|.627|.579|1.64|24.94%|1.97%|

**1. Does weekday adjustment help?** Yes for synthetic F1 and forecast error in this design. Use the [matched comparison](results/benchmark/ablation.csv) to separate weekday effects from robust scale. Train through September 2017, calibrate in Q4 and freeze thresholds for January 1–August 28, 2018. Seasonality produced 99.58% empirical coverage at a nominal 95%, suggesting wide bands. All methods missed a simulated 14-day loss of R$438,690.33. [See the failure trace](results/benchmark/failure_trace.png).

Only the **30 fully labeled synthetic series** support false-alarm estimates. **660 semi-synthetic interventions** plus ten unchanged controls use shared real backgrounds. Origin-cluster intervals for event recall are 38.8–53.9% for Z and 11.4–31.7% for Seasonal. Counting only new detections reduces their rates to 36.36% and 16.82%. Original historical alerts have unknown truth. [Design, error analysis and caveats](docs/benchmark.md)

![Event detection by intervention](results/benchmark/event_recall.png)

**2. Where did value move?** Average the six replacement orders of buyers × frequency × AOV to allocate the historical delta. Compare against log-mean decomposition. Within a supplied dimension and window, rank declines in BRL with five prior orders. [Top-three localization](results/benchmark/localization.csv) reached 90% for state and 76.7% for dominant category across 60 trials each. Segment sums reconcile within each partition. Accounting identities cannot establish causes.

**3. Can mix reverse the conclusion?** In [570 eligible weekly pairs](results/reversals.csv), one strict reversal appeared. Within-group gains of R$0.250 per order were offset by a mix effect of −R$0.363. It is a small, post-selected descriptive example. [Three historical investigations and proposed experiments](docs/cases.md)

**4. Can structured verification prevent unsupported reports?** On [504 constructed reports](results/verifier.csv), the verifier rejected 420 mutations and retained all 84 correct controls. It checks values, denominators, periods, directions, units, attribution and allowed relations. Critical quality status blocks release. A Python provider protocol supports future adapters. There is no evidence here about an actual LLM's accuracy.

## Reuse and limitations

- [BI exports and setup](dashboards/README.md) • [Excel report](outputs/insightguard/Performance.xlsx) • [Research figures](results/benchmark)
- Results depend on one historical marketplace, ten shared replay origins, imperfect identity history and the chosen generator. An independent upstream manifest makes the simulated quality faults easy to identify. No business outcome or production deployment is claimed.
- Next steps include asymmetric calibration on a fresh period, adjudicated incident labels, clustered inference for repeat buyers and blinded review of actual LLM reports.
- Original code uses the [MIT license](LICENSE). Data and derived exhibits credit Olist and retain [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Check permissions before any commercial use.

## References

[Rolling-origin evaluation](https://otexts.com/fpp3/tscv.html) · [EWMA](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/ewma.htm) · [Anomaly evaluation](https://arxiv.org/abs/2109.05257) · [HotSpot](https://ieeexplore.ieee.org/document/8288614/) · [Shapley allocation](https://doi.org/10.1007/s10888-011-9214-z) · [Multiple testing](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x) · [Simpson](https://academic.oup.com/jrsssb/article/13/2/238/7026675) · [FActScore](https://aclanthology.org/2023.emnlp-main.741/)
