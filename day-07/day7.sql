USE WAREHOUSE MY_FIRST_WH;
CREATE SCHEMA IF NOT EXISTS COE.DAY07;
USE SCHEMA COE.DAY07;

CREATE OR REPLACE FILE FORMAT JSON_ARRAY
    TYPE = JSON
    STRIP_OUTER_ARRAY = TRUE;

CREATE OR REPLACE STAGE ORDERS_BLOB
    URL = 'azure://sampledatacraft.blob.core.windows.net/csvfiles'
    CREDENTIALS = (AZURE_SAS_TOKEN = '<SAS_TOKEN>')
    FILE_FORMAT = JSON_ARRAY;

LIST @ORDERS_BLOB;

CREATE OR REPLACE TABLE RAW_ORDERS (V VARIANT);

COPY INTO RAW_ORDERS FROM @ORDERS_BLOB FILES = ('orders.json');

SELECT COUNT(*) AS ROWS_LOADED FROM RAW_ORDERS;

SELECT * FROM RAW_ORDERS;

SELECT V:order_id ::STRING, V:customer.name ::STRING FROM RAW_ORDERS;

SELECT V:order_id ::STRING AS order_id,
V:customer.name ::STRING AS name,
V:customer.city ::STRING AS city,
V:customer.tier ::STRING AS tier
FROM RAW_ORDERS;

CREATE OR REPLACE TABLE ORDERS AS
SELECT
V:order_id ::STRING AS order_id,
V:customer.name ::STRING AS name,
V:customer.city ::STRING AS city,
V:customer.tier ::STRING AS tier
FROM RAW_ORDERS;

SELECT * FROM ORDERS;

SELECT V:order_id::INT AS order_id,
       COALESCE(V:customer, V:Customer):name::STRING AS name
FROM RAW_ORDERS;

SELECT r.V:order_id::INT              AS order_id,
       i.index                        AS line_no,
       i.value:sku::STRING            AS sku,
       i.value:name::STRING           AS product,
       TRY_CAST(i.value:qty::STRING AS INT)            AS qty,
       TRY_CAST(i.value:price::STRING AS NUMBER(10,2)) AS price
FROM RAW_ORDERS r,
     LATERAL FLATTEN(INPUT => r.V:items) i;

SELECT r.V:order_id::INT      AS order_id,
       i.value:sku::STRING    AS sku,
       a.value:code::STRING   AS addon_code,
       a.value:price::INT     AS addon_price
FROM RAW_ORDERS r,
     LATERAL FLATTEN(INPUT => r.V:items) i,
     LATERAL FLATTEN(INPUT => i.value:addons) a;

SELECT r.V:order_id::INT AS order_id,
       t.value::STRING   AS tag
FROM RAW_ORDERS r,
     LATERAL FLATTEN(INPUT => r.V:tags) t;


CREATE OR REPLACE TABLE ORDERS AS
SELECT V:order_id::INT                                AS order_id,
       V:placed_at::STRING                            AS placed_at,
       V:status::STRING                               AS status,
       V:discount::INT                                AS discount,
       COALESCE(V:customer, V:Customer):id::STRING    AS customer_id,
       COALESCE(V:customer, V:Customer):name::STRING  AS name,
       COALESCE(V:customer, V:Customer):city::STRING  AS city,
       COALESCE(V:customer, V:Customer):tier::STRING  AS tier
FROM RAW_ORDERS;

SELECT * FROM ORDERS ORDER BY order_id;

CREATE OR REPLACE TABLE ORDER_LINES AS
SELECT r.V:order_id::INT                                AS order_id,
       i.index                                          AS line_no,
       i.value:sku::STRING                              AS sku,
       i.value:name::STRING                             AS product,
       TRY_CAST(i.value:qty::STRING AS INT)             AS qty,
       TRY_CAST(i.value:price::STRING AS NUMBER(10,2))  AS price
FROM RAW_ORDERS r,
     LATERAL FLATTEN(INPUT => r.V:items) i;


SELECT * FROM ORDER_LINES ORDER BY order_id, line_no;

CREATE OR REPLACE TABLE ORDER_ADDONS AS
SELECT r.V:order_id::INT     AS order_id,
       i.index               AS line_no,
       a.value:code::STRING  AS addon_code,
       a.value:price::INT    AS addon_price
FROM RAW_ORDERS r,
     LATERAL FLATTEN(INPUT => r.V:items) i,
     LATERAL FLATTEN(INPUT => i.value:addons) a;

SELECT * FROM ORDER_ADDONS;

CREATE OR REPLACE TABLE ORDER_TAGS AS
SELECT r.V:order_id::INT AS order_id,
       t.value::STRING   AS tag
FROM RAW_ORDERS r,
     LATERAL FLATTEN(INPUT => r.V:tags) t;

SELECT * FROM ORDER_TAGS;

SELECT (SELECT COUNT(*) FROM ORDERS)       AS orders,
       (SELECT COUNT(*) FROM ORDER_LINES)  AS lines,
       (SELECT COUNT(*) FROM ORDER_ADDONS) AS addons,
       (SELECT COUNT(*) FROM ORDER_TAGS)   AS tags;

SELECT V:order_id::INT AS order_id,
       V:discount::INT AS discount,
       CASE
         WHEN V:discount IS NULL           THEN 'missing'
         WHEN IS_NULL_VALUE(V:discount)    THEN 'sent null'
         ELSE 'has value'
       END AS discount_state
FROM RAW_ORDERS;

SELECT * FROM ORDERS;

UPDATE ORDERS SET status = 'delivered';

SELECT * FROM ORDERS AT(OFFSET => -60*10);

UPDATE ORDERS AS target
SET target.status = source.status
FROM ORDERS AT(OFFSET => -60*10) AS source
WHERE target.ORDER_ID = source.ORDER_ID;

SELECT * FROM ORDERS;
