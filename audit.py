"""Search weekly historical reversals and audit programmatic report mutations."""

from diagnostics import investigate, source
from reporting import report
import pandas as pd
from models import monitor


def run():
    _, daily = source()
    history = monitor(daily.gmv)
    history.to_csv("results/monitor.csv", index=False)
    scan = []
    audits = []
    for end in pd.date_range("2017-01-15", "2018-08-26", freq="D"):
        c = investigate(
            str((end - pd.Timedelta(days=6)).date()), str(end.date()), 7, "kind"
        )
        scan.append(
            dict(
                end=c["end"],
                quality=c["quality"],
                delta=c["after"]["aov"] - c["before"]["aov"],
                within=c["within"],
                mix=c["mix"],
                reversal=c["reversal"],
                minimum=min(min(r["n0"], r["n1"]) for r in c["segments"]),
            )
        )
        if end.weekday() != 6 or c["quality"] == "Critical":
            continue
        for error in ("", "number", "percent", "direction", "cause", "missing"):
            out = report(c, error)
            audits.append(
                dict(
                    end=c["end"],
                    variant=error or "correct",
                    status=out["status"],
                    claims=len(out["claims"]),
                    unsupported=sum(r["status"] == "Rejected" for r in out["claims"]),
                )
            )
    df = pd.DataFrame(scan)
    df.to_csv("results/reversals.csv", index=False)
    print(df[df.reversal])
    a = pd.DataFrame(audits)
    a.to_csv("results/verifier.csv", index=False)
    print(a.groupby(["variant", "status"]).sum(numeric_only=True))
    h = history.query(
        'method=="Seasonal" and alert and date<="2018-08-20"'
    ).sort_values("relative_change")
    print(h.head(8).to_string(index=False))
    print(history.loc[history.date == pd.Timestamp("2017-11-24")].to_string(index=False))


if __name__ == "__main__":
    run()
