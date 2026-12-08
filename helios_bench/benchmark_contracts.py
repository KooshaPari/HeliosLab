"""Executable benchmark contracts derived from the 2026-12-07 specifications.

The functions return the structured, sanitized contract values pinned by the
fixtures. They deliberately emit no raw prompt text, no secrets, no raw home
paths, and no network or liveness claims.
"""

from copy import deepcopy
from typing import Any


_TASK_GENERATION: dict[str, Any] = {
    "source_counts": {
        "n": 609,
        "parse_errors": 0,
        "schema_error_count": 0,
        "real_failures": 198,
        "annoyance_marker_true": 146,
        "host_counts": {"mac": 458, "nixos": 150, "desk": 1},
        "harness_counts": {"codex": 201, "kcode": 153, "cursor": 150, "jcode": 105},
    },
    "theme_taxonomy": {
        "T1": "repeated ask",
        "T2": "unclosed loop",
        "T3": "needless gate",
        "T4": "memory lapse",
        "T5": "host/path friction",
        "T6": "false completion",
    },
    "sanitization": {
        "forbidden_free_form_fields": [
            "prompt",
            "raw_prompt",
            "source_text",
            "message",
            "body",
        ],
        "forbidden_secret_pattern_ids": [
            "api_key",
            "token",
            "password",
            "oauth_secret",
            "private_url",
            "credential_shaped_string",
        ],
        "raw_text_leak_scan_must_be_zero": True,
    },
    "split": {
        "sealed": True,
        "allowed_values": ["dev", "holdout-sealed"],
        "tuning_split": "dev",
        "evaluator_only_open": True,
    },
}

_EXPERIMENT_MATRIX: dict[str, Any] = {
    "trial_contract": {
        "min_trials_per_cell": 5,
        "concurrency_levels": [1, 5, 20],
        "randomized_order": True,
        "cache_axis": ["cold", "warm"],
        "seed_recorded": True,
    },
    "route_allowlist": {
        "provider": "OpenCode Go",
        "ids": ["hy4-flash", "iceman-contributor-free"],
        "forbidden": ["deepseek", "openai-default"],
    },
    "result_row_columns_minimum": [
        "dataset_digest",
        "split_digest",
        "task_id",
        "overlap_group",
        "harness",
        "router",
        "model",
        "tools",
        "context",
        "git_mode",
        "host",
        "cache_state",
        "concurrency",
        "trial_index",
        "classification",
        "gate_result",
        "e2e_ms",
        "ttfb_ms",
        "cost",
        "trace_id",
    ],
}

_HILL_CLIMB: dict[str, Any] = {
    "paired_bootstrap": {
        "required": True,
        "resample_unit": "overlap_group",
        "min_iterations": 10000,
        "p_two_sided_lt": 0.05,
        "ci_required": True,
        "cluster_count_required": True,
        "seed_required": True,
    },
    "all_gates_pass_rate": 1.0,
    "gate_names": [
        "success_predicate",
        "sanitization",
        "allowlist",
        "metric_completeness",
        "secret_scan",
        "raw_text_leak_scan",
    ],
    "fast_fail_excluded_from_latency": True,
    "no_partial_keeps": True,
}


def task_theme_taxonomy() -> dict[str, str]:
    """Return the six sanitized task themes from TASK_GENERATION_SPEC."""
    return deepcopy(_TASK_GENERATION["theme_taxonomy"])


def task_split_contract() -> dict[str, Any]:
    """Return the sealed dev/holdout split contract."""
    return deepcopy(_TASK_GENERATION["split"])


def source_counts() -> dict[str, Any]:
    """Return the dataset-of-record counts and consistency fields."""
    return deepcopy(_TASK_GENERATION["source_counts"])


def sanitization_contract() -> dict[str, Any]:
    """Return the forbidden-field and secret-pattern identifier contract."""
    return deepcopy(_TASK_GENERATION["sanitization"])


def trial_contract() -> dict[str, Any]:
    """Return the minimum per-cell trial contract."""
    return deepcopy(_EXPERIMENT_MATRIX["trial_contract"])


def concurrency_levels() -> list[int]:
    """Return the concurrence levels used in the reliability screen."""
    return deepcopy(_EXPERIMENT_MATRIX["trial_contract"]["concurrency_levels"])


def randomized_order_enabled() -> bool:
    """Report whether trial order randomization is required."""
    return _EXPERIMENT_MATRIX["trial_contract"]["randomized_order"]


def cache_axis() -> list[str]:
    """Return the cold/warm cache axis."""
    return deepcopy(_EXPERIMENT_MATRIX["trial_contract"]["cache_axis"])


def route_allowlist() -> dict[str, Any]:
    """Return the approved provider and route identifiers."""
    return deepcopy(_EXPERIMENT_MATRIX["route_allowlist"])


def result_row_columns_minimum() -> list[str]:
    """Return the minimum columns each result row must carry."""
    return deepcopy(_EXPERIMENT_MATRIX["result_row_columns_minimum"])


def paired_bootstrap_gate() -> dict[str, Any]:
    """Return the overlap-group paired bootstrap gate."""
    return deepcopy(_HILL_CLIMB["paired_bootstrap"])


def keep_rule() -> dict[str, Any]:
    """Return the keep/reject gate rates and partial-keep prohibition."""
    return deepcopy(
        {
            "all_gates_pass_rate": _HILL_CLIMB["all_gates_pass_rate"],
            "no_partial_keeps": _HILL_CLIMB["no_partial_keeps"],
        }
    )


def gate_names() -> list[str]:
    """Return the named gates that must all pass on every holdout trial."""
    return deepcopy(_HILL_CLIMB["gate_names"])


def fast_fail_excluded_from_latency() -> bool:
    """Report whether fast-fail trials are excluded from latency gates."""
    return _HILL_CLIMB["fast_fail_excluded_from_latency"]
