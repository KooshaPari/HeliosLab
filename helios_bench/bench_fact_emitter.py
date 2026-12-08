"""Deterministic fact-row and trace-span emitter for the pinned benchmark set.

This module is stdlib-only and read-only with respect to datasets. It derives
structured, sanitized rows from the already pinned manifest/tasks produced by
``tools/bench_manifest_pin.py``. No benchmark is executed here: no harness,
model, network, credential or subprocess side effects are performed.

Free-form task/prompt text is never read. Only stable task identities, digests
and enumerated structured fields are emitted.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

REPO = Path(__file__).resolve().parents[1]
Pinned = tuple[Mapping[str, Any], Sequence[Mapping[str, Any]]]

BANNED_KEYS = frozenset(
    {"prompt", "raw_prompt", "source_text", "message", "body", "content"}
)
CREDENTIAL_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{12,}"),
    re.compile(r"ghp_[A-Za-z0-9]{12,}"),
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{12,}", re.IGNORECASE),
    re.compile(r"/Users/[^/\s]+", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\\\Users\\\\[^\\\\\s]+", re.IGNORECASE),
)

FACT_ROW_FIELDS = (
    "row_id",
    "row_type",
    "task_id",
    "source_record_digest",
    "theme_id",
    "split",
    "overlap_group",
    "difficulty_band",
    "required_tool_family",
    "host_class",
    "harness_class",
    "success_predicate",
    "failure_signature",
    "task_set_digest",
    "split_digest",
    "generator_commit",
    "seed",
    "emitter_schema_digest",
    "emission_index",
)
TRACE_SPAN_FIELDS = (
    "span_id",
    "span_type",
    "trace_id",
    "task_id",
    "source_record_digest",
    "parent_span_id",
    "sequence",
    "host_class",
    "harness_class",
    "split",
    "overlap_group",
    "task_set_digest",
    "split_digest",
)
EXPECTED_SOURCE_COUNTS = {
    "n": 609,
    "parse_errors": 0,
    "schema_error_count": 0,
    "real_failures": 198,
    "annoyance_marker_true": 146,
    "host_counts": {"mac": 458, "nixos": 150, "desk": 1},
    "harness_counts": {"codex": 201, "kcode": 153, "cursor": 150, "jcode": 105},
}
# The dataset of record has 609 source records; the pinned generator emits
# 49 structured tasks (6 themes x 2 full hosts x 4 harnesses + 1 thin desk).
EXPECTED_TASK_COUNT = 49


def _canonical(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _digest(payload: Any) -> str:
    return hashlib.sha256(_canonical(payload).encode("ascii")).hexdigest()


def _scan_text(node: Any, path: str = "$") -> list[str]:
    """Return match locations only, never the matched values."""
    matches: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(key, str) and key.lower() in BANNED_KEYS:
                matches.append("{0}.{1}:banned-key".format(path, key))
            matches.extend(_scan_text(value, "{0}.{1}".format(path, key)))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            matches.extend(_scan_text(value, "{0}[{1}]".format(path, index)))
    elif isinstance(node, str):
        for pattern in CREDENTIAL_PATTERNS:
            if pattern.search(node):
                matches.append("{0}:pattern".format(path))
    return matches


def load_pinned(output_dir: str | Path) -> Pinned:
    """Load pinned manifest/tasks from ``output_dir`` without running generation."""
    target = Path(output_dir).resolve()
    manifest = json.loads((target / "pinned_manifest.json").read_text(encoding="utf-8"))
    tasks = json.loads((target / "task_records.json").read_text(encoding="utf-8"))
    return manifest, tasks


def validate_pinned(manifest: Mapping[str, Any], tasks: Sequence[Mapping[str, Any]]) -> None:
    """Fail closed if the pinned inputs drift or carry forbidden content."""
    if manifest.get("source_counts") != EXPECTED_SOURCE_COUNTS:
        raise ValueError("source-count-mismatch")
    expected_task_count = EXPECTED_TASK_COUNT
    if len(tasks) != expected_task_count:
        raise ValueError("task-count-mismatch")
    ids = [task.get("task_id") for task in tasks]
    if len(set(ids)) != len(ids) or any(not isinstance(item, str) for item in ids):
        raise ValueError("task-id-duplicate-or-missing")
    digests = [task.get("source_record_digest") for task in tasks]
    if len(set(digests)) != len(digests) or any(not isinstance(item, str) for item in digests):
        raise ValueError("source-digest-duplicate-or-missing")
    for field in ("task_set_digest", "split_digest", "generator_commit", "seed"):
        if manifest.get(field) is None:
            raise ValueError("manifest-missing-field:{0}".format(field))
    schema = manifest.get("emitter_schema")
    if not isinstance(schema, dict) or not schema.get("digest"):
        raise ValueError("manifest-missing-field:emitter_schema.digest")
    if _scan_text(manifest) or _scan_text(tasks):
        raise ValueError("forbidden-pinned-content")


def _sorted_tasks(tasks: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(
        tasks,
        key=lambda task: (str(task["task_id"]), str(task["source_record_digest"])),
    )


def _trace_id(manifest: Mapping[str, Any], task: Mapping[str, Any]) -> str:
    return _digest(
        [
            manifest["task_set_digest"],
            manifest["split_digest"],
            task["task_id"],
        ]
    )[:32]


def emit_fact_rows(manifest: Mapping[str, Any], tasks: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Emit one deterministic fact row per pinned task, sorted by stable identity."""
    validate_pinned(manifest, tasks)
    rows: list[dict[str, Any]] = []
    for index, task in enumerate(_sorted_tasks(tasks)):
        digest = str(task["source_record_digest"])
        rows.append(
            {
                "row_id": _digest(["fact", str(manifest["task_set_digest"]), digest])[:32],
                "row_type": "pinned-task-fact",
                "task_id": task["task_id"],
                "source_record_digest": digest,
                "theme_id": task["theme_id"],
                "split": task["split"],
                "overlap_group": task["overlap_group"],
                "difficulty_band": task["difficulty_band"],
                "required_tool_family": task["required_tool_family"],
                "host_class": task["host_class"],
                "harness_class": task["harness_class"],
                "success_predicate": task["success_predicate"],
                "failure_signature": task["failure_signature"],
                "task_set_digest": manifest["task_set_digest"],
                "split_digest": manifest["split_digest"],
                "generator_commit": manifest["generator_commit"],
                "seed": manifest["seed"],
                "emitter_schema_digest": manifest["emitter_schema"]["digest"],
                "emission_index": index,
            }
        )
    return rows


def emit_trace_spans(
    manifest: Mapping[str, Any], tasks: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """Emit deterministic root/child spans per pinned task. No runtime timing."""
    validate_pinned(manifest, tasks)
    spans: list[dict[str, Any]] = []
    for task in _sorted_tasks(tasks):
        digest = str(task["source_record_digest"])
        trace_id = _trace_id(manifest, task)
        root_id = _digest(["span", trace_id, "root"])[:32]
        child_id = _digest(["span", trace_id, "child"])[:32]
        common = {
            "trace_id": trace_id,
            "task_id": task["task_id"],
            "source_record_digest": digest,
            "task_set_digest": manifest["task_set_digest"],
            "split_digest": manifest["split_digest"],
            "host_class": task["host_class"],
            "harness_class": task["harness_class"],
            "split": task["split"],
            "overlap_group": task["overlap_group"],
        }
        spans.append(
            dict(common, span_id=root_id, span_type="fact-emission", parent_span_id=None, sequence=0)
        )
        spans.append(
            dict(common, span_id=child_id, span_type="fact-row", parent_span_id=root_id, sequence=1)
        )
    return spans


def emit(manifest: Mapping[str, Any], tasks: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return a complete, deterministic fact/trace payload for pinned tasks."""
    fact_rows = emit_fact_rows(manifest, tasks)
    trace_spans = emit_trace_spans(manifest, tasks)
    if _scan_text(fact_rows) or _scan_text(trace_spans):
        raise ValueError("forbidden-emitted-content")
    return {
        "emitter": "helios_bench.bench_fact_emitter",
        "emitter_version": 1,
        "task_count": len(fact_rows),
        "fact_rows": fact_rows,
        "trace_spans": trace_spans,
    }


def write_payload(payload: Mapping[str, Any], path: str | Path) -> Path:
    """Write canonical JSON deterministically to ``path``."""
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return target


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    manifest, tasks = load_pinned(args.input_dir)
    target = write_payload(emit(manifest, tasks), args.output)
    print("fact_rows={0}".format(len(json.loads(target.read_text(encoding="utf-8"))["fact_rows"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
