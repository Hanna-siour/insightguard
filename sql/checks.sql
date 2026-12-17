CREATE TABLE checks AS
SELECT 'order keys' rule,'Critical' severity,count(*)-count(distinct order_id) failures FROM raw_orders
UNION ALL SELECT 'item keys','Critical',count(*)-count(distinct (order_id,order_item_id)) FROM fact_items
UNION ALL SELECT 'product keys','Critical',count(*)-count(distinct product_id) FROM dim_products
UNION ALL SELECT 'customer keys','Critical',count(*)-count(distinct customer_id) FROM dim_customers
UNION ALL SELECT 'payment keys','Critical',count(*)-count(distinct(order_id,payment_sequential)) FROM raw_order_payments
UNION ALL SELECT 'orphan lines','Critical',count(*) FROM fact_items ANTI JOIN raw_orders USING(order_id)
UNION ALL SELECT 'unknown products','Critical',count(*) FROM fact_items ANTI JOIN dim_products USING(product_id)
UNION ALL SELECT 'invalid purchase','Critical',count(*) FROM fact_orders WHERE date IS NULL OR buyer IS NULL OR state IS NULL OR gmv<=0
UNION ALL SELECT 'invalid item','Critical',count(*) FROM fact_items WHERE price<=0 OR price IS NULL OR freight<0 OR order_item_id IS NULL
UNION ALL SELECT 'order grain','Critical',abs(count(*)-(SELECT count(distinct order_id) FROM fact_items)) FROM fact_orders
UNION ALL SELECT 'line discrepancy cents','Critical',abs(sum(price)-(SELECT sum(gmv) FROM fact_orders))*100 FROM fact_items
UNION ALL SELECT 'mart discrepancy cents','Critical',abs(sum(gmv)-(SELECT sum(gmv) FROM study))*100 FROM daily
UNION ALL SELECT 'missing dates','Warning',count(*) FROM daily WHERE orders=0
UNION ALL SELECT 'unpriced orders','Warning',count(*) FROM raw_orders ANTI JOIN fact_items USING(order_id)
UNION ALL SELECT 'unmatched payments on baskets','Warning',count(*) FROM fact_orders WHERE paid IS NULL
UNION ALL SELECT 'unknown category baskets','Warning',count(*) FROM study WHERE category='Unknown'
UNION ALL SELECT 'category gaps','Warning',count(*) FROM category_gaps;
CREATE TABLE fanout AS
SELECT (SELECT sum(price) FROM fact_items SEMI JOIN tenders USING(order_id)) correct,sum(price) naive,count(*) joined_rows
FROM fact_items JOIN raw_order_payments USING(order_id);
CREATE TABLE profile AS SELECT (SELECT count(*) FROM raw_orders) raw_orders,(SELECT count(*) FROM fact_items) lines,
(SELECT min(ts) FROM fact_orders) first_ts,(SELECT max(ts) FROM fact_orders) last_ts,count(*) study_orders,count(distinct buyer) buyers,sum(gmv) gmv FROM study;
