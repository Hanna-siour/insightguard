CREATE TABLE dim_customers AS SELECT customer_id,customer_unique_id AS buyer,customer_state AS state FROM raw_customers;
CREATE TABLE dim_products AS
 SELECT product_id,coalesce(product_category_name_english,product_category_name,'Unknown') category
 FROM raw_products LEFT JOIN raw_translation USING(product_category_name);
CREATE TABLE fact_items AS
 SELECT order_id,order_item_id,product_id,seller_id,price::decimal(15,2) price,freight_value::decimal(15,2) freight
 FROM raw_order_items;
-- Aggregate tenders independently before joining baskets.
CREATE TABLE tenders AS SELECT order_id,count(*) splits,sum(payment_value::decimal(15,2)) paid
 FROM raw_order_payments GROUP BY 1;
CREATE TABLE fact_orders AS
WITH baskets AS (
 SELECT order_id, category,sum(price) subtotal,count(*) units
 FROM fact_items JOIN dim_products USING(product_id) GROUP BY 1,2
), attributed AS (
 SELECT order_id, category,sum(subtotal) OVER w gmv,sum(units) OVER w units
 FROM baskets WINDOW w AS (PARTITION BY order_id)
 QUALIFY row_number() OVER(PARTITION BY order_id ORDER BY subtotal DESC,category)=1
), purchases AS (
 SELECT order_purchase_timestamp::timestamp ts,order_id,buyer,state,category,gmv,units,paid,splits,order_status
 FROM raw_orders JOIN attributed USING(order_id) JOIN dim_customers USING(customer_id)
 LEFT JOIN tenders USING(order_id)
)
SELECT ts::date AS date,*,CASE WHEN row_number() OVER(PARTITION BY buyer ORDER BY ts,order_id)=1 THEN 'New' ELSE 'Returning' END AS kind
FROM purchases;
CREATE TABLE dim_dates AS SELECT d::date AS date FROM generate_series(DATE '2017-01-01',DATE '2018-08-31',INTERVAL 1 DAY) t(d);
CREATE TABLE study AS SELECT * FROM fact_orders JOIN dim_dates USING(date);
