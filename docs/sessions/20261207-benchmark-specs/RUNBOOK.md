# Lab Runbook — Benchmark Execution Contract

## 1. Authority and caveats

This runbook implements operator decision 2026-12-07. It defines how a benchmark run **must** be
executed; it does not authorize a run by itself. No benchmark was run in the spec-writing session.

Caveats carried from `00_SESSION_OVERVIEW.md`:

- **C1:** 15% overlap is heuristic replication only; cluster by overlap group, never treat as
  independent samples.
- **C2:** no raw prompt text and no secrets in tasks, logs, reports, commits, or result rows.
- **C3:** holdout sealed; dev split for all tuning; only the hill-climb evaluator unseals.
- **C4:** local git/schema state does not prove GitHub reachability, remote existence, or estate-wide
  liveness. Those are separate `UNPROVEN` / `NOT_RUN` probes.
- **C5:** route allowlist is OpenCode Go `hy4-flash` and `iceman-contributor-free` only. No Deepseek.
  No OpenAI by default.
- **C6:** Linux load on `nixos`; native Windows harness on `desk`; Mac only for controls.
- **C7:** latency gates only on passing trials; fast-fail tracked separately.
- **C8:** local Benchora-compatible emitter schema is not proof of external service acceptance.

## 2. Pinned inputs

Before any trial, write a pinned manifest containing:

| Field | Requirement |
| --- | --- |
| `task_set_digest` | From `TASK_GENERATION_SPEC.md`; immutable for the whole run. |
| `split_digest` | Dev/holdout split digest; holdout sealed at generation. |
| `source_counts` | `n=609`, `parse_errors=0`, `schema_error_count=0`, `real_failures=198`, `annoyance_marker=true=146`, `mac=458`, `nixos=150`, `desk=1`, `codex=201`, `kcode=153`, `cursor=150`, `jcode=105`. |
| `generator_commit` | Commit that produced the task set. |
| `repo_commits` | Full SHA for every repo/harness under test, recorded per trial. |
| `harness_build_ids` | Exact binaries used, not version ranges. |
| `router_allowlist` | `["hy4-flash", "iceman-contributor-free"]`, provider OpenCode Go. |
| `seed` | Master randomization seed, recorded and replayable. |
| `emitter_schema` | Local Benchora-compatible schema from this repo (`docs/benchora_compare_schema.json`). |

A run without a complete pinned manifest is `BLOCKED`. Do not substitute "latest" for any pin.

## 3. Trial contract

- **n >= 5 trials per cell.** Five is the floor; more is allowed and recorded.
- **Concurrency:** every cell is exercised at `1`, `5`, and `20` where the factor is not itself
  being screened; each concurrency level is its own reported slice.
- **Randomized order:** task order within a cell is shuffled by the master seed; cell execution order
  is shuffled too. Record the realized order in the result artifact.
- **Caches:** every cell runs with **cold** and **warm** caches. Cold means empty task-local caches
  and fresh process; warm means a second run immediately after cold with caches intact. Record which
  state produced each row.
- **Route allowlist (C5):** only OpenCode Go `hy4-flash` and `iceman-contributor-free`. Any Deepseek
  or OpenAI route is a `BLOCKED` violation, not a comparison arm.
- **Placement (C6):** Linux load on `nixos`; native Windows harness on `desk`; Mac only for controls,
  with a one-line justification per Mac trial. Record host label on every row.

## 4. Trial lifecycle

1. Validate pinned manifest and source counts; abort on mismatch.
2. Check route allowlist and placement label; abort on violation (`BLOCKED`).
3. Prepare worktree/filesystem per cell; never write outside the designated run root.
4. Set cache state (cold or warm); record start timestamp and process id.
5. Dispatch task with randomized order and assigned concurrency.
6. Capture: e2e latency, TTFB, tokens, tool-call latencies, CPU/RSS samples, router retries/cooldowns,
   cost, trace, and success predicate outcome.
7. Classify trial:
   - **pass** — deterministic gate succeeded and all metrics present;
   - **fast-fail** — aborted before verification (route refusal, harness startup failure, pre-gate abort);
   - **infrastructure-fail** — host/runner failure unrelated to the task.
8. Emit one result row with all digests, pins, labels, classification, and metric bundle.
9. If warm-cache cell, rerun immediately with caches intact and emit a second row.

## 5. Metric collection

Collect exactly the bundle in `EXPERIMENT_MATRIX_SPEC.md` section 5:

- e2e p50 / p95 / p99, TTFB, tokens/s, tool-call p95 — **passing trials only** (C7);
- router retries and cooldowns — per trial, with cause codes;
- CPU / RSS — peak sampled values;
- cold vs warm start — delta between paired rows;
- cost/pass and throughput — computed over passing trials;
- pass@1 and pass^3 — from repeated independent trials;
- fast-fail and infrastructure-fail counts — separate tables, never in latency denominators.

Missing a required metric makes the row `UNKNOWN`; it never upgrades to `PASS`.

## 6. Verifier and reporting

- Deterministic success predicate is primary. The LLM judge is calibrated to human-only gold and its
  agreement is reported (see `HILL_CLIMB_PROTOCOL.md` section 6). No "independent human labels".
- Emit via the Benchora-compatible schema in `docs/benchora_compare_schema.json`. Schema validity is a
  **local** check only (C4/C8).
- Twenty result columns minimum: `dataset_digest`, `split_digest`, `task_id`, `overlap_group`,
  `harness`, `router`, `model`, `tools`, `context`, `git_mode`, `host`, `cache_state`, `concurrency`,
  `trial_index`, `classification`, `gate_result`, `e2e_ms`, `ttfb_ms`, `cost`, `trace_id`.
- Report verdicts as `PASS / FAIL / NOT_RUN / UNKNOWN / UNPROVEN / BLOCKED`, never as bare percentages.

## 7. Separate estate probes (never folded into run results)

| Claim | Probe | Default verdict |
| --- | --- | --- |
| GitHub reachable | independent network probe to the remote, not `git status` | UNPROVEN |
| Remote repository exists | independent remote listing, not a local `origin` line | UNPROVEN |
| Estate-wide liveness | independent host/service inventory, not a local successful trial | UNPROVEN |
| Benchora accepted report | external service acknowledgement, not local schema validity | UNPROVEN |

A successful benchmark run does not change any of these. Keep them in a separate verdict block.

## 8. Failure handling

| Failure | Action |
| --- | --- |
| Source count mismatch | `BLOCKED`; stop, do not generate tasks |
| Secret or raw-text leak found | `BLOCKED`; stop, purge derived artifacts, report location and type without printing value |
| Disallowed route attempted | `BLOCKED`; stop that arm, keep other arms, log exact route id |
| Mac run without control justification | `BLOCKED` for that row |
| n < 5 in any cell | `UNKNOWN`; cell does not count |
| Cache state not recorded | `UNKNOWN` for that row |
| Fast-fail | log to fast-fail table; never affect latency gates (C7) |
| Infrastructure-fail | log to infrastructure-fail table; retry within same cell if budget allows |
| Local schema invalid | `FAIL` for emitter only; does not change estate verdicts |

## 9. Pre-flight checklist

- [ ] Pinned manifest complete with digests and full SHAs.
- [ ] Source counts reproduce the 12 values in section 2.
- [ ] `parse_errors == 0`, `schema_error_count == 0`.
- [ ] Route allowlist checked; no Deepseek, no OpenAI default.
- [ ] Placement labels assigned; Mac rows have control justification.
- [ ] Holdout sealed; dev split used for any tuning.
- [ ] Randomization seed recorded; order replayable.
- [ ] Cold/warm cache procedure ready.
- [ ] Fast-fail and infrastructure-fail tables initialized.
- [ ] Estate verdict block initialized to UNPROVEN / NOT_RUN.

## 10. Closure test

A lab run is closed only when: every scheduled cell has `n >= 5`; all three concurrency levels and
both cache states are present; order is replayable from the seed; all result rows carry the pinned
digests and full SHAs; latency stats exclude fast-fails; estate claims remain in their separate
UNPROVEN block; and the final report restates C1-C8. Until then the run is `NOT_RUN` or `UNKNOWN`.
