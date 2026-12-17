"""One-step monitors. Scores are unsigned diagnostics, never probabilities."""

import numpy as np
import pandas as pd

VALIDATION = pd.Timestamp("2017-10-01")
TEST = pd.Timestamp("2018-01-01")
END = pd.Timestamp("2018-08-28")
METHODS = ("Fixed", "Z-score", "MAD", "Seasonal", "EWMA")
TARGET = 0.95


def _median_scale(values):
    """Gaussian-consistent MAD, calculated around each window's own median."""
    return np.median(np.abs(values - np.median(values))) * 1.4826


def _cutoff(scores):
    # A displayed training/validation alert never uses the full validation set.
    history = (
        scores.shift()
        .expanding(min_periods=21)
        .quantile(TARGET, interpolation="higher")
    )
    calibration = scores.loc[
        (scores.index >= VALIDATION) & (scores.index < TEST)
    ].dropna()
    if len(calibration) >= 60:
        history.loc[history.index >= TEST] = calibration.quantile(
            TARGET, interpolation="higher"
        )
    return history.clip(lower=1e-8)


def detect(s: pd.Series, method: str) -> pd.DataFrame:
    """Evaluate a single dense daily series, learning the alarm budget on validation."""
    past = s.shift()
    rolling = past.rolling(28, min_periods=21)
    center = rolling.mean()
    if method == "Fixed":
        scale = center.abs()
    elif method in ("Z-score", "EWMA"):
        scale = rolling.std()
    elif method == "MAD":
        center = rolling.median()
        scale = rolling.apply(_median_scale, raw=True)
    elif method in ("Seasonal", "No weekday", "RMS scale"):
        # Median of same-weekday lift ratios, adapted to the latest monthly level.
        level = rolling.median()
        ratio = s / level.replace(0, np.nan)
        lift = pd.concat([ratio.shift(7 * k) for k in range(1, 9)], axis=1)
        center = level * lift.median(axis=1).where(lift.count(axis=1) >= 4)
        if method == "No weekday":
            center = level.where(center.notna())
        residuals = (s - center).shift()
        if method == "RMS scale":
            scale = np.sqrt((residuals**2).rolling(42, min_periods=21).mean())
        else:
            scale = residuals.abs().rolling(42, min_periods=21).median() * 1.4826
    else:
        raise ValueError(f"Unknown method {method}")
    scale = scale.clip(lower=1e-8)
    deviation = s - center
    residual = deviation / scale
    score = residual.abs()
    if method == "EWMA":
        score = residual.ewm(alpha=0.35, adjust=False).mean().abs().where(s.notna())
    threshold = _cutoff(score)
    radius = scale * (_cutoff(residual.abs()) if method == "EWMA" else threshold)
    alert = score > threshold
    return (
        pd.DataFrame(
            dict(
                date=s.index,
                method=method,
                observed=s,
                expected=center,
                lower=(center - radius).clip(lower=0),
                upper=center + radius,
                score=score,
                threshold=threshold,
                alert=alert,
                absolute_change=deviation,
                relative_change=deviation / center.replace(0, np.nan),
                severity=np.select(
                    [score > threshold * 1.5, alert],
                    ["High", "Moderate"],
                    default="Normal",
                ),
            )
        )
        .dropna(subset=["score", "threshold", "lower", "upper"])
        .reset_index(drop=True)
    )


def monitor(series: pd.Series) -> pd.DataFrame:
    """Return long daily readings after warm-up. Calendar holes remain missing."""
    s = series.astype(float).copy()
    s.index = pd.to_datetime(s.index)
    if s.index.has_duplicates or (s < 0).any() or np.isinf(s).any():
        raise ValueError("Expected one nonnegative finite reading per date or NaN")
    s = s.sort_index().asfreq("D")
    return pd.concat([detect(s, m) for m in METHODS], ignore_index=True)
