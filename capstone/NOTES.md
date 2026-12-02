# Capstone - Orders from Blob to Snowflake

**Business question:** how much revenue did we make each day, counting late status changes and leaving out cancelled orders?

## Pipeline

```
 orders_batch1.json ─┐
 orders_batch2.json ─┴─► Azure Blob ──► stage CAPSTONE_BLOB ──► COPY INTO RAW_ORDERS (FILE_NAME, V VARIANT)
   (adfday8/capstone)                                                    │
                                                                         ▼  LATERAL FLATTEN, one file at a time
                                                       ORDERS (MERGE on ORDER_ID)  +  ORDER_LINES (replaced per changed order)
                                                                         │
                                                                         ▼
                                                       DAILY_REVENUE (revenue per day, no cancelled orders)
```

| File | What it is |
|---|---|
| `orders_batch1.json` | 6 orders, 8 lines, 20–22 Nov |
| `orders_batch2.json` | 2002 resent unchanged, 2003 now cancelled, 2005 now delivered, new 2007 and 2008 |
| `capstone.sql` | the Snowflake script I ran, top to bottom (SAS token replaced with `<SAS_TOKEN>`) |
| `capstone_contract.py` | contract check on the JSON before anything loads |
| `capstone_loader.py` | the same load in Python + DuckDB, so CI can test the logic |
| `test_capstone_*.py` | contract, load, merge, revenue, rerun and data tests |

## Landing and raw load

![blob](screenshots/1-blob-landed.png)

![stage list](screenshots/2-stage-list.png)

- File format `JSON_ARRAY` with `STRIP_OUTER_ARRAY = TRUE`, so each order becomes one row.
- `RAW_ORDERS` keeps the whole order as `VARIANT` plus `METADATA$FILENAME`. The file name lets me process one batch at a time, and the raw JSON stays untouched if I need to rebuild.
- Running `COPY` for batch 2 a second time loaded **0 rows**: Snowflake remembers which files it already loaded (64 days of load metadata).

![raw count by file](screenshots/3-raw-count-by-file.png)

## Flatten and MERGE

For each batch file, in this order:

1. `CHANGED_ORDERS` = orders in the file that are new, or whose `updated_at` is newer than what `ORDERS` has.
2. Delete `ORDER_LINES` of those orders, insert their lines again with `LATERAL FLATTEN(V:items)`.
3. `MERGE INTO ORDERS ... WHEN MATCHED AND s.UPDATED_AT > o.UPDATED_AT THEN UPDATE ... WHEN NOT MATCHED THEN INSERT`.
4. Rebuild `DAILY_REVENUE`.

Design choices:

- **Key = `ORDER_ID`, version = `UPDATED_AT`.** An older or equal copy of an order never overwrites a newer one, so a resent or late file is harmless.
- **Lines are replaced, not merged.** An order's lines have no id of their own. If upstream removes an item, a merge on `(order_id, sku)` would keep the old one forever. Replacing all lines of a changed order is simpler and always right.
- **One file at a time.** If both batches went into one MERGE, order 2003 would match two source rows and Snowflake would update it nondeterministically.

Batch 2 changed exactly the orders it should:

![changed orders batch 2](screenshots/5-changed-orders-batch2.png)

## The answer

| Day | After batch 1 | After batch 2 | Why it moved |
|---|---|---|---|
| 20 Nov | 5298 | 5298 | 2002 resent unchanged |
| 21 Nov | 14748 | **1749** | 2003 (12999) cancelled |
| 22 Nov | 4398 | 4398 | 2005 delivered, same money |
| 23 Nov | – | **4947** | new 2007 + 2008 |

![revenue after batch 1](screenshots/4-daily-revenue-after-batch1.png)

![revenue after batch 2](screenshots/6-daily-revenue-after-batch2.png)

## Proof that a rerun changes nothing

1. `CLONE` the three tables to `*_BEFORE`.
2. Run the whole batch 2 block again.
3. `MINUS` both ways between each table and its clone.

All three came back **0**. `COPY` skips the file (layer 1), and the `UPDATED_AT >` condition skips every order (layer 2), so even if someone loads the raw row twice, the tables don't change.

![rerun diff zero](screenshots/7-rerun-diff-zero.png)

## Timezone trap

Order 2004 was placed `2026-11-21T18:45:00Z`, which is **00:15 on 22 Nov in India**.

- `PLACED_AT` is `TIMESTAMP_TZ`, so it keeps the `Z` from the file and `::DATE` gives the UTC day, 21 Nov.
- If it were `TIMESTAMP_LTZ`, the date would follow the session timezone. In an IST session, 2004 moves to 22 Nov and the same query gives a different answer to different people.
- Locally DuckDB showed exactly this: a plain cast in IST lost 21 Nov. The fix is `timezone('UTC', placed_at)`, and the test pins the session to `Asia/Kolkata` so it fails if anyone removes it.

Decision: revenue days are **UTC days**. If the business wants IST days, it is a one-line change, but it must be one rule for everyone.

## Tests and CI

| Layer | What it checks |
|---|---|
| Contract | `order_id` whole number above 0, both timestamps ISO **with a timezone**, status in `placed / shipped / delivered / cancelled`, every line an object with a non-blank `sku`, whole `qty` above 0, `price` 0 or more. Both real batch files pass. |
| Load | batch 1 gives 6 orders / 8 lines, batch 2 gives 8 / 11 with 2003 cancelled and 2005 delivered |
| Revenue | the 4 numbers above, in an IST session |
| Rerun | batch 2 again, or batch 1 arriving late, changes 0 rows in all 3 tables |
| Bad file | `qty: "two"` raises `order 2010: line 1 qty` and loads **nothing**, not even the valid order in the same file |
| Data checks | no null keys, no repeated `order_id`, only accepted statuses, no line without an order, no repeated `(order_id, sku)`, no `qty < 1`, one row per day in `DAILY_REVENUE` |

I checked the rerun test catches the bug it is for: removing the `updated_at >` condition makes it fail.

CI (`.github/workflows/tests.yml`) runs all of these on every PR, and `master` is protected so a red run blocks the merge.

**Gap:** CI tests the logic in DuckDB, not Snowflake itself. CI has no Snowflake account, so `capstone.sql` is proved by the screenshots above, not by CI. Next step would be a Snowflake test user and the same checks run as SQL after each load.

## Using Claude Code

I wrote the pipeline myself, the Python with TDD and the Snowflake SQL. Wherever I got stuck, I asked Claude Code what was wrong in my code, and it pointed out the problem and suggested a fix. I checked every fix with a test or a number I had worked out by hand before keeping it.

Accepted:

- My rerun test fetched timestamps into Python and crashed asking for an extra library. Its fix was to compare the tables in SQL with `EXCEPT ALL`: no extra dependency, and it checks every column.
- My revenue query used a plain date cast, and my IST test put order 2004 on the wrong day. Its fix was `timezone('UTC', ...)`.
- My first rerun proof had the `CLONE` right before the `MINUS`. It pointed out the diff is 0 by default there, so I added the batch 2 rerun between them.

Rejected:

- Merging order lines on `(order_id, sku)`. I kept replacing a changed order's lines instead, because a removed item would otherwise never leave the table.
- Loading both batch files in one MERGE. I kept one file at a time, so the MERGE never sees the same order twice.

Lesson: asking AI "what's wrong here" is fast, but the fix only stays if a test, a hand-worked number or a diff of 0 agrees.
