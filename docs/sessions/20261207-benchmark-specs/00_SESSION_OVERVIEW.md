# Session Overview — Benchmark Specifications (2026-12-07)

## Scope and authority

- **Repo scope (bounded worker):** `/Users/kooshapari/CodeProjects/Phenotype/repos/HeliosLab-space/other/checkout` only.
- **Branch:** `docs/benchmark-specs-20261207`, cut from `main` at `d97d53f9ea81862f251f87933cce5574326b5140`.
- **Files authored:** the five documents in this session directory. No other repo, AGENTS.md, MCP config,
  live config, memory, or session store was touched. No SSH, no PR, no destructive git command.
- **Commit convention:** ledger trailers `tx-agent: jcode`, `tx-validated: none`; scoped via
  `git commit -- <paths>` after checking `git diff --cached --name-only`.

## Operator decision (2026-12-07)

The operator finalized the human-only dataset and directed that the benchmark work be specified
before any execution. The five artifacts in this directory are the specification deliverables:

1. `TASK_GENERATION_SPEC.md` — sanitized task construction from the finalized dataset.
2. `EXPERIMENT_MATRIX_SPEC.md` — screening main effects, named interactions, then full factorial.
3. `HILL_CLIMB_PROTOCOL.md` — one-layer-at-a-time optimization with holdout bootstrap gates.
4. `RUNBOOK.md` — pinned execution contract: trials, randomization, caches, routes, hosts, metrics.
5. `00_SESSION_OVERVIEW.md` — this file: authority, caveats, closure state.

No benchmark run is authorized by these documents. They define how a run must be performed.

## Finalized dataset (input of record)

Human-only dataset, `n = 609`:

| Field | Value |
| --- | --- |
| parse_errors | 0 |
| schema_error_count | 0 |
| real failures | 198 |
| `annoyance_marker=true` | 146 |
| host `mac` | 458 |
| host `nixos` | 150 |
| host `desk` | 1 |
| harness `codex` | 201 |
| harness `kcode` | 153 |
| harness `cursor` | 150 |
| harness `jcode` | 105 |

Sanitized task themes: repeated ask, unclosed loop, needless gate, memory lapse, host/path friction,
false completion. Raw prompt text is never emitted. Secrets are never emitted. The holdout is sealed.

## Caveat register (cited explicitly by every sibling document)

| ID | Caveat | Status |
| --- | --- | --- |
| **C1** | A 15% overlap was observed between candidate task families. It supports **heuristic replication only**. It is not an independent sample, not a second annotation pass, and not evidence of statistical independence. | ACKNOWLEDGED, constraint on inference |
| **C2** | No raw prompt text and no secrets may enter task payloads, reports, commits, or logs. Only sanitized themes and derived structured fields are permitted. | BINDING |
| **C3** | The holdout split is sealed. It may be opened only by the hill-climb evaluator under the protocol in `HILL_CLIMB_PROTOCOL.md`; weights are tuned on the dev split only. | BINDING |
| **C4** | Local git state and a valid local schema do **not** prove GitHub reachability, remote repository existence, or estate-wide liveness. Those are separate checks with separate verdicts. | UNPROVEN |
| **C5** | Route allowlist is **OpenCode Go only**: `hy4-flash` and `iceman-contributor-free`. No Deepseek. No OpenAI by default. Any deviation requires a new operator decision. | BINDING |
| **C6** | Placement: Linux load on `nixos`; native Windows harness on `desk`; Mac only for controls. A Mac result needs a one-line control justification. | BINDING |
| **C7** | Latency gates apply **only to passing trials**. Fast-fail trials are tracked separately and never contribute to latency pass/fail. | BINDING |
| **C8** | Benchora-compatible schema in this repo is a local reporting shape. It is not proof that an external benchmark service accepted the report. | UNPROVEN |

## Cross-document invariants

- Every cell: `n >= 5` trials, concurrency in `{1, 5, 20}`, randomized order, both cold and warm caches.
- Every result row carries: dataset digest, task ids, pinned commits, harness id, router id, model id,
  tool set, sandbox id, context config, runtime host, cache state, concurrency, trial index, gate verdict
  (pass / fast-fail / infrastructure-fail), and full metric bundle.
- Every verdict is `PASS / FAIL / NOT_RUN / UNKNOWN / UNPROVEN / BLOCKED`; a failed read is never `PASS`.
- Screening is main effects first; named interactions only after screening; full factorial only after
  screening has removed dead arms.

## Closure state for this specification lane

| Deliverable | Closure test | State |
| --- | --- | --- |
| Five spec files present | `test -f` each of the five paths; each `wc -l < 400` | PASS at write time |
| Scoped commit | `git diff --cached --name-only` shows exactly the five paths; commit has both ledger trailers | PASS at commit time |
| Branch pushed | `git push -u origin docs/benchmark-specs-20261207` exit 0, or exact remote error recorded | see final report |
| Benchmark executed | A real run artifact with pinned commits and n>=5 per cell | NOT_RUN — out of scope |
| GitHub reachability / remote existence / estate liveness | Independent probe, not a local git or schema check | UNPROVEN — see C4 |

## Non-goals

- No execution, no worker dispatch, no live benchmark, no GitHub issue/PR creation.
- No modification of the dataset of record or the sealed holdout.
- No claim that local schema validity equals external service acceptance (C8).
- No claim of statistical independence from the 15% overlap (C1).
