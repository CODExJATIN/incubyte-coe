# Day 7 Notes - Semi-Structured Data in Snowflake

## Loading JSON from Blob Storage

`day7.sql`: uploaded `orders.json` (8 nested orders) to my `csvfiles` container from Day 5, made a SAS token on the container (Read + List only) and created an external stage on it with `URL = 'azure://...'` and `AZURE_SAS_TOKEN`. Then `COPY INTO RAW_ORDERS`, a table with one `VARIANT` column.

Two things I got wrong first:
- put the full SAS URL in `URL`. The URL is only the container (`azure://<account>.blob.core.windows.net/<container>`), the token goes separately in `CREDENTIALS`
- the token is a secret, so it's not in the repo, `day7.sql` has `<SAS_TOKEN>` there

`STRIP_OUTER_ARRAY = TRUE` in the file format is needed because the file is one big `[...]` array. Without it the whole file loads as 1 row instead of 8.

## VARIANT

VARIANT holds any JSON value as it is, so orders with different keys all load and nothing fails. You fix the shape later when reading it, and the raw data stays untouched in `RAW_ORDERS`, so if a query is wrong I just rerun it, no reload.

## Querying nested fields

- `V:order_id` for a top level key, `V:customer.name` to go inside an object, `V:items[0]` for an array element. Bracket notation `V['customer']['name']` is the same thing
- what comes out is still VARIANT (`"Asha"` with quotes), so cast it: `::STRING`, `::INT`
- a missing key gives NULL, not an error. Same as `.get()` in Python, but it also means a typo gives NULL silently
- my mistake: `V:"customer.name"` gave NULL for everyone. In quotes the dot is part of the key name, so it looked for a key called `customer.name`. Has to be `V:customer.name` or `V:"customer"."name"`

## FLATTEN

`LATERAL FLATTEN(INPUT => r.V:items) i` gives one row per item and keeps the parent row, so `r.V:order_id` goes on every line. Fields come from `i.value:sku`, position from `i.index`.

- addons are an array inside each item, so a second FLATTEN on `i.value:addons`
- tags are plain strings, so it's `t.value::STRING` with no `:field`
- orders with empty or missing `items` get dropped by FLATTEN, which is right for order lines (they are still in ORDERS). `OUTER => TRUE` keeps them as NULL rows, like a left join

Tables: ORDERS 8, ORDER_LINES 10, ORDER_ADDONS 3, ORDER_TAGS 8. Addons are their own table, if I put them in ORDER_LINES the item would repeat and `SUM(qty)` would double count.

## Drift in my file and how I handled it

| In the JSON | Handling |
|---|---|
| order 106 has `Customer` with capital C | keys are case sensitive, so `COALESCE(V:customer, V:Customer)` |
| `qty: "two"` in order 103 | `TRY_CAST(... AS INT)` gives NULL instead of failing the query |
| `price: "499.00"` as text | `TRY_CAST` to `NUMBER(10,2)`, works for both number and text |
| `items: []` (102) and no `items` (108) | no order lines for them |
| `discount: null` vs no `discount` key | both NULL after `::INT` |

Null vs missing: before the cast they are different. A JSON null is a VARIANT null (`IS_NULL_VALUE` is true, `IS NULL` is false!), a missing key is SQL NULL. My discount check: 3 have a value, 2 sent null (101, 107), 3 missing (102, 106, 108). After `::INT` both become NULL. Whether NULL discount means 0 is a business decision, `AVG` just skips them.

Not handled yet: `placed_at` is still text (104 has a different format), and no dedup on order_id like Day 4 had.

## Snowflake vs Day 4 Python

Ran my Day 4 `split_order` on the same file and compared with `MINUS` both ways:
- orders: all 8 match except 106, Snowflake has Arjun, Python has None because it only reads lowercase `customer`
- order lines: 9 of 10 match, only 103/C2 differs, qty NULL in Snowflake vs `"two"` in Python

Also the full Day 4 loader crashes on this file: DuckDB can't put `"two"` into an INTEGER column. So Snowflake was more forgiving here, but TRY_CAST also hides the bad value silently, I should count the NULLs it makes.

## Time Travel

Snowflake keeps old versions of a table for the retention period (1 day by default on Standard). You can query the table as it was with `AT (OFFSET => -60)` or `BEFORE (STATEMENT => '<query id>')` and put it back with `INSERT OVERWRITE` or a `CLONE`. `UNDROP TABLE` brings back a dropped table. So a bad load or a wrong update can be undone without a backup.

Exercise (wrong update + restore) still to do.

## AI

I wrote and ran all the queries by hand in Snowflake, and used Claude in chat alongside to explain FLATTEN and compare its version of the queries with mine. My first ORDERS query missed order 106 because of the capital `Customer`, and that only showed up when checking the JSON structure. Checked joins and row counts against the JSON by hand: 10 items, 3 addons, 8 tags, and orders 102 and 108 having no lines. All matched.

## Reflection: when would I flatten in Python and when in Snowflake

Python when the data is small or the cleaning rules are complicated and I want unit tests around them, like Day 4. Snowflake when the data is big or already sitting in the warehouse, so I don't have to pull it out and push it back, and FLATTEN is enough for simple reshaping. Keeping the raw JSON in VARIANT and flattening in SQL also means I can fix a rule and rerun without reloading the file.
