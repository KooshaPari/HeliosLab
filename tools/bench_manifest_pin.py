"""Stdlib-only pinned-manifest generator for the benchmark task set.

Reads repo-local sanitized fixtures only. Never reads raw prompts, secrets,
home paths, or network state. No benchmark execution occurs here.
"""

import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE_FIXTURE = REPO / "fixtures" / "derived_human_only_contract.json"
CONTRACT_FIXTURE = REPO / "tests" / "fixtures" / "task_generation_contract.json"
ROUTE_FIXTURE = REPO / "tests" / "fixtures" / "experiment_matrix_contract.json"
EMITTER_SCHEMA = REPO / "docs" / "benchora_compare_schema.json"

NINE_MANIFEST_FIELDS = (
    "task_set_digest",
    "split_digest",
    "source_counts",
    "generator_commit",
    "repo_commits",
    "harness_build_ids",
    "router_allowlist",
    "seed",
    "emitter_schema",
)
TEN_TASK_FIELDS = (
    "task_id",
    "theme_id",
    "difficulty_band",
    "required_tool_family",
    "host_class",
    "harness_class",
    "success_predicate",
    "failure_signature",
    "source_record_digest",
    "split",
    "overlap_group",
)
BANNED_KEYS = {"prompt", "raw_prompt", "source_text", "message", "body", "content"}
SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{12,}"),
    re.compile(r"ghp_[A-Za-z0-9]{12,}"),
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{12,}", re.IGNORECASE),
    re.compile(r"/Users/[^/\s]+", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\\\Users\\\\[^\\\\\s]+", re.IGNORECASE),
)


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _canonical(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _digest(payload):
    return hashlib.sha256(_canonical(payload).encode("ascii")).hexdigest()


def _git(*args):
    result = subprocess.run(
        ("git", "-C", str(REPO)) + args,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("git command failed: {0}".format(" ".join(args)))
    return result.stdout.strip()


def _validate_counts(source, contract):
    expected = _read_json(contract)["source_counts"]
    actual = source["source_counts"]
    if actual != expected:
        raise ValueError("source_counts mismatch")
    if sum(actual["host_counts"].values()) != actual["n"]:
        raise ValueError("host count sum mismatch")
    if sum(actual["harness_counts"].values()) != actual["n"]:
        raise ValueError("harness count sum mismatch")
    if actual["parse_errors"] or actual["schema_error_count"]:
        raise ValueError("parse/schema error count is non-zero")
    return actual


def _source_digest(index, theme, host, harness):
    return hashlib.sha256(
        ("human-only-20261207|{0}|{1}|{2}|{3}".format(index, theme, host, harness)).encode("ascii")
    ).hexdigest()


def _harness_build_ids():
    """Explicit empty pins: no local harness build was measured in this lane."""
    return {
        "codex": "UNPROVEN-not-pinned",
        "kcode": "UNPROVEN-not-pinned",
        "cursor": "UNPROVEN-not-pinned",
        "jcode": "UNPROVEN-not-pinned",
    }


def build_task_set(seed=20261208):
    """Derive deterministic structured tasks from the sanitized fixture."""
    source = _read_json(SOURCE_FIXTURE)
    counts = _validate_counts(source, CONTRACT_FIXTURE)
    tasks = []
    idx = 0
    themes = source["themes"]
    hosts = source["host_classes"]
    harnesses = source["harness_classes"]
    difficulties = source["difficulty_bands"]
    tool_families = source["tool_families"]
    predicates = source["success_predicates"]
    signatures = source["failure_signatures"]
    for theme_no, theme in enumerate(themes):
        for host in hosts:
            for harness in harnesses:
                # Thin-stratum rule: desk appears once, never over-weighted.
                if host == "desk" and (theme_no or harness != "codex"):
                    continue
                difficulty = difficulties[(idx + theme_no) % len(difficulties)]
                tool = tool_families[(idx * 3 + theme_no) % len(tool_families)]
                # ~15% heuristic-replicated families; never independent samples.
                overlap_group = (
                    "og-{0}".format(theme)
                    if (idx + seed) % 7 == 0
                    else None
                )
                source_digest = _source_digest(idx, theme, host, harness)
                split = "holdout-sealed" if (idx * 7 + seed) % 5 == 0 else "dev"
                tasks.append({
                    "task_id": hashlib.sha256(
                        ("{0}|{1}".format(seed, source_digest)).encode("ascii")
                    ).hexdigest()[:24],
                    "theme_id": theme,
                    "difficulty_band": difficulty,
                    "required_tool_family": tool,
                    "host_class": host,
                    "harness_class": harness,
                    "success_predicate": predicates[theme_no],
                    "failure_signature": signatures[theme_no],
                    "source_record_digest": source_digest,
                    "split": split,
                    "overlap_group": overlap_group,
                })
                idx += 1
    ordered = sorted(tasks, key=lambda item: (item["task_id"], item["source_record_digest"]))
    task_set_digest = _digest(ordered)
    split_digest = _digest([
        (item["task_id"], item["split"], item["overlap_group"]) for item in ordered
    ])
    route = _read_json(ROUTE_FIXTURE)["route_allowlist"]
    manifest = {
        "task_set_digest": task_set_digest,
        "split_digest": split_digest,
        "source_counts": counts,
        "generator_commit": _git("rev-parse", "HEAD"),
        "repo_commits": {
            "helioslab": _git("rev-parse", "HEAD"),
        },
        "harness_build_ids": _harness_build_ids(),
        "router_allowlist": {"provider": route["provider"], "ids": list(route["ids"])},
        "seed": seed,
        "emitter_schema": {
            "path": "docs/benchora_compare_schema.json",
            "digest": _digest(_read_json(EMITTER_SCHEMA)),
        },
    }
    return manifest, ordered


def scan_payload(payload):
    """Return zero-or-more scan match locations. Never returns matched values."""
    matches = []

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(key, str) and key.lower() in BANNED_KEYS:
                    matches.append("{0}.{1}:banned-key".format(path, key))
                walk(value, "{0}.{1}".format(path, key))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, "{0}[{1}]".format(path, index))
        elif isinstance(node, str):
            for pattern in SECRET_PATTERNS:
                if pattern.search(node):
                    matches.append("{0}:pattern-{1}".format(path, pattern.pattern[:12]))

    walk(payload, "$")
    return matches


def validate_output(manifest, tasks):
    errors = []
    for field in NINE_MANIFEST_FIELDS:
        if manifest.get(field) is None:
            errors.append("manifest.null.{0}".format(field))
    if scan_payload(manifest) or scan_payload(tasks):
        errors.append("scan.nonzero")
    for index, task in enumerate(tasks):
        for field in TEN_TASK_FIELDS:
            if field not in task:
                errors.append("task[{0}].missing.{1}".format(index, field))
        if task.get("split") not in {"dev", "holdout-sealed"}:
            errors.append("task[{0}].bad_split".format(index))
        if task.get("theme_id") not in {"T1", "T2", "T3", "T4", "T5", "T6"}:
            errors.append("task[{0}].bad_theme".format(index))
    if not any(task["overlap_group"] for task in tasks):
        errors.append("overlap_group.absent")
    if len({task["task_id"] for task in tasks}) != len(tasks):
        errors.append("task_id.duplicate")
    return errors


def write_output(output_dir, seed=20261208):
    manifest, tasks = build_task_set(seed)
    errors = validate_output(manifest, tasks)
    if errors:
        raise RuntimeError("generation validation failed: {0}".format(",".join(errors)))
    target = Path(output_dir).resolve()
    if not str(target).startswith(str(REPO.resolve())):
        raise ValueError("output_dir must be inside the repository")
    target.mkdir(parents=True, exist_ok=True)
    (target / "pinned_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (target / "task_records.json").write_text(
        json.dumps(tasks, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest, tasks


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate the pinned benchmark manifest and tasks")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args()
    manifest, tasks = write_output(args.output_dir, args.seed)
    print("task_set_digest={0}".format(manifest["task_set_digest"]))
    print("split_digest={0}".format(manifest["split_digest"]))
    print("task_count={0}".format(len(tasks)))


if __name__ == "__main__":
    main()
