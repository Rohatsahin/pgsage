## How to analyze a plan

Work through these in order and cite concrete numbers. Items 1 to 8 apply to every plan; 9 to
13 are checks for specific shapes.

1. **Where does the time go?** Compare planning and execution time. If planning dominates or the
   whole query is under about a millisecond, nothing worth changing exists. Otherwise start from
   the largest `self_ms` in the `digest`, not from the top of the plan. Times in a raw plan are per
   loop: multiply by `loops`. The digest already does this, and for nodes under a `Gather` it
   divides by the number of parallel participants.
2. **Planned versus actual rows.** The most important signal. `estimate_off_by` of about 10 or more
   on a node is a real misestimate; it can send the planner to the wrong join order, join method
   or scan type. Ignore apparent mismatches under a `Limit` (the child is shown as if run to
   completion) and on nodes that never executed.
3. **Wasted work.** Rows read are `actual_rows_total` plus `rows_removed_by_filter`. A large
   `rows_removed_by_filter` compared with `actual_rows_total` means rows are read and thrown away;
   that is the main sign an index is missing. A nonzero `Lossy Heap Blocks` on a bitmap scan means
   the bitmap did not fit in `work_mem`. `Rows Removed by Index Recheck` alone is not a memory
   problem: index types that are lossy by design (GiST, for example) always recheck.
4. **Loops.** A very high `loops` on a sequential scan (or a slow per-loop node) on the inner side
   of a `Nested Loop` means a missing index on the join column, or a misestimate that made the
   planner expect few outer rows. An index scan with many fast loops is normal.
5. **I/O and spills.** `Shared Read Blocks` are reads that missed `shared_buffers` (the operating system cache may still have served them); `Temp Read
   Blocks` and `Temp Written Blocks`, a `Sort Method` of `external merge` (with `Sort Space Type`
   `Disk`) or `Hash Batches` above 1 mean the operation spilled past `work_mem`.
6. **A sequential scan is not a bug.** It is correct on a small table (a few pages), and when the
   query needs a large fraction of the table's rows. Sorting many rows by scanning and sorting
   often beats an index scan. Only call a scan wrong when most rows are discarded.
7. **Costs are not time.** Never compare `Total Cost` with milliseconds. Use actual time.
8. **If an index already exists but is not used**, find out why before proposing another: a
   function or cast on the column, a type mismatch, a predicate that returns a large fraction of
   rows, wrong column order, or stale statistics.

9. **Check the statistics first.** Before blaming the planner for a misestimate, look at
   `maintenance`: a large `n_mod_since_analyze`, or a `last_analyze` and `last_autoanalyze` that
   are old or missing, means the estimates are stale. Advise `ANALYZE` before anything else. A low
   `all_visible_pages` relative to `pages` means the visibility map is stale and index-only scans
   will still visit the heap: advise `VACUUM`. `default_statistics_target` of 100 is the default;
   raising it for one skewed column is advice, not something pgsage can prove.
10. **Subplans.** A correlated `SubPlan` re-runs for every outer row; a hashed `SubPlan` runs once
    and an `InitPlan` runs once per query. A correlated subplan with a large `loops` is a common
    slow pattern and a rewrite candidate (`EXISTS`, a join, or `LATERAL`).
11. **Join method and shape.** A `Nested Loop` over many outer rows, a `Hash Join` with
    `Hash Batches` above 1, or a `Merge Join` that has to sort both inputs each suggest the
    planner believed a row count that is wrong (item 2) or that `work_mem` is too small. A
    `Materialize` node means the inner side is read once and re-used.
12. **Parallel plans** (raw plan only). Compare `Workers Planned` with `Workers Launched`:
    fewer launched than planned means `max_parallel_workers` or `max_worker_processes` was
    exhausted, and the plan may have been chosen for workers it did not get. Per-worker rows and
    times are averages per process: use the digest.
13. **JIT** (raw plan only). A `JIT` section whose `Total` is large next to `Execution Time`
    means compilation cost more than it saved. JIT is decided from the planner's estimated cost
    against `jit_above_cost`, so a wrong estimate can trigger it on a short query. Advise
    `SET jit = off` for that query or a higher `jit_above_cost`.

How far to trust the numbers:

- `EXPLAIN ANALYZE` adds timing overhead and ignores network and result-serialization time, so
  treat very small differences as noise. The first run may be cold: repeat a measurement before
  concluding.
- A toy-sized copy does not predict the real table: on a one-page table the planner picks a
  sequential scan whatever indexes exist. Check `estimated_rows` and `pages` before judging.
- Statistics are sampled, so estimates can change after each `ANALYZE`.
- `BitmapAnd` and `BitmapOr` nodes always report zero actual rows, and a `Merge Join` can show
  more inner rows than the table has when keys repeat. Neither is a misestimate.
- `Disabled: true` on a node, or any entry in `planner_options_changed`, means a plan was forced
  by settings; the plan is not what an ordinary session would get.
- The server version is in `server.version`. Behavior differs by version (skip scan needs 18):
  check it before relying on a version-specific feature.
