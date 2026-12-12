# Synthetic benchmark

```sh
python3 benchmarks/run.py --candidates 500
python3 benchmarks/run.py --candidates 100 --max-nodes 2000000
```

The fixed seed creates repeatable role fit, pay and coverage patterns from authored synthetic data. The command reports mode, role/candidate comparisons, execution times, search nodes, filled roles and whether the optimizer proved its modeled result. Times depend on the machine and candidate/role overlap. Compare like-for-like workloads and record node limits. An explicit `search_limit` result is a feasible partial-search result. These runs measure code behavior and cannot estimate sourcing conversion or hiring success.
