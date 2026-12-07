# Hill Climb Protocol

## 1. Purpose and constraints

After Phase A/B/C screening (see `EXPERIMENT_MATRIX_SPEC.md`), the hill climb improves the stack
one layer at a time. No change is kept unless it survives the paired bootstrap gate on the sealed
holdout and every gate remains at 100%.

Binding caveats:

- **C1 (15% overlap):** overlapping tasks are heuristic replication only. Bootstrap must resample
  by `overlap_group`, never by task as if independent. No independence or generalization claim.
- **C2:** no raw prompt text and no secrets in logs, reports, or commits.
- **C3:** holdout is sealed; only the evaluator opens it. Weights tune on dev only.
- **C4:** local git/schema state never proves GitHub reachability, remote existence, or estate-wide
  liveness. Hill-climb gates cannot upgrade those claims.
- **C5:** route allowlist is OpenCode Go `hy4-flash` and `iceman-contributor-free` only; no Deepseek,
  no OpenAI by default.
- **C7:** latency gates apply only to passing trials; fast-fails tracked separately.
- **C8:** a valid local Benchora emitter schema is not proof of external service acceptance.

## 2. State machine

```
BASELINE_FROZEN -> PROPOSE_ONE_LAYER -> DEV_TUNE -> HOLDOUT_EVALUATE
     -> [KEEP | REJECT] -> REBASE_BASELINE -> next layer
```

- `BASELINE_FROZEN`: record baseline digest, pinned task set, pinned commits, and all gate values.
- `PROPOSE_ONE_LAYER`: exactly one layer from the L1-L15 register changes. Multi-layer changes are
  `BLOCKED` and cannot be evaluated.
- `DEV_TUNE`: tune only on dev split. Write tuning digest before touching holdout.
- `HOLDOUT_EVALUATE`: evaluator unseals holdout, runs paired comparison and gate check.
- `KEEP`: only if both conditions in section 4 hold.
- `REJECT`: restore baseline digest; record rejected proposal and reason.
- `REBASE_BASELINE`: the kept change becomes the next baseline; all other layers are verified unchanged.

## 3. One-layer-at-a-time rule

| Layer | Allowed change example | Forbidden in same proposal |
| --- | --- | --- |
| L2 harness | switch harness binary/pin | simultaneous router or model change |
| L3 router | switch allowlisted router | simultaneous model change |
| L4 model | switch pinned model | simultaneous tools change |
| L5 tools | add/remove one tool family | simultaneous sandbox change |
| L6 context | change context policy | simultaneous harness change |
| L7 git/worktree | isolation policy change | simultaneous runtime change |
| L8 compute/runtime | placement change | simultaneous concurrency change |
| L9 verifier/judges | threshold or judge calibration change | simultaneous gate change |
| L10 reliability | concurrency or cache policy change | simultaneous runtime change |
| L11 security | scan policy change | any other layer change |
| L12 cost/quota | budget policy change | any other layer change |
| L13 observability | trace field addition | any other layer change |
| L14 external estate | new independent probe | never inferred from local state |
| L15 control/reporting | emitter field change | any other layer change |

Weights are tuning parameters, not a layer. They are fit on dev only (section 5).

## 4. Keep/reject gate

A proposal is kept **only if all of the following hold**:

1. **Paired bootstrap on holdout:** the metric gain of proposal over baseline has `p < 0.05`.
   Resample by `overlap_group` (C1). Report the confidence interval and the number of clusters.
2. **Gates 100%:** every gate (success predicate, sanitization, allowlist, metric completeness,
   secret scan, raw-text leak scan) passes on **every** holdout trial. A single gate miss rejects.
3. **No fast-fail contamination:** latency gains are computed only from passing trials (C7).
4. **No caveat upgrade:** the proposal does not convert an `UNPROVEN` L14 claim into a fact (C4/C8).
5. **Digest integrity:** task set and split digests unchanged; holdout was opened only by the evaluator.

If any condition fails: `REJECT`, restore baseline, log exact failing condition. No partial keeps.

## 5. Weight tuning

- Weights are fit **on the dev split only** (C3). The holdout is never used for tuning, threshold
  selection, judge prompt selection, or early stopping.
- Every weight change records its dev digest and fit command. Re-tuning invalidates the previous
  holdout verdict; the paired bootstrap must be rerun.
- Weights are frozen before the holdout evaluator runs. The evaluator receives the frozen digest.

## 6. LLM judge calibration

- The human-only gold labels are the **only** calibration target.
- The LLM judge is calibrated to that gold; agreement (e.g. Cohen's kappa plus raw agreement) is
  reported per theme and per harness.
- The judge never produces "independent human labels". It produces machine judgments whose
  agreement with human gold is measured and reported.
- Abstentions and parse failures from the judge are reported separately; a judge parse failure is
  `UNKNOWN`, never a pass.
- Calibration runs on dev. Holdout evaluation uses the frozen judge prompt and threshold.
- C1 applies to agreement figures: overlapping groups are clustered; agreement is not claimed as
  independent replication.

## 7. Paired bootstrap procedure

1. Build paired rows `(baseline_metric, proposal_metric, overlap_group)` for holdout tasks where both
   trials passed the gates.
2. Resample clusters (`overlap_group`) with replacement, `B >= 10000` iterations, fixed seed recorded.
3. Compute the distribution of the paired difference for the primary metric; report `p` (two-sided),
   CI, cluster count, and task count.
4. Fast-fail and infrastructure-fail rows are excluded from the metric and reported separately.
5. If a cluster contains only one task, it is still one cluster; it is not duplicated across draws
   to manufacture independence.

## 8. Prohibitions

- No multi-layer proposals (section 3).
- No holdout tuning (section 5).
- No `p < 0.05` claim without cluster bootstrap (section 7).
- No gate below 100% called a keep (section 4).
- No Deepseek or OpenAI route in any proposal (C5).
- No Mac execution without a one-line control justification (C6).
- No raw prompt text or secrets in any artifact (C2).
- No estate-liveness inference from local git/schema state (C4/C8).

## 9. Output artifact per proposal

```json
{
  "proposal_id": "stable-hash",
  "layer_changed": "L4",
  "baseline_digest": "...",
  "dev_tuning_digest": "...",
  "holdout_digest_opened_by": "evaluator",
  "paired_bootstrap": {"p": null, "ci": null, "clusters": null, "B": null, "seed": null},
  "gates_pass_rate": null,
  "fast_fail_count": null,
  "verdict": "NOT_RUN",
  "notes": "caveats C1-C8 restated; no estate claim"
}
```

A proposal with `null` in any required field is `NOT_RUN` or `UNKNOWN`, never `KEEP`.

## 10. Closure

The hill climb is closed when no remaining single-layer proposal survives the keep gate, or the run
budget is exhausted. The final baseline digest and the full keep/reject log become the run's
authoritative record. Benchmark execution and estate liveness remain separate: `NOT_RUN` / `UNPROVEN`
until independently probed.
