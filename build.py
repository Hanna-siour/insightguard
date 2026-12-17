"""Rebuild the local warehouse and publish checked extracts."""
from pathlib import Path
import duckdb, logging
def build():
    logging.basicConfig(level=logging.INFO)
    db=duckdb.connect('data/warehouse.duckdb')
    db.execute('BEGIN')
    for name, in db.execute("show tables").fetchall():
        db.execute(f'DROP TABLE "{name}"')
    for name in ('customers','products','order_items','orders','order_payments','translation'):
        file='product_category_name_translation' if name=='translation' else f'olist_{name}_dataset'
        db.execute(f"CREATE TABLE raw_{name} AS FROM read_csv('data/raw/{file}.csv',all_varchar=true)")
    for script in ('staging','marts','checks'):
        db.execute(Path(f'sql/{script}.sql').read_text())
    logging.info(db.execute('FROM checks').fetchall())
    if db.execute("select count(*) from checks where severity='Critical' and failures<>0").fetchone()[0]:
        raise ValueError('Source integrity failure. Suppressing publication.')
    db.execute("UPDATE daily SET quality='Warning' WHERE quality='OK' AND date IN (SELECT date FROM category_gaps)")
    db.execute('COMMIT')
    for name in ['checks','weekday_profile','weekly','fanout','profile','category_gaps','daily','segments','cohorts']:
        folder='dashboards' if name in ['daily','segments','cohorts'] else 'results'
        db.execute(f"COPY (FROM {name} ORDER BY ALL) TO '{folder}/{name}.csv' (HEADER)")
    db.execute("COPY (SELECT date,gmv,orders,buyers,aov,quality FROM daily ORDER BY date) TO 'data/daily.csv' (HEADER)")
    db.execute("COPY (SELECT date,order_id,buyer,state,category,kind,gmv FROM study ORDER BY date,order_id) TO 'data/orders.csv' (HEADER)")
    db.close()
if __name__=='__main__':build()
