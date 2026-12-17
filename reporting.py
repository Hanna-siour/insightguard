"""Allow-list verifier for typed claims. No free text from a provider is rendered."""

from typing import Protocol
from copy import deepcopy


class Provider(Protocol):
    def __call__(self, evidence: dict) -> list[dict]: ...


def facts(case):
    a, b = case["before"]["gmv"], case["after"]["gmv"]
    period = [case[k] for k in ("ref_start", "ref_end", "start", "end")]

    def claim(key, metric, value, unit, denominator):
        return dict(
            id=key,
            metric=metric,
            value=round(value, 2),
            unit=unit,
            denominator=denominator,
            period=period,
            direction="up" if value > 0 else "down" if value < 0 else "flat",
            relation="observed",
        )

    claims = [claim("G1", "GMV change", b - a, "BRL", "all item-backed orders")]
    if a:
        claims.append(
            claim("G2", "GMV growth", 100 * (b - a) / a, "%", "reference GMV")
        )
    for k, v in case["shapley"].items():
        claims.append(
            claim("D" + str(len(claims)), k + " allocation", v, "BRL", "Shapley")
        )
    if case["segments"] and case["segments"][0]["eligible"]:
        top = case["segments"][0]
        claims.append(
            claim(
                "S1",
                case["dimension"] + " / " + top["name"],
                top["change"],
                "BRL",
                "segment GMV change",
            )
        )
    return {x["id"]: x for x in claims}


def report(case, corruption="", provider: Provider | None = None):
    """Check completeness, uniqueness and strict canonical claims before release."""
    canonical = facts(case)
    ev = dict(
        source="sql/staging.sql → study → diagnostics.compare",
        quality=case["quality"],
        before=case["before"],
        after=case["after"],
        facts=canonical,
        share_test="Fisher exact, BH within dimension",
        leading=case["segments"][:1],
    )
    proposed = (
        provider(deepcopy(ev)) if provider else deepcopy(list(canonical.values()))
    )
    if corruption:
        i = 1 if corruption == "percent" and len(proposed) > 1 else 0
        c = proposed[i]
        c.update(
            {
                "number": {"value": c["value"] + 7},
                "percent": {"unit": "pp"},
                "cause": {"relation": "caused"},
                "direction": {"direction": "down" if c["direction"] == "up" else "up"},
                "missing": {"id": "unlinked"},
            }[corruption]
        )
    checked = []
    seen = set()
    for c in proposed:
        key = c.get("id") if isinstance(c, dict) else None
        ok = (
            isinstance(key, str)
            and key in canonical
            and key not in seen
            and canonical[key] == c
            and type(c["value"]) in (int, float)
        )
        if ok:
            seen.add(key)
        checked.append(dict(claim=c, status="Verified" if ok else "Rejected"))
    status = "Verified"
    if case["quality"] == "Critical":
        status = "Abstained"
        text = "Critical data risk. Withhold business interpretation. Reconcile daily item counts and ingestion cutoffs first."
    elif len(seen) != len(canonical) or len(proposed) != len(seen):
        status = "Rejected"
        text = "Report withheld. Resolve unsupported, missing or duplicate claims against the evidence."
    else:
        lines = [
            f"{case['start']} to {case['end']} vs {case['ref_start']} to {case['ref_end']} · {case['quality']}"
        ]
        if case["quality"] == "Warning":
            lines.append(
                "Validate volume, missing categories and extract completeness before acting."
            )
        lines.extend(
            f"[{k}] {v['metric']} {v['value']:+,.2f} {v['unit']}"
            for k, v in canonical.items()
        )
        if "S1" in canonical:
            q = ev["leading"][0]["q"]
            lines.append(
                "Order-share test unavailable for overlapping or empty periods."
                if q is None
                else f"[S1] Order-share BH q = {q:.3g}. Exploratory only."
            )
        lines.append(
            "Historical comparison. Segment and factor views overlap. Check stock, campaign and tracking logs. Causality remains unresolved."
        )
        text = "\n".join(lines)
    return dict(text=text, evidence=ev, claims=checked, status=status)
