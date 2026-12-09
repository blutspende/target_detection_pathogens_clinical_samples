# Resource budgets

An optional top-level `resources` object controls the execution budget for `reuse`, `infer` and `train`. Omitted fields keep these defaults:

| Field | Default | Meaning |
| --- | ---: | --- |
| `input_bytes` | 3000000000 | Sum of declared file sizes in the bound input manifest for reuse/inference. References fingerprinted separately by acquisition are not part of this sum unless also listed in the manifest. |
| `address_space_bytes` | 15000000000 | Per-process virtual address-space limit, inherited by child processes. This is not a reservation or a measurement of physical RAM. |
| `timeout_seconds` | 1740 | Whole controller wall deadline and each child's wall/CPU ceiling. CPU seconds accumulate across a child's threads. |

For example, after assessing the actual machine, references and dataset:

```json
"resources": {
  "input_bytes": 100000000000,
  "address_space_bytes": 64000000000,
  "timeout_seconds": 86400
}
```

All values must be positive JSON integers; unknown settings, zero, negative values and booleans are rejected. There is no implicit unlimited mode. The thread count remains explicitly configured from 1 to 4, while BLAS/OpenMP stay at one. A lower inherited process, scheduler or container limit remains authoritative. Increasing these budgets does not establish that a database or workload will fit.

`--plan` reports the resolved settings without changing limits or starting tools. A run records the requested budgets and effective process address-space limit in `RESOURCE_LIMITS.json`; the full request is also in `resolved_config.json`. Stage timing and failures remain recorded. A timeout terminates the child process group; an over-budget manifest fails before classification. Hash and model compatibility checks remain active at every budget.

The frozen `benchmark` profile accepts only the defaults: its historical replay has its own fixed limits. `input_bytes` does not apply to the separately supplied training tables. The controller wall and process limits do apply to training.

Execution budgets and producer code are part of acquisition compatibility records. Changing budgets or using this updated producer can invalidate a previously bound deployment contract. Prepare and validate the matching model/contract together; do not edit an old contract ID to bypass this check. Existing retained evidence in `reuse` preserves its original source contract.

Temporary child directories and cooperative reference locks are kept under `runs/.runtime/` in this checkout. Locks coordinate processes using the same checkout; they do not coordinate unrelated clones or reserve host-wide memory. Keep the checkout path free of whitespace for R. Legacy benchmark helpers still support their documented publication-workspace output paths.
