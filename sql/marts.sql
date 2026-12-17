CREATE TABLE daily AS
WITH totals AS (
 SELECT date,coalesce(sum(gmv),0) gmv,count(order_id) orders,count(distinct buyer) buyers,
 avg(gmv) aov,countif(kind='New') new_buyers,countif(category='Unknown') unknowns,
 countif(order_status='canceled')/count(order_id) canceled_share
 FROM dim_dates LEFT JOIN study USING(date) GROUP BY 1
), signals AS (
 SELECT *,lag(gmv,7) OVER(ORDER BY date) week_ago,avg(orders) OVER w typical,avg(unknowns/orders) OVER w missing_base
 FROM totals WINDOW w AS (ORDER BY date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING)
)
SELECT *,CASE WHEN orders=0 OR date>DATE '2018-08-28' THEN 'Critical'
 WHEN orders<typical*0.35 OR orders>typical*3 OR unknowns/orders>missing_base+0.10 THEN 'Warning'
 ELSE 'OK' END quality FROM signals ORDER BY date;
-- Cohort size is fixed at first observed order. Omit partial August.
CREATE TABLE cohorts AS
WITH active AS (
 SELECT DISTINCT buyer,date_trunc('month',date) AS m FROM fact_orders WHERE date<'2018-08-01'
), membership AS (
 SELECT *,min(m) OVER(PARTITION BY buyer) cohort FROM active
), counts AS (
 SELECT cohort,date_diff('month',cohort,m) age_month,count(*) buyers FROM membership GROUP BY 1,2
)
SELECT *,buyers/first_value(buyers) OVER(PARTITION BY cohort ORDER BY age_month) retention FROM counts ORDER BY 1,2;
CREATE TABLE segments AS SELECT date,state,kind,category,sum(gmv) gmv,count(*) orders FROM study GROUP BY ALL;
CREATE TABLE seller_rank AS
WITH sales AS (SELECT date_trunc('month',date) AS m,seller_id,sum(price) sales FROM study JOIN fact_items USING(order_id) GROUP BY 1,2)
SELECT *,dense_rank() OVER(PARTITION BY m ORDER BY sales DESC) position_in_month,sales/sum(sales) OVER(PARTITION BY m) share FROM sales;
CREATE TABLE category_gaps AS
WITH series AS (
 SELECT date,category,count(order_id) n FROM dim_dates CROSS JOIN (SELECT DISTINCT category FROM study)
 LEFT JOIN study USING(date,category) GROUP BY 1,2
)
SELECT *,avg(n) OVER(PARTITION BY category ORDER BY date ROWS BETWEEN 14 PRECEDING AND 1 PRECEDING) prior
FROM series QUALIFY prior>=5 AND n=0;
CREATE TABLE weekday_profile AS SELECT isodow(date) weekday,avg(orders) mean_orders,median(gmv) median_gmv FROM daily WHERE quality!='Critical' GROUP BY 1 ORDER BY 1;
CREATE TABLE weekly AS SELECT date_trunc('week',date) week_start,sum(orders) orders,sum(gmv) gmv,count(*) days_seen FROM daily GROUP BY 1 ORDER BY 1;
