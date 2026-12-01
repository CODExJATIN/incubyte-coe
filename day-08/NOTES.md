# Day 8 Notes - Azure Data Factory & Repeatable Loads

## What Data Factory is for

Data Factory moves data from one place to another and runs that on a schedule. It doesn't store data itself, it just orchestrates: read from a source, write to a sink, and decide when and in what order that happens.

## Building blocks

- **Linked service**: the connection details (like a connection string), e.g. one for my Blob Storage account and one for Azure SQL
- **Dataset**: points at the actual data through a linked service, e.g. a CSV file in a container or a table in the database
- **Activity**: one step, e.g. Copy (source dataset to sink dataset)
- **Pipeline**: a group of activities that run together
- **Trigger**: decides when a pipeline runs (schedule, tumbling window, storage event)
- **Integration runtime**: the compute that actually runs the copy. The default Azure IR runs on Microsoft's machines, not mine

## Copy pipeline: Blob Storage to Azure SQL

Copied `orders_batch1.csv` (5 orders, `order_id` as business key) from my Blob container into a table in the `adfday8` database on `new-adf-server`. Activity name `Copy_qpc`. Ended with 5 rows.

Two errors on the way:

**1. `SqlFailedToConnect`, client IP `52.140.104.230` not allowed**
That IP wasn't mine, it was the Azure Integration Runtime. Azure SQL's firewall blocks everything by default. Fixed with SQL server → Networking → "Allow Azure services and resources to access this server". Adding that one IP wouldn't last, the Azure IR uses a pool of IPs. This setting lets in any Azure tenant, so in production you'd use a managed VNet IR with a private endpoint or a self-hosted IR instead.

**2. `SqlBulkCopyInvalidColumnLength` (error 4815)**
I created the table columns as `VARCHAR` with no length, and in SQL Server that means `VARCHAR(1)`, so `Asha` didn't fit. Fixed with `ALTER COLUMN` to proper types (`VARCHAR(100)`, `DATE`, `DECIMAL(10,2)`, `DATETIME2`). The error doesn't tell you which column, so checking `INFORMATION_SCHEMA.COLUMNS` helps.

## Idempotency

A load is idempotent if running it once or five times gives the same table: no duplicates and no lost rows.

What happened when I reran the same copy:

| Setup | Rerun result |
|---|---|
| Write behavior Insert, no primary key | (not tried) would append the rows again, so duplicates |
| Write behavior Insert, primary key on `order_id` | pipeline fails with a primary key violation, table stays at 5 |
| Write behavior **Upsert**, key column `order_id` | rerun succeeds, still 5 rows |

The primary key protects the data but the load still can't be rerun, so it's not idempotent either. Upsert is a MERGE on the business key that Data Factory does for me. Another option is a pre-copy script that truncates the table first, but that only works if every file has the full data, not just changes.

## MERGE in Snowflake

`day8.sql`: new stage on the `orders` container of the `adfday8` storage account with a CSV file format (`SKIP_HEADER = 1`, date and timestamp formats matching the files). `ORDERS` loaded from batch 1 (5 rows), `ORDERS_STAGE` from `orders_batch2.csv` (1001 duplicate, 1002 changed 99.50 → 149.50, 1006 new).

My first MERGE had `;` after every clause, so Snowflake ended the statement after `ON`. It also had `INSERT INTO ORDERS VALUES (SELECT * FROM ORDERS_STAGE)`, but inside a MERGE the insert has no `INTO` and no `SELECT`, it's `INSERT (cols) VALUES (s.cols)` for the current source row. And I only compared and updated `amount`, so 1002 would have kept its old `updated_at`.

Fixed version: matched only when some column `IS DISTINCT FROM` the source (`!=` gives NULL if either side is NULL, so a change from NULL would never update), then update every column except the key. First run: 1 inserted, 1 updated, 6 rows, 1002 = 149.50.

Proving the rerun changed nothing:
- `CREATE TABLE ORDERS_BEFORE CLONE ORDERS` before the second run, then `MINUS` both ways after it: 0 rows
- `COUNT(*)` vs `COUNT(DISTINCT order_id)`: 6 and 6
- Time Travel: `ORDERS BEFORE (STATEMENT => '<query id>')` full outer joined to `ORDERS`, every row `same`. Got the query id from `INFORMATION_SCHEMA.QUERY_HISTORY()`

Snowflake doesn't enforce `PRIMARY KEY` (only `NOT NULL`). In Azure SQL the primary key made the rerun fail, in Snowflake a plain insert of 1001 again would just succeed and duplicate it. So here the MERGE is the only thing stopping duplicates.

## Schedule trigger and late files

Added a schedule trigger (`trigger1`) on the copy pipeline and published it, a trigger does nothing until it's published. It fired at 4:40 PM, Succeeded, 1 pipeline run. Azure SQL still had 5 rows after it, 1002 still 99.50 (only batch 1 goes through Data Factory), because the sink is on Upsert. Deactivate it after testing or it keeps firing and costs money.

If the trigger fires before the file lands, a copy pointing at a fixed file name either fails with path not found or reloads the old file if it's still there. Options: retry count and interval on the Copy activity, a Get Metadata + If Condition to check the file exists first, or a Storage event trigger so it runs when the file arrives instead of at a fixed time. Because the load is idempotent, the run after the file arrives can just pick it up, rerunning is safe.

Late file: `orders_batch_late.csv` has an older version of 1002 (`updated_at` 2025-01-14) plus new order 1007. My batch 2 MERGE would have put 1002 back to the old 120.00, because it updates on any difference. Changed the matched condition to `s.updated_at > t.updated_at`, so only a newer row can update. Result: 1 inserted, 0 updated, 7 rows, 1002 stays 149.50 and 1007 added. This one condition also skips exact duplicates, and it only works if the source has a trustworthy `updated_at`.

## Cleanup before committing `day8.sql`

- the SAS token in the stage `CREDENTIALS` is replaced with `<SAS_TOKEN>`, same as Day 7
- the first MERGE's query id in the Time Travel query is replaced with `<first_merge_query_id>`, it changes every run, get it from the `QUERY_HISTORY` query just above it
- the second MERGE is in the file right after `CREATE ... CLONE`, so the `MINUS` check actually compares before and after a rerun

## AI

I wrote all the queries myself and ran them in Azure and Snowflake. When a query failed or the output didn't match what I expected, I gave my query to Claude (in chat), it pointed out what was wrong, and I fixed it and ran it again.

- **MERGE**: my first version had the right idea (join on `order_id`, update only on change, insert new) but wouldn't run. Claude pointed out the `;` after every clause, that the insert inside a MERGE is `INSERT (cols) VALUES (s.cols)` and not `INSERT INTO ... SELECT`, and that I was only comparing `amount`. I fixed those, and switched `!=` to `IS DISTINCT FROM` after it explained the NULL problem
- **Late file**: when my MERGE put 1002 back to 120.00, it suggested comparing `updated_at`, so I changed the matched condition to only update on a newer row
- **Errors**: it explained the two Data Factory errors (firewall IP, `VARCHAR` with no length) and the Snowflake `CUSTOMER_ID` load error
- **Test data**: it generated the three small batch CSVs

I checked every result against the expected counts myself.

## Reflection: what would break if my load was not idempotent

Any rerun would damage the data, and reruns happen all the time: a scheduled trigger fires again, someone clicks Debug, a failed pipeline gets retried, the same file is delivered twice. I saw what that looks like today:

- **Duplicates.** A plain Insert appends the same orders again. Revenue and order counts double, and nothing errors, so nobody notices until a report looks wrong. In Snowflake a primary key wouldn't catch it because it isn't enforced.
- **Broken runs.** With a primary key in Azure SQL the rerun failed instead. The data was safe, but the pipeline is red and someone has to clean up by hand before the next run, so scheduling and retries don't work anymore.
- **Lost changes.** Updating on any difference let the late file put 1002 back from 149.50 to the old 120.00. No duplicate and no error, just wrong data, which is the hardest one to spot.
- **No safe recovery.** If rerunning isn't safe, every failure needs someone to work out what already got loaded before trying again.

With a MERGE on the business key that only updates when the row is newer, rerunning the same file gives the same table, so retries, late files and schedules are safe by design.
