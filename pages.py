"""Build a standalone Pages site using explicit, identifier-free exports."""

import json
import shutil
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

from app import app, orders, METRICS, METHODS
from benchmark import prepare, inject
from diagnostics import demo

OUT = Path("public")
RESULTS = Path("results/benchmark")


def save(name, value):
    (OUT / name).write_text(json.dumps(value, separators=(",", ":"), allow_nan=False))


def replays():
    """Recreate daily paths and pair them with locked-cutoff event results."""
    ledger = prepare(orders())
    truth = pd.read_csv(RESULTS / "interventions.csv")
    hits = pd.read_csv(RESULTS / "detections.csv").query("multiplier == 1")
    cases = json.loads(truth.to_json(orient="records"))
    for case in cases:
        window = ledger.loc[case["start"] : case["end"]]
        changed, *_ = inject(
            window, case["scenario"], case["magnitude"], case["seed"], case["segment"]
        )
        series = window.groupby(level=0).gmv.sum().to_frame("original")
        series["injected"] = changed.groupby(level=0).gmv.sum()
        series = series.fillna(0).round(2)
        assert abs((series.injected - series.original).sum() - case["impact"]) < 0.005
        case["days"] = [
            dict(date=str(d.date()), original=row.original, injected=row.injected)
            for d, row in series.iterrows()
        ]
        result = hits[hits.seed == case["seed"]][["method", "detected", "delay"]]
        assert len(result) == 5
        case["results"] = json.loads(result.to_json(orient="records"))
    return cases


def build():
    """Export only site assets, public aggregates and anonymous repeat counts."""
    OUT.mkdir(exist_ok=True)
    (OUT / ".nojekyll").touch()
    with app.test_client() as client:
        html = (
            client.get("/")
            .text.replace('href="/static/', 'href="./')
            .replace('src="/static/', 'src="./')
            .replace('src="/plotly.js"', 'src="./plotly.js"')
        )
        html = html.replace(
            '<script defer src="./app.js">',
            '<script defer src="./pages.js"></script>\n<script defer src="./app.js">',
        )
        (OUT / "index.html").write_text(html)
        for file in ("app.js", "style.css", "pages.js"):
            shutil.copyfile(Path("static") / file, OUT / file)
        (OUT / "plotly.js").write_text(get_plotlyjs())
        meta = client.get("/api/meta").get_json()
        save("meta.json", meta)
        save("evaluation.json", client.get("/api/evaluation").get_json())
        for metric in METRICS:
            for method in METHODS:
                save(
                    f"{metric}-{method}.json",
                    client.get(
                        "/api/history",
                        query_string={"metric": metric, "method": method},
                    ).get_json(),
                )
    dates = {r["date"]: i for i, r in enumerate(meta["days"])}
    # Distinct buyers = daily uniques minus repeat visits whose previous
    # visit also falls in the requested window. No customer keys leave Python.
    visits = orders()[["buyer", "date"]].drop_duplicates().sort_values("date")
    visits["day"] = visits.date.dt.strftime("%Y-%m-%d").map(dates)
    visits["previous"] = visits.groupby("buyer").day.shift()
    pairs = visits.groupby(["day", "previous"]).size()
    repeat = [[] for _ in dates]
    for (i, j), count in pairs.items():
        repeat[i].append([int(j), int(count)])
    groups = [[] for _ in dates]
    data = pd.read_csv("dashboards/segments.csv", keep_default_na=False)
    for r in data.itertuples():
        groups[dates[r.date]].append(
            [r.state, r.kind, r.category, round(r.gmv * 100), r.orders]
        )
    save("aggregates.json", dict(groups=groups, repeat=repeat, simulated=demo()))
    save("replays.json", replays())


if __name__ == "__main__":
    build()
