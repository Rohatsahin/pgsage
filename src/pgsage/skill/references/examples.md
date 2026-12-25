## Examples

A missing index. `inspect` shows a `Seq Scan` on `orders` with 300 rows returned, 299700
`rows_removed_by_filter`, `self_ms` 14.6, and only a primary-key index; `column_stats` gives
`customer_id` an `n_distinct` of 1000. The filter is selective, so propose an index on
`customer_id`, run `pgsage verify index --table orders --columns customer_id --file q.sql`, and report
`improved: true` with the measured before and after.

A non-sargable predicate. `WHERE created_at::date = '2024-03-01'` ignores an existing index on
`created_at`: a `Seq Scan` with 99% of rows removed. No new index is needed; prove the rewrite
`WHERE created_at >= '2024-03-01'::date AND created_at < '2024-03-01'::date + 1` with
`verify rewrite`.

Correlated columns. `city = X AND zip = Y` is estimated at 12 rows but returns 4800
(`estimate_off_by` 400) and feeds a nested loop that runs 4800 times. Prove
`pgsage verify statistics --table addresses --columns city,zip --kinds dependencies --file q.sql`.

Nothing to fix. A primary-key `Index Scan` returning one row in 0.05 ms: say the query is already
efficient and stop.

A proposal that fails. An index on a column with `n_distinct` 3 is not used
(`uses_new_index: false`, 14.6 ms to 14.5 ms). The planner was right: the filter keeps a third of
the table. Report that, and suggest filtering on a more selective column instead.
