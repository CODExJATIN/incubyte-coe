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

To do: target table with batch 1, staging table with `orders_batch2.csv` (1001 duplicate, 1002 changed 99.50 → 149.50, 1006 new), MERGE on `order_id`, run it twice and prove the result didn't change. Expected: 6 rows, 1002 = 149.50.

## Schedule trigger and late files

To do: add a schedule trigger, publish it, see a run in Monitor, then deactivate it.

Late file: `orders_batch_late.csv` has an older version of 1002 (`updated_at` 2025-01-14) plus new order 1007. My batch 2 MERGE would have put 1002 back to the old 120.00, because it updates on any difference. Changed the matched condition to `s.updated_at > t.updated_at`, so only a newer row can update. Result: 1 inserted, 0 updated, 7 rows, 1002 stays 149.50 and 1007 added. This one condition also skips exact duplicates, and it only works if the source has a trustworthy `updated_at`.

## Cleanup before committing `day8.sql`

- the SAS token in the stage `CREDENTIALS` is replaced with `<SAS_TOKEN>`, same as Day 7
- the first MERGE's query id in the Time Travel query is replaced with `<first_merge_query_id>`, it changes every run, get it from the `QUERY_HISTORY` query just above it
- the second MERGE is in the file right after `CREATE ... CLONE`, so the `MINUS` check actually compares before and after a rerun

## Reflection: what would break if my load was not idempotent

To do.
