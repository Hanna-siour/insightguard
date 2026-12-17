# Tableau and Power BI handoff

Import daily.csv as the one-row-per-date spine. Relate date to segments.csv (many) and ../results/monitor.csv (many by method). In Power BI use single direction from daily. In Tableau use logical relationships. Physical joins repeat totals. Keep cohorts.csv as a separate source.

1. Use ISO dates and Brazilian reais. Put date and SUM(gmv) from daily on a line, filter the monitor to Seasonal and overlay expected, lower and upper. Mark alerts and shade Critical dates. Use daily quality as a filter.
2. In the drill-down use only segments measures. Date and state filter a category bar chart. Add kind to color. Use SUM([gmv])/SUM([orders]) for weighted AOV and SUM(IF [kind]='Returning' THEN [orders] ELSE 0 END)/SUM([orders]) for repeat share. Compare equal windows with a date parameter. For day growth use SUM([gmv])/LOOKUP(SUM([gmv]),-7)-1 on the dense daily calendar with zero denominators suppressed.
3. Put cohort month on rows and age_month on columns, color by MIN(retention). Do not fill all blanks as zero. The monthly report uses SUM of order counts and amounts and recomputes AOV, excluding no warning days. Compare the totals against results/profile.csv. Buyer counts across multiple days require the local order ledger.
4. The Excel snapshot is in outputs/insightguard. Rebuild with node dashboards/workbook.mjs where the OpenAI artifact-tool package is available. The core application does not require Node. The workbook uses live formulas and a chart. Its monthly formulas assume fixed chronological rows, so restore daily date order after sorting.

No native Tableau or Power BI workbook is included.
