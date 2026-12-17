-- Final retrospective measures, kept out of detector features.
CREATE TABLE buyer_value AS
WITH history AS (
 SELECT buyer, date, gmv, LEAD(date) OVER(PARTITION BY buyer ORDER BY ts, order_id) next_purchase
 FROM fact_orders WHERE date <= DATE '2018-07-31'
), summary AS (
 SELECT buyer, DATE '2018-07-31'-max(date) recency_days, count(*) frequency,
 sum(gmv) monetary,avg(next_purchase-date) mean_gap
 FROM history GROUP BY buyer
)
SELECT *,ntile(5) OVER(ORDER BY monetary DESC,buyer) spend_quintile FROM summary;
CREATE TABLE concentration AS
SELECT spend_quintile, count(*) buyers, countif(frequency>1)/count(*) repeat_buyer_rate,
 median(recency_days) median_recency, sum(monetary) gmv,sum(monetary)/sum(sum(monetary)) OVER() share
FROM buyer_value GROUP BY 1;
