# Olist data contract

Publisher [Olist and collaborators](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) • [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Noncommercial portfolio analysis. The original anonymized snapshot is unchanged. Translated category labels, basket assignments, derived tables, screenshots and figures based on it retain attribution and the same license. No endorsement. Obtain separate rights before commercial reuse.

Run `make data` from the repository root. The publisher's download endpoint worked without credentials during this build. If it returns an HTML challenge, download the dataset ZIP from the link above and replace only `data/raw/olist.zip` before retrying. The SHA-256 check in download.py pins the exact archive. Investigate a changed hash before accepting another export. Never commit raw CSVs, identifiers, local ledgers or the DuckDB file.

Nine source files, 126,186,995 uncompressed bytes. Orders run from September 4, 2016 through October 17, 2018. The last priced order is September 3. Use six tables including translation. Geolocation, reviews and seller attributes are unnecessary for this analysis. The snapshot lacks site events, contemporaneous ingestion logs, refund completeness and reliable exposure denominators. Product categories use English where mapped, then Portuguese and finally Unknown.

Inspect [source profile](../results/profile.csv), [weekly totals](../results/weekly.csv), [weekday shape](../results/weekday_profile.csv) and [quality findings](../results/checks.csv). Start and end weeks may be short. Six empty calendar days are retained with zero observed GMV. Do not infer an actual zero demand day. The output window is fixed to this snapshot.
