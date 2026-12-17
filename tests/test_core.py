from pathlib import Path
import duckdb
import pandas as pd
import pytest
from diagnostics import compare, demo, investigate, source
from reporting import report


def test_sql():
    db = duckdb.connect("data/warehouse.duckdb", read_only=True)
    assert (
        db.execute(
            "SELECT sum(failures) FROM checks WHERE severity='Critical'"
        ).fetchone()[0]
        == 0
    )
    assert db.execute(
        "SELECT sum(orders),round(sum(gmv)*100) FROM daily"
    ).fetchone() == (98353, 1354171278)
    assert db.execute("SELECT correct < naive FROM fanout").fetchone()[0]
    assert (
        db.execute(
            "SELECT count(*) FROM daily WHERE orders=0 AND quality='Critical'"
        ).fetchone()[0]
        == 6
    )
    db.close()


def test_duplicate_detection():
    con = duckdb.connect()
    con.execute("ATTACH 'data/warehouse.duckdb' AS original (READ_ONLY)")
    for (name,) in con.execute("SHOW TABLES FROM original").fetchall():
        if name not in ("profile", "checks", "fanout"):
            con.execute(f"CREATE VIEW {name} AS FROM original.{name}")
    con.execute(
        "CREATE OR REPLACE VIEW fact_items AS FROM original.fact_items UNION ALL (FROM original.fact_items LIMIT 1)"
    )
    con.execute(Path("sql/checks.sql").read_text())
    assert (
        con.execute("SELECT failures FROM checks WHERE rule='item keys'").fetchone()[0]
        == 1
    )


@pytest.mark.parametrize(
    "dimension", ["state", "category", "kind", "state+kind", "state+category"]
)
def test_reconciliation(dimension):
    c = investigate("2018-05-23", "2018-05-23", 7, dimension)
    a, b = c["before"], c["after"]
    assert b["buyers"] * b["frequency"] * b["aov"] == pytest.approx(b["gmv"])
    delta = b["gmv"] - a["gmv"]
    for view in ["log", "shapley"]:
        assert sum(c[view].values()) == pytest.approx(delta)
    assert sum(x["change"] for x in c["segments"]) == pytest.approx(delta)
    assert c["within"] + c["mix"] == pytest.approx(b["aov"] - a["aov"])
    if dimension == "state":
        assert c["segments"][0]["name"] == "SP"


def test_zero_and_sparse():
    orders, _ = source()
    c = compare(orders[:0], orders[:2], "state")
    assert c["log"] is None and not c["reversal"]
    assert all(x["q"] is None and x["relative"] is None for x in c["segments"])
    assert sum(c["shapley"].values()) == pytest.approx(c["after"]["gmv"])
    assert (
        report(investigate("2018-08-31", "2018-08-31", 7, "state"))["status"]
        == "Abstained"
    )


def test_reversal():
    assert demo()["reversal"] and demo()["mix"] == -90
    assert investigate("2018-07-13", "2018-07-19", 7, "kind")["reversal"]
    assert not investigate("2018-05-23", "2018-05-23", 7, "kind")["reversal"]


def test_verifier():
    c = demo()
    assert report(c)["status"] == "Verified"
    for error in ("direction", "cause", "number", "missing", "percent"):
        assert report(c, error)["status"] == "Rejected"
    for change in (
        {"period": []},
        {"denominator": "buyers"},
        {"value": True},
        {"metric": "traffic"},
    ):

        def adapter(ev):
            claims = list(ev["facts"].values())
            claims[0].update(change)
            return claims

        assert report(c, provider=adapter)["status"] == "Rejected"
    assert (
        report(c, provider=lambda ev: list(ev["facts"].values()) * 2)["status"]
        == "Rejected"
    )
