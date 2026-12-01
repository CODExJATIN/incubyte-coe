USE WAREHOUSE MY_FIRST_WH;

CREATE OR REPLACE SCHEMA COE.DAY08;

USE SCHEMA COE.DAY08;

CREATE OR REPLACE FILE FORMAT CSV_WITH_HEADER
    TYPE = CSV
    SKIP_HEADER = 1
    FIELD_DELIMITER = ','
    TIMESTAMP_FORMAT = 'YYYY-MM-DD HH24:MI:SS'
    DATE_FORMAT = 'YYYY-MM-DD';

CREATE OR REPLACE STAGE ORDERS_BLOB
 URL='azure://adfday8.blob.core.windows.net/orders'
 CREDENTIALS= (AZURE_SAS_TOKEN='<SAS_TOKEN>')
 FILE_FORMAT = CSV_WITH_HEADER;

LIST @ORDERS_BLOB;

CREATE TABLE ORDERS(
  order_id INT PRIMARY KEY,
  customer VARCHAR(100),
  order_date DATE,
  amount NUMBER(10,2),
  updated_at TIMESTAMP_NTZ
);

CREATE OR REPLACE TABLE ORDERS_STAGE LIKE ORDERS;

COPY INTO ORDERS FROM @ORDERS_BLOB FILES=('orders_batch1.csv');

SELECT * FROM ORDERS;

COPY INTO ORDERS_STAGE FROM @ORDERS_BLOB FILES=('orders_batch2.csv');

SELECT * FROM ORDERS ORDER BY order_id;
SELECT * FROM ORDERS_STAGE ORDER BY order_id;

MERGE INTO ORDERS t
USING ORDERS_STAGE s
    ON t.order_id = s.order_id
WHEN MATCHED AND (
       t.customer   IS DISTINCT FROM s.customer
    OR t.order_date IS DISTINCT FROM s.order_date
    OR t.amount     IS DISTINCT FROM s.amount
    OR t.updated_at IS DISTINCT FROM s.updated_at
) THEN UPDATE SET
    customer   = s.customer,
    order_date = s.order_date,
    amount     = s.amount,
    updated_at = s.updated_at
WHEN NOT MATCHED THEN INSERT
    (order_id, customer, order_date, amount, updated_at)
VALUES
    (s.order_id, s.customer, s.order_date, s.amount, s.updated_at);

SELECT * FROM ORDERS ORDER BY order_id;

CREATE OR REPLACE TABLE ORDERS_BEFORE CLONE ORDERS;

MERGE INTO ORDERS t
USING ORDERS_STAGE s
    ON t.order_id = s.order_id
WHEN MATCHED AND (
       t.customer   IS DISTINCT FROM s.customer
    OR t.order_date IS DISTINCT FROM s.order_date
    OR t.amount     IS DISTINCT FROM s.amount
    OR t.updated_at IS DISTINCT FROM s.updated_at
) THEN UPDATE SET
    customer   = s.customer,
    order_date = s.order_date,
    amount     = s.amount,
    updated_at = s.updated_at
WHEN NOT MATCHED THEN INSERT
    (order_id, customer, order_date, amount, updated_at)
VALUES
    (s.order_id, s.customer, s.order_date, s.amount, s.updated_at);

SELECT 'only_in_after' AS diff, * FROM (SELECT * FROM ORDERS MINUS SELECT * FROM ORDERS_BEFORE)
UNION ALL
SELECT 'only_in_before', * FROM (SELECT * FROM ORDERS_BEFORE MINUS SELECT * FROM ORDERS);

SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT order_id) AS distinct_orders
FROM ORDERS;

SELECT query_id, start_time, rows_inserted, rows_updated, query_text
FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY())
WHERE query_text ILIKE 'MERGE INTO ORDERS%'
ORDER BY start_time;

SELECT
    COALESCE(n.order_id, o.order_id) AS order_id,
    o.amount     AS amount_before,
    n.amount     AS amount_now,
    o.updated_at AS updated_before,
    n.updated_at AS updated_now,
    CASE
        WHEN o.order_id IS NULL THEN 'inserted'
        WHEN n.order_id IS NULL THEN 'deleted'
        WHEN o.amount IS DISTINCT FROM n.amount
          OR o.updated_at IS DISTINCT FROM n.updated_at THEN 'changed'
        ELSE 'same'
    END AS status
FROM ORDERS n
FULL OUTER JOIN ORDERS BEFORE (STATEMENT => '<first_merge_query_id>') o
    ON n.order_id = o.order_id
ORDER BY order_id;

TRUNCATE TABLE ORDERS_STAGE;
COPY INTO ORDERS_STAGE FROM @ORDERS_BLOB FILES=('orders_batch_late.csv');

SELECT * FROM ORDERS_STAGE ORDER BY order_id;

MERGE INTO ORDERS t
USING ORDERS_STAGE s
    ON t.order_id = s.order_id
WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET
    customer   = s.customer,
    order_date = s.order_date,
    amount     = s.amount,
    updated_at = s.updated_at
WHEN NOT MATCHED THEN INSERT
    (order_id, customer, order_date, amount, updated_at)
VALUES
    (s.order_id, s.customer, s.order_date, s.amount, s.updated_at);

SELECT * FROM ORDERS ORDER BY order_id;
