## What to propose

### Index (`verify index`)

Plain columns only (expression indexes cannot be proven here, so describe them instead).

- **Column order.** Put columns compared with `=` first, then at most one column with a range or
  inequality (`<`, `>`, `BETWEEN`) or the `ORDER BY` column. Constraints on columns after the first
  range column are checked inside the index and avoid heap visits, but they do not narrow the part
  of the index that is scanned. From PostgreSQL 18 (see `server.version`) a btree can sometimes skip a missing leading
  column when that column has few distinct values; do not count on it. A btree can be scanned in
  either direction, so a single `ORDER BY` direction needs no special column order, but pgsage
  cannot express mixed `ASC`/`DESC`, `NULLS FIRST`, collations or operator classes: describe those
  cases to the user. A prefix match (`LIKE 'x%'`) needs a `text_pattern_ops` index unless the
  database uses the C collation; describe that case instead of proposing a plain index.
- **Keep it small.** One column is often enough. More than three key columns is rarely useful.
- **Existing indexes.** Check `tables[].indexes` first. Never propose an index that already exists
  or that is a prefix of one that does.
- **Selectivity.** An index helps when the predicate returns a small fraction of the table. Use
  `n_distinct` (a negative value is a fraction of the row count) and `null_frac`. On a skewed
  column a rare literal can still win with a plain or partial index: `verify` with the real value
  is the test. Do not index a
  column that matches most rows, or a table of a few pages.
- **`--where` (partial index).** When the query always filters on a constant, selective predicate,
  indexing only those rows is smaller and faster. One expression: no subqueries, no `;`.
- **`--include` (covering index).** Only to enable an index-only scan for a few small extra columns
  that the query selects. An index-only scan pays off only when most heap pages are marked
  all-visible, and pgsage cannot run `VACUUM` while it verifies, so on a table with many recent
  writes a covering index usually fails to prove a gain: prefer the plain index. If an existing
  `Index Only Scan` shows a high `Heap Fetches` count, advise `VACUUM`.
- **`--method`.** `btree` is the default. `gin` only for `jsonb`, array or `tsvector` containment
  and search. `brin` only for very large append-only tables when the column's `correlation` is
  close to 1 or -1. `hash` only for equality on wide keys. Never `gist`.
- **Write cost.** Every index slows `INSERT`/`UPDATE`/`DELETE`. Prefer the narrowest index that
  fixes the problem, and say so to the user.
- **Several indexes prove.** Speedup ratios on runs under about 0.05 ms are noise, so a single
  column at 400x and a composite at 800x are the same result. Choose by correctness: equality
  columns first, then the `ORDER BY` column, and the smallest index that removes the `Sort`.

### Extended statistics (`verify statistics`)

Use only when `estimate_off_by` is about 10 or more on a node whose condition involves two or more
columns of the same table, and the misestimate plausibly causes a bad plan. An estimate error that
does not change the plan is not a bottleneck: look for a missing index (item 4, loops) first, and
expect a statistics proof to come back unproven more often than not.

- `dependencies`: columns where one determines the other (zip determines city), when the query
  compares them to constants with `=` or `IN`. It does not help ranges, `LIKE`, or column-to-column
  comparisons. It assumes the constants are compatible, so it can overestimate a combination that
  never occurs.
- `ndistinct`: for `GROUP BY` or `DISTINCT` on several columns whose group count is misestimated.
- `mcv`: for combinations of values that occur together.
- Omitting `--kinds` means `dependencies` and `ndistinct`; only `mcv` also helps range and `OR`
  conditions.
- Use the smallest column set that explains the misestimate. Statistics take effect only after
  `ANALYZE`; the proof runs it. This is the weakest kind of proof: a statistics proof counts only
  if the plan changed (`after.node_types` differs from `before`), `ANALYZE` refreshes planner
  estimates permanently, and one improvement can still be noise, so say so.
- If the misestimate disappears after a plain `ANALYZE`, advise that instead.

### Settings (`verify setting`)

Measure the query with planner, memory, JIT or parallelism settings changed for this session
only, for example `pgsage verify setting --set work_mem=64MB --file q.sql`. Use it when the
evidence points at a setting, and say which evidence:

- `work_mem` (or `hash_mem_multiplier`): a sort spills (`Sort Space Type` `Disk`) or a hash needs
  several batches. Probe two or three values (for example 16MB, 32MB, 64MB) and recommend the
  smallest that removes the spill; a bigger value is not faster once the spill is gone, and a
  ~15 MB sort gains only 10 to 20%, so quote the real speedup. `work_mem` is per sort or hash
  node per connection, so a high global value can exhaust memory.
- `jit=off` (or a higher `jit_above_cost`): the `JIT` timing is large next to `Execution Time`.
- `random_page_cost` (the default is 4.0; values near 1.1 are common practice on SSDs, not a documented rule): an index exists and is selective but the planner
  prefers a sequential scan.
- `max_parallel_workers_per_gather`: workers launched fewer than planned, or a large scan that ran
  serially.
- `enable_*` options: diagnosis only ("does the planner's second choice win?"). Never recommend
  leaving one off.

`apply` holds session-level `SET` statements. Making a setting permanent (`ALTER ROLE` or
`ALTER DATABASE ... SET`, or `postgresql.conf`) affects every query, so describe that as the
user's decision with the trade-off. Only a fixed list of settings is accepted; a rejected name
or malformed or out-of-range value (`work_mem` above 4GB, for example) is exit code 2; a value PostgreSQL itself rejects (`jit=maybe`) is exit 1 with
an `error`.

### Rewrite (`verify rewrite`)

A single complete `SELECT` that returns **exactly the same rows, with the same column names, types
and order of columns**; pgsage checks this. If you cannot guarantee it, do not propose it. Never
change the select list (for example replacing `*`) or add or drop columns.

Patterns that are safe when their conditions hold:

- Make a predicate sargable: `created_at::date = D` becomes `created_at >= D AND created_at <
  D + 1`; `date_trunc('day', c) = D` likewise when D is a day boundary. Give the bound an explicit
  type (`D::date`). On a `timestamptz` column both forms depend on the session `TimeZone`, so keep
  it the same.
- `x IN (SELECT y ...)` and `EXISTS (SELECT 1 ... WHERE x = y ...)` are interchangeable in a
  `WHERE` clause when the condition is not negated. A join is not a substitute: it can duplicate
  rows.
- `NOT IN (subquery)` becomes `NOT EXISTS` **only if** both the subquery column and the outer
  expression are `NOT NULL` (`is_nullable = NO`); otherwise the results differ. A `NOT IN` over a
  nullable subquery column that contains a NULL returns zero rows: that is the real bug, so tell
  the user instead of "fixing" it with `NOT EXISTS`.
- Remove a `DISTINCT` only when a primary key, or a unique index on `NOT NULL` columns, already
  guarantees uniqueness (a unique index does not stop duplicate NULLs). Remove an `ORDER BY` inside a subquery that is re-sorted anyway.
- Push a filter into a subquery or CTE so fewer rows are produced earlier.
- `a OR b` on different indexed columns: PostgreSQL usually combines two indexes with a
  `BitmapOr` itself, so check the plan first. When it does not, `UNION ALL` of two selects, the
  second excluding rows of the first (`AND NOT (a)`), works only if the predicates cannot be NULL.

Not provable rewrites (describe them instead): `OFFSET` pagination to keyset pagination (it
changes which rows come back), anything that changes the select list, anything using `random()` or
`clock_timestamp()`-like volatile functions, or a `LIMIT` without a top-level `ORDER BY`. An
`ORDER BY` with ties can also fail the comparison (`ordered results differ`).
