# Day 6 Notes - Snowflake Fundamentals

## Architecture

Snowflake keeps storage and compute separate. The data sits in storage and you pay a small amount for that. Queries run on a **virtual warehouse**, which is just compute, and it only costs credits while it is running. So you can have one copy of the data and many warehouses on it, and an idle warehouse costs nothing if it is suspended.

- Warehouse sizes go X-Small, Small, Medium... each size up is roughly double the speed and double the credits per hour. X-Small is enough for this
- **Auto-suspend** turns the warehouse off after N seconds idle, **auto-resume** turns it back on when a query comes. My `MY_FIRST_WH` is X-Small with auto-suspend 60s

One thing I got wrong: I ran `CREATE WAREHOUSE IF NOT EXISTS COMPUTE_WH ... AUTO_SUSPEND = 60` but COMPUTE_WH already existed from the trial, so nothing changed and it stayed on 300s. `IF NOT EXISTS` never changes an existing object, you need `ALTER WAREHOUSE` for that. Fixed it with `ALTER WAREHOUSE COMPUTE_WH SET AUTO_SUSPEND = 60;`, now both my warehouses suspend after 60s.

## Loading with a stage and COPY INTO

`load_orders.sql`: created a file format and an internal stage, uploaded my Day 3 clean CSV (`clean_orders.csv`) into the stage from the stage page in Snowsight (Upload Files), then `COPY INTO` the table.

Result: 4 rows, 4 distinct ids, 0 missing dates, same as the DuckDB check on Day 3. The order with an empty customer came in as NULL, because Snowflake treats an empty CSV field as NULL by default (DuckDB did the same).

COPY INTO also remembers which files it already loaded, so running it again on the same file loads 0 rows instead of duplicating.

## Day 2 queries in Snowflake vs DuckDB

All results matched DuckDB. Syntax differences I hit:

| DuckDB | Snowflake |
|---|---|
| `ANTI JOIN` / `SEMI JOIN` | not there, use `NOT EXISTS` / `EXISTS` |
| `count(*) FILTER (WHERE ...)` | not there, use `COUNT_IF(...)` or `SUM(IFF(...))` |
| `WINDOW w AS (...)` | syntax error, write the full `OVER (...)` every time |
| `CREATE TABLE AS SELECT * FROM (VALUES ...)` | I used `CREATE TABLE` + `INSERT` to set the types myself |

Same in both: `QUALIFY`, `GROUP BY ALL`, `JOIN ... USING`, `UNION ALL BY NAME`.

Set operators on the newsletter tables: UNION 5, UNION ALL 7, INTERSECT 1, EXCEPT 2, same as DuckDB.

Mistakes I made while rewriting: joined `customer_id` to `order_id` (0 rows and no error), and used `COUNT(amount)` when I wanted `SUM`.

### The rewritten queries in Snowflake

Joins on `CUSTOMER` and `ORDERS`: inner, left, full outer, the anti join as `LEFT JOIN ... WHERE O.ORDER_ID IS NULL` and as `NOT EXISTS`, the semi join as `EXISTS`, delivered revenue by city, and `COUNT_IF` / `SUM(IFF(...))` instead of `FILTER`.

![Joins, part 1](screenshots/joins-1.png)

![Joins, part 2 and the SALES table](screenshots/joins-2-and-sales-table.png)

Window functions on `SALES` (city, month, revenue): city total and percent of city, `ROW_NUMBER` / `RANK` / `DENSE_RANK` for Pune, running total, `LAG` for the change from last month, a 3 month moving average with `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`, and the best month per city with `QUALIFY`.

![Window functions, part 1](screenshots/window-functions-1.png)

![Window functions, part 2](screenshots/window-functions-2.png)

## Query history

- my Day 2 queries ran on `COMPUTE_WH`, the load on `MY_FIRST_WH`, all X-Small
- most queries took under 1 second, and for these tiny tables most of that time was **compiling** not running, e.g. 657 ms compile vs 195 ms execution for the city total query
- the slowest ones were an information schema query (7.3 s) and a query on the TPCH_SF100 sample table
- the first query after the warehouse was suspended took longer because it had to resume first

## Reflection: what would I check first when a query is slow or expensive

First the query history: is the time going into compiling, queueing or actually running, and which warehouse ran it. If it is queued, the warehouse is busy. If it's running long, check how much data it scanned, maybe it's reading the whole table when it only needs a few rows, or a join is blowing up the row count. For cost, check the warehouse size and auto-suspend, a bigger warehouse or one that never suspends burns credits even when the query is fine.
