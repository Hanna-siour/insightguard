"""Local, read-only Flask interface for the Olist analysis."""

from functools import lru_cache
from pathlib import Path
import json
import pandas as pd
from flask import Flask, request, render_template, jsonify, Response
from plotly.offline import get_plotlyjs
from models import monitor, METHODS

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
# Compact line icons in a shared 24-unit viewBox.
PAGES = [
    ("overview", "Overview", "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"),
    ("explorer", "Anomaly explorer", "M2 12h5l3-9 4 18 3-9h5"),
    (
        "investigation",
        "Root cause analysis",
        "M9 3h6v5H9z M3 16h6v5H3z M15 16h6v5h-6z M6 16v-4h12v4 M12 12V8",
    ),
    (
        "composition",
        "Composition",
        "M10 3a9 9 0 1 0 11 11H10z M14 2v8h8a9 9 0 0 0-8-8Z",
    ),
    (
        "lab",
        "Experiment lab",
        "M8 3h8 M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3 M7 14h10",
    ),
    ("evaluation", "Model evaluation", "M3 3v18h18 M8 16V9 M13 16V5 M18 16v-4"),
    (
        "analyst",
        "AI analyst",
        "M10 4Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 4 M19 2v6 M16 5h6",
    ),
    ("methods", "Methodology", "M12 5Q7 2 2 4v15q5-2 10 1q5-3 10-1V4Q17 2 12 5v15"),
]
METRICS = ("gmv", "orders", "buyers", "aov")
DIMS = ("state", "category", "kind", "state+kind", "state+category")


@app.get("/")
def home():
    return render_template("index.html", pages=PAGES)


@app.get("/plotly.js")
def plotly_bundle():
    return Response(
        get_plotlyjs(),
        mimetype="text/javascript",
        headers={"Cache-Control": "private,max-age=86400"},
    )


@lru_cache
def daily():
    return (
        pd.read_csv(ROOT / "data/daily.csv", parse_dates=["date"])
        .set_index("date")
        .sort_index()
    )


@lru_cache
def orders():
    return pd.read_csv(ROOT / "data/orders.csv", parse_dates=["date"])


def rows(df):
    return json.loads(df.to_json(orient="records", date_format="iso"))


@lru_cache
def history(metric):
    readings = monitor(daily()[metric])
    readings["date"] = readings.date.dt.strftime("%Y-%m-%d")
    return readings


@app.errorhandler(ValueError)
def invalid(error):
    return jsonify(error=str(error)), 400


@app.errorhandler(FileNotFoundError)
def missing(error):
    return (
        jsonify(
            error=f"Missing {Path(error.filename).name}. Build the data and benchmark files before starting the app."
        ),
        503,
    )


@app.get("/api/meta")
def meta():
    days = daily().reset_index()
    days["date"] = days.date.dt.strftime("%Y-%m-%d")
    return jsonify(
        days=rows(days[["date", "quality", *METRICS]]),
        methods=METHODS,
        dimensions=DIMS,
        sql=(ROOT / "sql/marts.sql").read_text(),
    )


@app.get("/api/history")
def stream():
    metric = request.args.get("metric", "gmv")
    method = request.args.get("method", "Seasonal")
    if metric not in METRICS or method not in METHODS:
        raise ValueError("Choose a listed metric and method.")
    h = history(metric)
    return jsonify(rows(h[h.method == method]))


@app.get("/api/case")
def analysis():
    from diagnostics import investigate, demo
    from reporting import report

    args = request.args
    if args.get("simulated") == "yes":
        return jsonify(case=demo())
    end = args.get("end", "2017-11-24")
    start = args.get("start", end)
    lag = int(args.get("lag", 7))
    dim = args.get("dimension", "state")
    corruption = args.get("corruption", "")
    if dim not in DIMS or corruption not in (
        "",
        "number",
        "direction",
        "percent",
        "cause",
        "missing",
    ):
        raise ValueError("Choose a listed dimension and report variant.")
    if not (
        1 <= lag <= 1000
        and daily().index.min() + pd.Timedelta(days=lag)
        <= pd.Timestamp(start)
        <= pd.Timestamp(end)
        <= daily().index.max()
    ):
        raise ValueError(
            "Choose a date range with enough prior history for the comparison."
        )
    case = investigate(start, end, lag, dim)
    return jsonify(case=case, report=report(case, corruption))


@app.get("/api/controls")
def controls():
    from benchmark import SCENARIOS

    return jsonify(
        scenarios=SCENARIOS,
        **{k: orders()[k].value_counts().index.tolist() for k in ["state", "category"]},
    )


@app.get("/api/lab")
def simulate():
    from benchmark import lab, SCENARIOS

    args = request.args
    scenario = args.get("scenario", "drop")
    magnitude = float(args.get("magnitude", 50)) / 100
    seed = int(args.get("seed", 42))
    duration = int(args.get("duration", 3))
    segment = args.get("segment", "")
    if scenario not in SCENARIOS or not (
        0 <= seed <= 10**6 and 1 <= duration <= 14 and 0.01 <= magnitude <= 1
    ):
        raise ValueError("Check the experiment settings.")
    dim = {"region": "state", "category": "category"}.get(scenario)
    if segment and (not dim or segment not in set(orders()[dim])):
        raise ValueError("Invalid target segment.")
    return jsonify(lab(orders().copy(), scenario, magnitude, duration, seed, segment))


@app.get("/api/evaluation")
def evaluation():
    return jsonify(
        {
            name: rows(pd.read_csv(ROOT / f"results/benchmark/{name}.csv"))
            for name in (
                "summary",
                "by_type",
                "localization",
                "sensitivity",
                "ablation",
                "misses",
            )
        }
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8050, debug=False)
