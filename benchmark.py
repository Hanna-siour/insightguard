"""Replay order-level perturbations and score monitors under two label regimes."""

import os
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from models import END, METHODS, TEST, VALIDATION, detect, monitor

OUT = Path("results/benchmark")
SCENARIOS = [
    "drop",
    "gradual",
    "shift",
    "spike",
    "region",
    "category",
    "composition",
    "missing",
    "duplicates",
    "join",
    "control",
    "multiple",
]
FAULTS = {"missing", "duplicates", "join"}
DIMENSIONS = {"region": "state", "category": "category"}
MULTIPLIERS = [0.75, 1.0, 1.25]


def prepare(orders):
    """Build sorted historical ledger without changing the source."""
    return (
        orders.assign(date=pd.to_datetime(orders.date))
        .set_index("date")
        .sort_index()
        .loc[:END]
    )


def aggregate(orders):
    """Retain the full date spine, including initial calendar gaps."""
    return (
        orders.groupby(level=0)
        .gmv.sum()
        .reindex(pd.date_range("2017-01-01", END), fill_value=0.0)
        .round(2)
    )


def inject(window, scenario, magnitude, seed, segment=""):
    """Perturb an isolated copy of order records and return manifest count and injection metadata."""
    rng = np.random.default_rng(seed)
    if scenario not in SCENARIOS:
        raise ValueError("Unknown intervention")
    dimension = DIMENSIONS.get(scenario)
    if dimension:
        segment = segment or window[dimension].value_counts().index[0]
        if segment not in window[dimension].values:
            raise ValueError(
                "Segment absent from this window. Try another seed or segment."
            )
        eligible = (window[dimension] == segment).to_numpy()
    elif scenario == "multiple":
        segment = "SP + RJ"
        eligible = window.state.isin(["SP", "RJ"]).to_numpy()
    elif scenario == "composition":
        segment = "New → Returning mix"
        eligible = (window.kind == "New").to_numpy()
    else:
        segment = "All"
        eligible = np.ones(len(window), bool)
    rate = magnitude
    if scenario == "gradual":
        rate = (
            magnitude
            * ((window.index - window.index.min()).days.to_numpy() + 1)
            / ((window.index.max() - window.index.min()).days + 1)
        )
    # Expected ledger distortion under Bernoulli selection, conditional on this window.
    eligible_mass = (window.gmv.to_numpy() * eligible * rate).sum()
    expected = -eligible_mass
    if scenario in ("spike", "duplicates", "join"):
        expected = eligible_mass
    if scenario == "composition":
        pool = window[window.kind == "Returning"]
        if pool.empty:
            raise ValueError("No returning orders in selected event")
        expected += pool.gmv.mean() * eligible.sum() * magnitude
    if scenario == "control":
        expected = 0.0
    selected = eligible & (rng.random(len(window)) < rate)
    if scenario == "control":
        changed = window.copy()
    elif scenario in ("spike", "duplicates", "join"):
        extra = window[selected].copy()
        if scenario == "spike":
            extra["order_id"] = "sim-" + extra.order_id.astype(str)
            changed = pd.concat([window, extra])
        elif scenario == "join":
            # Accidental fanout from a tag bridge with two matches for selected orders.
            tags = pd.DataFrame(
                {
                    "order_id": pd.concat(
                        [window.order_id, extra.order_id], ignore_index=True
                    )
                }
            )
            changed = (
                window.rename_axis("date")
                .reset_index()
                .merge(tags, on="order_id")
                .set_index("date")
            )
        else:
            changed = pd.concat([window, extra])
    else:
        changed = window[~selected].copy()
        if scenario == "composition" and selected.any():
            replicas = []
            for date, group in window[selected].groupby(level=0):
                replacement = pool.iloc[rng.integers(len(pool), size=len(group))].copy()
                replacement.index = group.index
                replacement["order_id"] = "sim-" + group.order_id.to_numpy()
                replicas.append(replacement)
            changed = pd.concat([changed, *replicas])
    manifest = len(window) if scenario in FAULTS else len(changed)
    return (
        changed,
        manifest,
        str(segment),
        round(float(expected), 2),
        int(selected.sum()) if scenario != "control" else 0,
    )


def rank_loss(reference, changed, dim, segment):
    """Rank segments by observed BRL loss and return target rank and estimated change."""
    baseline = reference.groupby(dim).gmv.agg(["sum", "size"])
    delta = changed.groupby(dim).gmv.sum().sub(baseline["sum"], fill_value=0)
    ranked = delta.reindex(baseline.index[baseline["size"] >= 5]).sort_values(
        kind="stable"
    )
    rank = int(ranked.index.get_loc(segment)) + 1 if segment in ranked.index else None
    return rank, float(delta.get(segment, 0))


def match(alerts):
    """First within-event hit only. None is a miss."""
    indices = np.flatnonzero(alerts)
    return int(indices[0]) if len(indices) else None


def replay(orders, base, start, scenario, magnitude, duration, seed, segment=""):
    """Run a single isolated intervention, preserving historical observations before onset."""
    dates = pd.date_range(start, periods=duration)
    window = orders.loc[start : dates[-1]]
    changed, manifest, label, expected, affected = inject(
        window, scenario, magnitude, seed, segment
    )
    injected = base.copy()
    injected.loc[dates] = (
        changed.groupby(level=0).gmv.sum().reindex(dates, fill_value=0).round(2)
    )
    rank = estimate = None
    if scenario in DIMENSIONS:
        offset = pd.Timedelta(days=((duration + 6) // 7) * 7)
        ref = orders.loc[start - offset : dates[-1] - offset]
        rank, estimate = rank_loss(ref, changed, DIMENSIONS[scenario], label)
    metadata = dict(
        start=str(start.date()),
        end=str(dates[-1].date()),
        scenario=scenario,
        magnitude=magnitude,
        duration=duration,
        seed=seed,
        segment=label,
        impact=round(float((injected.loc[dates] - base.loc[dates]).sum()), 2),
        rank=rank,
        estimate=estimate,
        quality=bool(changed.order_id.duplicated().any() or manifest != len(changed)),
        before=len(window),
        after=len(changed),
        manifest=manifest,
        expected_impact=expected,
        affected=affected,
    )
    predictions = monitor(injected.loc[: dates[-1]])
    event = predictions[predictions.date.isin(dates)]
    return metadata, event, injected.loc[dates]


def lab(orders, scenario="drop", magnitude=0.5, duration=3, seed=42, segment=""):
    """Run an interactive simulation in a seeded test window. Quality=True signals a fault."""
    if (
        scenario not in SCENARIOS
        or not 0 < magnitude <= 1
        or not 1 <= duration <= 14
        or not 0 <= seed <= 10**6
    ):
        raise ValueError("Invalid perturbation parameters")
    ledger = prepare(orders)
    base = aggregate(ledger)
    start = TEST + pd.Timedelta(days=int(np.random.default_rng(seed).integers(14, 205)))
    meta, event, y = replay(
        ledger, base, start, scenario, magnitude, duration, seed, segment
    )
    meta["days"] = [
        dict(date=str(d.date()), original=float(base.at[d]), injected=float(y.at[d]))
        for d in y.index
    ]
    meta["results"] = [
        dict(method=m, detected=bool(g.alert.any()), delay=match(g.alert))
        for m, g in event.groupby("method")
    ]
    return meta


def classification(y, alerts):
    """Micro rates on fully labeled days only."""
    y = np.asarray(y, dtype=bool)
    alerts = np.asarray(alerts, dtype=bool)
    tp = np.sum(y & alerts)
    fp = np.sum(~y & alerts)
    return dict(
        precision=tp / max(1, alerts.sum()),
        recall=tp / max(1, y.sum()),
        f1=2 * tp / max(1, alerts.sum() + y.sum()),
        false_rate=fp / max(1, (~y).sum()),
        alerts_30d=30 * fp / max(1, (~y).sum()),
    )


def synthetic(base):
    """Fully labeled paths with their own causal calibration and disjoint test events."""
    train = base[base.index < VALIDATION]
    profile = train.groupby(train.index.day_of_week).mean().to_numpy()
    records = []
    for seed in range(30):
        rng = np.random.default_rng(seed)
        y = pd.Series(
            profile[base.index.day_of_week]
            * rng.lognormal(-(0.15**2) / 2, 0.15, len(base)),
            index=base.index,
        )
        truth = pd.Series(False, index=y.index)
        for j, (length, shift) in enumerate(
            zip([1, 3, 7, 1, 3, 7], [-0.2, -0.5, -0.8, 0.8, 0.5, 0.2])
        ):
            start = TEST + pd.Timedelta(days=35 * j + int(rng.integers(1, 15)))
            dates = pd.date_range(start, periods=length)
            y.loc[dates] *= 1 + shift
            truth.loc[dates] = True
        readings = pd.concat(
            [monitor(y), detect(y, "No weekday"), detect(y, "RMS scale")],
            ignore_index=True,
        )
        for method, g in readings[readings.date >= TEST].groupby("method"):
            for multiplier in MULTIPLIERS:
                records.append(
                    dict(
                        seed=seed,
                        method=method,
                        multiplier=multiplier,
                        **classification(
                            truth.loc[g.date], g.score > multiplier * g.threshold
                        ),
                    )
                )
    paths = pd.DataFrame(records)
    paths.to_csv(OUT / "synthetic_paths.csv", index=False)
    # Equal number of positives/negatives per path. Recover counts before pooling precision.
    paths["tp"] = paths.recall * 22
    paths["fp"] = paths.false_rate * ((END - TEST).days + 1 - 22)
    pooled = (
        paths.groupby(["method", "multiplier"]).mean(numeric_only=True).reset_index()
    )
    pooled["precision"] = pooled.tp / (pooled.tp + pooled.fp)
    pooled["f1"] = 2 * pooled.tp / (22 + pooled.tp + pooled.fp)
    ablation = []
    for m in ("Seasonal", "No weekday", "RMS scale"):
        g = detect(base, m)
        g = g[g.date >= TEST]
        ablation.append(
            dict(
                method=m,
                wape=(g.observed - g.expected).abs().sum() / g.observed.sum(),
                coverage=g.observed.between(g.lower, g.upper).mean(),
            )
        )
    pd.DataFrame(ablation).merge(
        pooled[pooled.multiplier == 1].drop(columns=["seed", "tp", "fp"]), on="method"
    ).to_csv(OUT / "ablation.csv", index=False)
    return pooled[pooled.method.isin(METHODS)].drop(columns=["tp", "fp", "seed"])


def historical(ledger, base):
    """Cross event types, durations and intervention strengths over ten historical blocks."""
    original = monitor(base)
    records = []
    metadata = []
    for i, start in enumerate(pd.date_range("2018-01-08", periods=10, freq="22D")):
        print("Replay", start.date(), flush=True)
        prefix = ledger.loc[: start - pd.Timedelta(days=1)]
        targets = {
            s: prefix[d].value_counts().index[i % 3] for s, d in DIMENSIONS.items()
        }
        for scenario in SCENARIOS:
            durations = {
                "shift": [7, 14],
                "gradual": [3, 7],
                "spike": [1, 2],
                "control": [7],
            }.get(scenario, [1, 5])
            for duration in durations:
                for magnitude in ([0.0] if scenario == "control" else [0.2, 0.5, 0.8]):
                    seed = 1701 + len(metadata)
                    meta, event, y = replay(
                        ledger,
                        base,
                        start,
                        scenario,
                        magnitude,
                        duration,
                        seed,
                        targets.get(scenario, ""),
                    )
                    metadata.append(meta)
                    untouched = original[original.date.isin(y.index)]
                    for method, g in event.groupby("method"):
                        raw = untouched[untouched.method == method]
                        for multiplier in MULTIPLIERS:
                            delay = match(g.score > multiplier * g.threshold)
                            prior = bool((raw.score > multiplier * raw.threshold).any())
                            records.append(
                                dict(
                                    seed=seed,
                                    method=method,
                                    multiplier=multiplier,
                                    detected=delay is not None,
                                    delay=delay,
                                    prior=prior,
                                    incremental=delay is not None and not prior,
                                )
                            )
    truth = pd.DataFrame(metadata)
    truth.to_csv(OUT / "interventions.csv", index=False)
    hits = pd.DataFrame(records)
    hits.to_csv(OUT / "detections.csv", index=False)
    return hits.merge(truth, on="seed", validate="many_to_one")


def forecasts(base):
    """Score untouched historical forecasts and time ten fits per method."""
    rows = []
    for method in METHODS:
        start = perf_counter()
        for _ in range(10):
            frame = detect(base, method)
        ms = (perf_counter() - start) * 100
        for end in [END, pd.Timestamp("2018-07-31")]:
            g = frame[frame.date.between(TEST, end)]
            error = g.observed - g.expected
            rows.append(
                dict(
                    method=method,
                    through=str(end.date()),
                    mae=error.abs().mean(),
                    rmse=np.sqrt((error**2).mean()),
                    wape=error.abs().sum() / g.observed.sum(),
                    coverage=g.observed.between(g.lower, g.upper).mean(),
                    historical_alerts_30d=30 * g.alert.mean(),
                    threshold=g.threshold.iloc[-1],
                    ms_per_series=ms,
                )
            )
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "forecast.csv", index=False)
    return table[table.through == str(END.date())].drop(columns="through")


def evaluate(events, synthetic_rates, forecast):
    """Produce disjoint operating-point summaries and diagnostic ablations."""
    experiments = events[events.scenario != "control"]
    main = experiments[experiments.multiplier == 1].copy()
    for key in ["scenario", "magnitude", "duration", "start"]:
        main.groupby(["method", key]).agg(
            event_recall=("detected", "mean"),
            delay=("delay", "mean"),
            n=("seed", "size"),
            incremental=("incremental", "mean"),
        ).reset_index().to_csv(
            OUT / f"by_{'type' if key=='scenario' else key}.csv", index=False
        )
    curve = (
        experiments.groupby(["method", "multiplier"])
        .agg(
            event_recall=("detected", "mean"),
            delay=("delay", "mean"),
            incremental=("incremental", "mean"),
            background=("prior", "mean"),
        )
        .reset_index()
        .merge(synthetic_rates, on=["method", "multiplier"])
    )
    curve.to_csv(OUT / "sensitivity.csv", index=False)
    by_origin = main.pivot_table(
        index="start", columns="method", values="detected", aggfunc="mean"
    )
    indices = np.random.default_rng(2027).integers(
        0, len(by_origin), (2000, len(by_origin))
    )
    samples = by_origin.to_numpy()[indices].mean(axis=1)
    ci = pd.DataFrame(
        np.quantile(samples, [0.025, 0.975], axis=0).T,
        index=by_origin.columns,
        columns=["ci_low", "ci_high"],
    )
    summary = (
        curve[curve.multiplier == 1]
        .drop(columns="multiplier")
        .merge(forecast, on="method")
        .merge(ci.reset_index(), on="method")
    )
    summary.to_csv(OUT / "summary.csv", index=False)
    print(summary.to_string(index=False))
    unique = main.drop_duplicates("seed").copy()
    unique["fault"] = unique.scenario.isin(FAULTS)
    unique["correct"] = unique.quality == unique.fault
    unique["no_check"] = ~unique.fault
    unique.groupby("fault").agg(
        n=("seed", "size"),
        accuracy=("correct", "mean"),
        without_gate=("no_check", "mean"),
    ).to_csv(OUT / "quality.csv")
    local = unique[unique.scenario.isin(DIMENSIONS)].copy()
    local["top1"] = local["rank"] == 1
    local["top3"] = local["rank"] <= 3
    local["mrr"] = 1 / local["rank"].fillna(np.inf)
    local["error"] = (local.estimate - local.impact).abs()
    location = (
        local.groupby("scenario")
        .agg(
            top1=("top1", "mean"),
            top3=("top3", "mean"),
            mrr=("mrr", "mean"),
            n=("seed", "size"),
            mae_brl=("error", "mean"),
            eligible=("rank", "count"),
        )
        .reset_index()
    )
    location.to_csv(OUT / "localization.csv", index=False)
    print(location)
    main[~main.detected].sort_values("impact").groupby(["method", "scenario"]).head(
        1
    ).to_csv(OUT / "misses.csv", index=False)
    plot(summary, curve, main)


def plot(summary, curve, main):
    """Render model operating points and intervention-level recall."""
    os.environ.setdefault("MPLCONFIGDIR", "/tmp/insightguard-mpl")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "text.color": "#18334a",
            "axes.labelcolor": "#18334a",
            "axes.titleweight": "bold",
        }
    )
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    colors = ["#7656ad", "#aa5515", "#00786f", "#3059ab", "#9f355b"]
    for i, row in summary.iterrows():
        x = curve[curve.method == row.method]
        left.errorbar(
            row.event_recall,
            i,
            xerr=[[row.event_recall - row.ci_low], [row.ci_high - row.event_recall]],
            fmt="o",
            capsize=4,
            color=colors[i],
        )
        right.plot(
            x.alerts_30d, x.event_recall, "o-", color=colors[i], label=row.method
        )
    left.set_yticks(range(len(summary)), summary.method)
    left.set(
        xlabel="Event recall · historical injections",
        title="95% calendar-origin bootstrap intervals",
    )
    right.set(
        xlabel="False alerts / 30 clean synthetic days",
        ylabel="Historical injection recall",
        title="Sensitivity to cutoff multiplier",
    )
    right.legend(fontsize=8)
    for ax in (left, right):
        ax.grid(alpha=0.2)
    fig.savefig(OUT / "operating_points.png", dpi=180)
    plt.close(fig)
    matrix = main.pivot_table(
        index="scenario", columns="method", values="detected", aggfunc="mean"
    )
    fig, ax = plt.subplots(figsize=(7, 5), layout="constrained")
    ax.imshow(matrix.to_numpy(), vmin=0, vmax=1, cmap="BuGn", aspect="auto")
    for (i, j), v in np.ndenumerate(matrix.to_numpy()):
        ax.text(
            j,
            i,
            f"{v:.0%}",
            ha="center",
            va="center",
            color="white" if v > 0.60 else "#18334a",
        )
    ax.set_xticks(range(len(matrix.columns)), matrix.columns)
    ax.set_yticks(range(len(matrix)), matrix.index)
    ax.set_title("Event recall by intervention · 60 windows per row", pad=12)
    fig.savefig(OUT / "event_recall.png", dpi=180)
    plt.close(fig)


def failure_trace(ledger, base):
    """Explain a fixed post-hoc stress case. This selection does not tune the model."""
    meta, event, series = replay(
        ledger, base, pd.Timestamp("2018-07-25"), "shift", 0.8, 14, 2321
    )
    event = event.assign(unmodified=event.date.map(base), seed=meta["seed"])
    event.to_csv(OUT / "failure_trace.csv", index=False)
    import matplotlib.pyplot as plt
    from matplotlib.dates import DateFormatter

    g = event[event.method == "Seasonal"]
    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(9, 5.5), sharex=True, layout="constrained", height_ratios=(2, 1)
    )
    top.fill_between(
        g.date, g.lower / 1000, g.upper / 1000, color="#e0eff5", label="Seasonal band"
    )
    top.plot(g.date, g.unmodified / 1000, c="#3059ab", label="Unchanged history")
    top.plot(g.date, g.expected / 1000, c="#00786f", ls="--", label="One-step forecast")
    top.plot(g.date, series / 1000, "o-", c="#ad425b", label="Injected GMV")
    top.set(
        ylabel="GMV · R$ thousands",
        title="A simulated two-week volume shock inside a wide band",
    )
    top.set_ylim(bottom=0)
    top.legend(loc="upper left", ncol=2, fontsize=8)
    bottom.set_prop_cycle(color=["#7656ad", "#aa5515", "#00786f", "#3059ab", "#9f355b"])
    for m, frame in event.groupby("method"):
        bottom.plot(frame.date, frame.score / frame.threshold, label=m)
    bottom.axhline(1, ls=":", c="#18334a")
    bottom.set(ylabel="Score / cutoff", ylim=(0, 1.13), xlabel="2018 · alarm above 1")
    bottom.legend(
        loc="lower center", bbox_to_anchor=(0.5, 1), ncol=5, fontsize=8, frameon=False
    )
    bottom.xaxis.set_major_formatter(DateFormatter("%b %d"))
    fig.savefig(OUT / "failure_trace.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    ledger = prepare(pd.read_csv("data/orders.csv"))
    base = aggregate(ledger)
    evaluate(historical(ledger, base), synthetic(base), forecasts(base))
    failure_trace(ledger, base)
