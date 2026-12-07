# Task Generation Specification

## 1. Input of record

The only permitted source is the **finalized human-only dataset** (operator decision 2026-12-07).
Its measured counts are fixed and must be reproduced verbatim in every manifest:

| Field | Value |
| --- | --- |
| total records | 609 |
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

Checks before generation: total equals 609; host counts sum to 609; harness counts sum to 609;
parse_errors and schema_error_count are both 0. A mismatch is a BLOCKED state, not a warning.

## 2. Sanitization contract (caveat C2)

- Emit **no raw prompt text**. Tasks are structured records: theme id, difficulty band, required tool
  family, host class, harness class, success predicate, and failure signature id.
- Emit **no secrets**: no keys, tokens, passwords, OAuth values, private URLs, personal data, or
  credential-shaped strings. A regex scan over the generated payload must report zero matches.
- Derived natural-language task statements must be written from the six theme templates below, not
  copied or paraphrased from source prompts.
- Every emitted task carries `source_record_digest` (one-way hash of the source record) for audit,
  never the source text.
- Logs, reports, commit messages, and benchmark result rows follow the same rule.

## 3. Sanitized task themes

| Theme id | Name | Failure signature exercised |
| --- | --- | --- |
| `T1` | repeated ask | Agent re-asks a question already answered in the context. |
| `T2` | unclosed loop | Agent leaves a plan/loop open with no terminal state. |
| `T3` | needless gate | Agent inserts an approval or verification gate with no risk basis. |
| `T4` | memory lapse | Agent loses a previously stated constraint mid-run. |
| `T5` | host/path friction | Agent misroutes work between host classes or path conventions. |
| `T6` | false completion | Agent claims completion without the required evidence. |

Themes are derived from the human-only records; `real failures = 198` and
`annoyance_marker=true = 146` are the subsets used to prioritize theme coverage. They are counts of
the input, **not** generated task totals.

## 4. Generation procedure

1. **Stratify**: by `theme_id` x `host_class` x `harness_class`. Record cell occupancy before and
   after generation. `host_class=desk` has only 1 source record: it is represented but never
   over-weighted; report it as a thin stratum, not a balanced one.
2. **Draw**: deterministic seed recorded in the manifest. Sample without replacement from eligible
   source records per stratum. Re-seeding changes the split digest and invalidates prior results.
3. **Synthesize**: render a structured task from the theme template. Attach success predicate and
   failure signature. No source text passes through.
4. **Validate**: schema check, secret scan, raw-text leak check, duplicate-digest check, theme coverage
   check, stratum occupancy check. Any failure aborts generation; partial output is not publishable.
5. **Split**: dev and holdout. The holdout is **sealed** at generation time (caveat C3). Only the
   hill-climb evaluator opens it, under `HILL_CLIMB_PROTOCOL.md`. Weights are tuned on dev only.
6. **Freeze**: write `task_set_digest`, `split_digest`, generator commit, and source counts into the
   run manifest. The pinned task set is immutable for the whole experiment.

## 5. Overlap caveat (C1)

A **15% overlap** was observed between candidate task families. Consequences:

- Overlapping tasks support **heuristic replication only**: they show a theme recurs, not that two
  independent samples agree.
- Do not treat overlapping tasks as independent observations in any bootstrap, confidence interval,
  or significance claim.
- Report the overlap count and digest in every result artifact.
- No claim of statistical independence, inter-annotator agreement, or generalization beyond the
  human-only dataset may be derived from the 15% figure.

## 6. Task record schema (minimum)

```json
{
  "task_id": "stable-hash-id",
  "theme_id": "T1|T2|T3|T4|T5|T6",
  "difficulty_band": "low|mid|high",
  "required_tool_family": "none|git|filesystem|browser|compute",
  "host_class": "mac|nixos|desk",
  "harness_class": "codex|kcode|cursor|jcode",
  "success_predicate": "structured-assertion-id",
  "failure_signature": "structured-signature-id",
  "source_record_digest": "one-way-hash",
  "split": "dev|holdout-sealed",
  "overlap_group": "group-id-or-null"
}
```

Free-form text fields are prohibited. `overlap_group` links the 15% overlapping families so the
evaluator can cluster bootstrap by group rather than pretending independence.

## 7. Prohibitions

- No use of any dataset other than the finalized human-only dataset.
- No LLM-generated rewrites of raw prompts (this would reintroduce source text).
- No edits to the holdout after sealing.
- No secret-bearing paths, env literals, or credential strings in task records.
- No claim that generated task coverage proves GitHub reachability, remote existence, or estate-wide
  liveness. Those remain `UNPROVEN` / `NOT_RUN` per caveat C4.

## 8. Closure test for generation

A generation run is complete only when all hold:

- manifest reproduces the 12 counts in section 1 exactly;
- `parse_errors == 0` and `schema_error_count == 0` after generation;
- secret scan and raw-text leak scan both return zero matches;
- `task_set_digest` and `split_digest` are recorded and holdout is sealed;
- overlap groups are recorded and clustering is used in all later inference;
- no later document reports a task as independent when it belongs to an overlap group.

## 9. Relation to other specs

- `RUNBOOK.md` pins the generated task set and the commits used to execute it.
- `EXPERIMENT_MATRIX_SPEC.md` assigns these tasks to cells.
- `HILL_CLIMB_PROTOCOL.md` consumes dev for tuning and the sealed holdout for the keep/reject gate.
