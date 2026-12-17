"""Contracts for the causal monitor and the two benchmark populations."""

import numpy as np
import pandas as pd
import pytest

from models import METHODS, TEST, monitor
from benchmark import SCENARIOS, classification, inject, match, rank_loss


def signal():
    dates = pd.date_range("2017-01-01", periods=460)
    return pd.Series(
        np.random.default_rng(139).lognormal(7, 0.3, len(dates)), index=dates
    )


@pytest.mark.parametrize("cut", ["2017-09-15", "2017-11-12", "2018-01-23"])
def test_future_is_invisible(cut):
    y = signal()
    full = monitor(y)
    prefix = monitor(y.loc[:cut])
    pd.testing.assert_frame_equal(full[full.date <= cut].reset_index(drop=True), prefix)
    changed = y.copy()
    changed.loc[cut:] *= 100
    modified = monitor(changed)
    cols = ["method", "expected", "lower", "upper", "threshold"]
    pd.testing.assert_frame_equal(
        full.loc[full.date == cut, cols], modified.loc[modified.date == cut, cols]
    )


def test_locked_threshold_and_interval_consistency():
    frame = monitor(signal())
    test = frame[frame.date >= TEST]
    assert set(test.method) == set(METHODS)
    assert test.groupby("method").threshold.nunique().eq(1).all()
    raw = test[test.method != "EWMA"]
    assert (raw.alert == ~raw.observed.between(raw.lower, raw.upper)).all()
    assert (raw.lower >= 0).all()


def test_calendar_holes_are_not_silent_zero_sales():
    y = signal()
    skipped = y.index[-10]
    frame = monitor(y.drop(skipped))
    assert not frame.date.eq(skipped).any()
    with pytest.raises(ValueError):
        monitor(pd.concat([y, y.tail(1)]))


def test_flatline_and_zero_mean_are_safe():
    y = signal() * 0
    y.iloc[-1] = 1
    tail = monitor(y).groupby("method").tail(1)
    assert tail.alert.all() and tail.relative_change.isna().all()
    assert np.isfinite(tail.score).all()


def ledger():
    return pd.DataFrame(
        dict(
            state=["SP", "RJ"] * 10,
            category=["tools", "bed"] * 10,
            kind=["New", "Returning"] * 10,
            gmv=[10.0, 15.0] * 10,
            order_id=[str(i) for i in range(20)],
        ),
        index=pd.date_range("2018-03-15", periods=2).repeat(10),
    )


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_order_injection_is_deterministic_and_isolated(scenario):
    w = ledger()
    first, *metadata = inject(w, scenario, 0.65, 42)
    second, *repeat = inject(w, scenario, 0.65, 42)
    pd.testing.assert_frame_equal(first, second)
    pd.testing.assert_frame_equal(w, ledger())
    assert metadata == repeat
    manifest = metadata[0]
    assert (manifest != len(first)) == (scenario in ("missing", "duplicates", "join"))
    assert first.order_id.duplicated().any() == (scenario in ("duplicates", "join"))
    if scenario == "composition":
        assert len(first) == len(w) and first.kind.eq("Returning").sum() > 10
    if scenario == "control":
        pd.testing.assert_frame_equal(first, w)


def test_localization_and_minimum_support():
    w = ledger()
    changed, _, label, expected, n = inject(w, "region", 1, 7, "SP")
    assert n == 10
    assert rank_loss(w, changed, "state", label) == (1, expected)
    assert rank_loss(w.head(6), changed, "state", label)[0] is None


def test_classification_and_event_deduplication():
    result = classification([1, 1, 1, 0, 0], [1, 1, 0, 1, 0])
    assert result == pytest.approx(
        dict(precision=2 / 3, recall=2 / 3, f1=2 / 3, false_rate=0.5, alerts_30d=15)
    )
    assert match([False, True, True]) == 1
    assert match([True, False]) == 0
    assert match([False, False]) is None
