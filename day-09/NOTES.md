# Day 9 Notes - Testing Pipelines, Data Quality & CI

The tests for this day are on my Day 4 flattening code, so the code is in `day-04/`: `order_contract.py`, `data_checks.py` and their tests. This folder has the notes.

## Testing layers

```
 upstream JSON ──► [CONTRACT TEST] ──► flatten code ──► [DATA TESTS] ──► orders / order_lines
                    is the input         [UNIT TESTS]      is the output
                    what we agreed?      does my code      table right?
                                         do the right
                                         thing?
```

| Layer | What it checks | Where in my code |
|---|---|---|
| Unit tests | each transformation step does the right thing | `test_flatten_json.py`, `test_order_splitter.py`, the Day 1 and Day 3 tests |
| Contract test | the input file is the shape upstream agreed to send, checked **before** anything loads | `order_contract.py` |
| Data tests | the loaded tables are right: no nulls in keys, no duplicates, only allowed values | `data_checks.py` |

The contract protects me from **upstream**, the data tests protect me from **my own code**. If I break `split_order` later, the input is still fine but the table is wrong, and only a check on the output catches that.

## Contract test

`check_contract(orders)` raises `ContractViolation` and names the order and field, so whoever fixes upstream knows exactly what to say:

- every order needs a non-blank text `order_id`, otherwise the error gives its position in the file
- `items` can be missing, `null` or a list, all mean "no lines" (same rule as Day 4)
- every line must be an object, `null` or junk in the list fails
- every line needs a non-blank text `sku`
- every line needs a whole number `qty` above 0, so `"two"`, `2.7`, `null`, `0`, `-1` all fail. `true` too, because in Python `True` is an `int`, so `isinstance(True, int)` passes unless you check for `bool` first

`load_orders_file` runs the contract before creating any table, so a bad file loads **nothing**. Before, `qty: "two"` crashed halfway through: `orders` was created and filled, `order_lines` failed inside DuckDB with an error that didn't say which order. Half-loaded tables are worse than none.

What changed from Day 4: an order with no `order_id` and a line that isn't an object used to be **skipped silently**. Now they fail the whole file. Skipping is exactly the silent row loss my Day 4 reflection was about.

`order_id` must be text, so a numeric id like `1001` fails this contract. My Day 4 file uses strings, my Day 7 file uses numbers, so the capstone file needs its own contract.

## Data tests

Each check is a query that returns the bad rows, an empty result means it passes:

| Check | Returns | Dimension |
|---|---|---|
| `null_rows(table, column)` | how many rows are null | completeness |
| `duplicate_values(table, column)` | which values repeat | uniqueness |
| `unexpected_values(table, column, accepted)` | values outside the allowed list | validity |

`unexpected_values` ignores nulls on purpose. A missing value is a completeness problem, so `null_rows` reports it. One problem should fail one check, not two.

To have something to check accepted values on, I now keep `channel` (`web`, `mobile`, `store`) in the `orders` table. On Day 4 it was a new field that got ignored, which I had written down as "the new data is lost".

The test on the sample file loads it through `load_orders_file` and runs every check on the real tables. I also added a test that `channel` actually comes through, because an accepted-values check passes when the column is all null, which proves nothing.

## Reconciliation

My Day 4 `reconcile()` compared `orders` with `order_lines`. But the lines are built from the orders that were kept, so they always match. A duplicate order and its lines disappeared and reconcile still said everything was fine.

Now `load_orders` and `load_orders_file` return a report against the **input**:

```
orders_read = orders_loaded + orders_skipped
lines_read  = lines_loaded  + lines_skipped
```

Duplicates are still skipped (first wins, could be a resend, Day 8 showed you need `updated_at` to pick properly), but now they are counted. The sample file gives 5/5 orders and 4/4 lines, 0 skipped.

## Data quality dimensions

| Dimension | Question | Covered by |
|---|---|---|
| Completeness | is everything there? | `null_rows`, reconciliation |
| Accuracy | does the value match reality? | not covered, needs a source of truth to compare with |
| Consistency | does the same thing look the same everywhere? | contract types (`qty` always an integer, `sku` always text), `channel` case-sensitive |
| Timeliness | did the data arrive when expected? | not covered here, Day 8 late file and trigger |
| Uniqueness | is each thing there once? | `duplicate_values`, first-wins dedup with a skipped count |
| Validity | is the value allowed? | contract (`qty` above 0), `unexpected_values` for `channel` |

## Git workflow and CI

Day 9 work is on the branch `day-09-data-tests`, PR: https://github.com/CODExJATIN/incubyte-coe/pull/1

`master` has a ruleset that requires the `pytest` check to pass before a PR can merge.

### The deliberate break

To check that CI actually protects `master`, I pushed a small believable bug: `value > 0` became `value >= 0` in `is_positive_whole_number`, so `qty: 0` gets through the contract. `test_rejects_a_quantity_below_one[zero]` failed on both runs (push and pull_request) and the merge button got disabled:

![CI failed and merge blocked](screenshots/ci-1-merge-blocked.png)

Then I put `value > 0` back in the next commit. Both runs went green and the merge button came back:

![CI passed and merge allowed](screenshots/ci-2-merge-allowed.png)

The point: a test only protects `master` if something forces it to run and stops the merge when it fails. Without the ruleset, the red check is just a warning anyone can merge past.

`.github/workflows/tests.yml` runs on every push and pull request: fresh Ubuntu machine, `uv sync --frozen` installs Python 3.14 and exactly the versions in `uv.lock`, then `pytest -v`. `--frozen` fails if the lock file doesn't match `pyproject.toml`, so CI never runs different versions than my laptop.

## Reflection: which data quality dimension would have hurt most if nobody tested it

Uniqueness. Duplicates double the revenue silently. Nothing errors, the load is green, the numbers just look bigger, and nobody notices until a report doesn't match. I saw it on Day 4 (a duplicate order turned 2 lines into 4) and on Day 8 (a plain insert rerun would duplicate every order, and Snowflake doesn't enforce the primary key to stop it).

Validity hurt too, `qty: "two"`. On Day 4 it crashed the load halfway and left half-loaded tables, and on Day 7 `TRY_CAST` turned it into NULL without telling anyone. Now the contract stops it before anything loads and says which order it was.
