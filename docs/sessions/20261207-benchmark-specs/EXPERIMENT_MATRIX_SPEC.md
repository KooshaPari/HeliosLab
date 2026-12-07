# Experiment Matrix Specification

## 1. Factor layers

The experiment varies one layer at a time during screening, then named interactions, then a full
factorial after screening. Layers:

| Index | Layer | Levels (screening default) |
| --- | --- | --- |
| L1 | dataset | pinned human-only task set; dev split for screening |
| L2 | harness | `codex`, `kcode`, `cursor`, `jcode` |
| L3 | router | allowlist only: `hy4-flash`, `iceman-contributor-free` on OpenCode Go |
| L4 | model | model pinned per router; no Deepseek; no OpenAI by default |
| L5 | tools | `none`, `git`, `filesystem`, `browser`, `compute` |
| L6 | context | short, long, compacted |
| L7 | git/worktree/filesystem | isolated worktree, shared checkout, no-worktree control |
| L8 | compute/runtime | `nixos` Linux load, `desk` native Windows harness, Mac control only |
| L9 | verifier/judges | deterministic assertions, calibrated LLM judge, human-gold replay |
| L10 | reliability | concurrency 1 / 5 / 20, cold / warm cache |
| L11 | security | allowlisted routes, secret scan on/off gate, no raw prompt text |
| L12 | cost/quota | cost per trial, quota cooldown events |
| L13 | observability | trace completeness, metric emit success |
| L14 | external estate | GitHub reachability, remote existence, estate liveness (separate probes) |
| L15 | control/reporting | Benchora-compatible emitter, digest ledger, verdict tree |

Caveat C4: L14 is **not proved** by local git state or a valid local schema. Every L14 cell stays
`UNPROVEN` / `NOT_RUN` until an independent probe is recorded. Caveat C5: no Deepseek and no OpenAI
by default in L3/L4.

## 2. Phase A — main effects (screening)

One factor varies at a time against a fixed baseline. Baseline: harness `kcode`, router `hy4-flash`,
pinned model, tools `none`, context short, isolated worktree, `nixos` runtime, deterministic
verifier, concurrency 1, cold cache.

| Screen | Varied factor | Levels | Question |
| --- | --- | --- | --- |
| A1 | harness | 4 | Which harness changes pass rate most? |
| A2 | router | 2 | Which allowlisted router wins? |
| A3 | model | pinned set | Which model wins within allowlist? |
| A4 | tools | 5 | Do tools help or add failure surface? |
| A5 | context | 3 | Does context length change outcomes? |
| A6 | git/worktree/filesystem | 3 | Does isolation change outcomes? |
| A7 | compute/runtime | 3 | Which placement changes perf? |
| A8 | concurrency | 3 | Where does throughput break? |
| A9 | cache | 2 | Cold vs warm delta |

Each A-screen cell follows `RUNBOOK.md`: `n >= 5` trials, randomized order, both cache states when
the cell is not itself the cache screen. Dead arms (no measurable effect, or gate failures) are
recorded and dropped before Phase B; the drop reason is committed with the result digest.

## 3. Phase B — named interactions

Only these pairs are tested, in this order, after screening:

1. **harness x router** — does router advantage depend on harness integration?
2. **router x model** — does router/model pairing change latency or pass rate?
3. **model x tools** — do tool affordances interact with model behavior?
4. **tools x sandbox** — do tools change behavior under each compute/runtime sandbox?
5. **context x harness** — does context handling differ by harness?
6. **runtime x concurrency** — does scaling behavior differ by placement?

Every pair is a full crossing of its surviving levels, `n >= 5`, randomized, cold and warm.

## 4. Phase C — full factorial

After Phase A screening and Phase B interactions, run the full factorial over surviving levels.
Cells that were dropped in Phase A are excluded with a recorded reason. If the surviving space
exceeds the run budget, reduce by dropping the weakest levels first; never reduce `n` below 5 and
never drop a gate. The reduction manifest is committed with the results.

## 5. Performance metric bundle (every cell)

| Metric | Definition |
| --- | --- |
| e2e p50 / p95 / p99 | Wall-clock latency from task dispatch to verified result, percentiles over passing trials only (C7). |
| TTFB | Time to first token emitted by the harness, passing trials only. |
| tokens/s | Generated tokens divided by active generation time, passing trials only. |
| tool-call p95 | 95th percentile of per-tool-call latency, passing trials only. |
| router retries / cooldowns | Count per trial; cooldowns are routing events, not task failures. |
| CPU / RSS | Peak CPU percent and resident set size sampled during the trial. |
| cold vs warm start | Wall-clock start delta between cold and warm cache states. |
| cost/pass | Total trial cost divided by number of passing trials. |
| throughput | Passing tasks per unit time at concurrency 1 / 5 / 20. |
| pass@1 | Fraction of tasks passing on first trial. |
| pass^3 | All-of-three reliability across three independent trials. |

Fast-fail trials (pre-verification aborts, route refusals, harness startup failure) are recorded in a
**separate** fast-fail table with their own counts and cause codes. They never enter latency
percentiles or pass-rate denominators. Infrastructure-fail trials are a third category, also separate.

## 6. Layer metric register

Each layer is reported with its own metrics, not collapsed into a single score:

| Layer | Metrics |
| --- | --- |
| dataset | source counts (section 1 of `TASK_GENERATION_SPEC.md`), overlap groups, split digests |
| harness | pass@1, pass^3, fast-fail count, TTFB |
| router | retries, cooldowns, allowlist compliance, cost/pass |
| model | pass@1, tokens/s, e2e p95 |
| tools | tool-call p95, tool error count, gate delta |
| context | pass@1 vs context length, context truncation count |
| git/worktree/filesystem | isolation success, worktree drift count, commit scoping violations |
| compute/runtime | cold/warm start, p95, CPU/RSS, placement label |
| verifier/judges | deterministic gate result, LLM-judge agreement with human-gold, abstention count |
| reliability | n per cell, fast-fail count, pass^3, retry count |
| security | secret scan result, raw-text leak count, route allowlist violations |
| cost/quota | cost/pass, cooldown events, budget used |
| observability | trace completeness, metric emit success, missing-field count |
| external estate | GitHub reachability, remote existence, estate liveness — each UNPROVEN until probed |
| control/reporting | emitter schema validity, digest match, verdict tree consistency |

## 7. Verdict semantics

- `PASS` only when the deterministic gate succeeded and all required metrics are present.
- `FAIL` when the gate ran and failed.
- `NOT_RUN` when the cell was dropped or never scheduled.
- `UNKNOWN` when a read failed or a metric is missing.
- `UNPROVEN` for L14 claims not backed by an independent probe (C4).
- `BLOCKED` for policy or allowlist violations (C5, C2).

A failed read is never `PASS`. Local schema validity does not upgrade L14 (C8).

## 8. Reporting order

1. Main effects table (Phase A).
2. Named interaction table (Phase B).
3. Full factorial table (Phase C) with reduction manifest.
4. Fast-fail and infrastructure-fail tables (separate from all latency stats).
5. Layer metric register, one row per layer.
6. Caveat register: C1 through C8 restated with current status.

## 9. Cross-reference

- Task set and splits: `TASK_GENERATION_SPEC.md`.
- Execution contract: `RUNBOOK.md`.
- Keep/reject and weight tuning: `HILL_CLIMB_PROTOCOL.md`.
