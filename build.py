"""Rebuild the local warehouse and publish checked extracts."""

from pathlib import Path
import duckdb, logging, json


def build():
    """Fail closed on column drift or a broken grain before publishing CSVs."""
    logging.basicConfig(level=logging.INFO)
    schemas = json.loads(Path("sql/schema.json").read_text())
    db = duckdb.connect("data/warehouse.duckdb")
    db.execute("BEGIN")
    for (name,) in db.execute("show tables").fetchall():
        db.execute(f'DROP TABLE "{name}"')
    for name in (
        "customers",
        "products",
        "order_items",
        "orders",
        "order_payments",
        "translation",
    ):
        file = (
            "product_category_name_translation"
            if name == "translation"
            else f"olist_{name}_dataset"
        )
        db.execute(
            f"CREATE TABLE raw_{name} AS FROM read_csv('data/raw/{file}.csv',all_varchar=true)"
        )
        actual = [row[0] for row in db.execute(f"DESCRIBE raw_{name}").fetchall()]
        if actual != schemas[file]:
            raise ValueError(f"Unexpected columns in {file}. Review sql/schema.json.")
    for script in ("staging", "marts", "checks", "profile"):
        db.execute(Path(f"sql/{script}.sql").read_text())
    logging.info(db.execute("FROM checks").fetchall())
    if db.execute(
        "select count(*) from checks where severity='Critical' and failures<>0"
    ).fetchone()[0]:
        raise ValueError("Source integrity failure. Suppressing publication.")
    db.execute(
        "UPDATE daily SET quality='Warning' WHERE quality='OK' AND date IN (SELECT date FROM category_gaps)"
    )
    db.execute("COMMIT")
    db.execute("""COPY (SELECT table_name, ordinal_position, column_name, data_type
        FROM information_schema.columns WHERE table_schema='main'
        ORDER BY 1,2) TO 'results/columns.csv' (HEADER)""")
    for name in [
        "checks",
        "concentration",
        "weekday_profile",
        "weekly",
        "fanout",
        "profile",
        "category_gaps",
        "daily",
        "segments",
        "cohorts",
    ]:
        folder = "dashboards" if name in ["daily", "segments", "cohorts"] else "results"
        db.execute(f"COPY (FROM {name} ORDER BY ALL) TO '{folder}/{name}.csv' (HEADER)")
    db.execute(
        "COPY (SELECT date,gmv,orders,buyers,aov,quality FROM daily ORDER BY date) TO 'data/daily.csv' (HEADER)"
    )
    db.execute(
        "COPY (SELECT date,order_id,buyer,state,category,kind,gmv FROM study ORDER BY date,order_id) TO 'data/orders.csv' (HEADER)"
    )
    db.close()


if __name__ == "__main__":
    build()
