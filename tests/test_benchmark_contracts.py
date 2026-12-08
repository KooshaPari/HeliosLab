"""Executable benchmark contracts: red tests for the BDD/TDD slice.

These tests pin the five benchmark specification documents under
docs/sessions/20261207-benchmark-specs/ as executable contracts. The benchmark
contract implementation is intentionally absent: every implementation-backed
test fails through a helper with a clean assertion, never an import/syntax
error. Fixture-only tests verify that the expected contract fields exist.
"""

import importlib
import json
import re
from pathlib import Path

import unittest


REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
MODULE_CANDIDATES = (
    "src.helios_bench.benchmark_contracts",
    "helios_bench.benchmark_contracts",
)
BANNED_FIELDS = {"prompt", "raw_prompt", "source_text", "message", "body", "content"}
CREDENTIAL_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{12,}"),
    re.compile(r"ghp_[A-Za-z0-9]{12,}"),
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{12,}", re.IGNORECASE),
)


class BenchmarkContractsTest(unittest.TestCase):
    def fixture(self, name):
        path = FIXTURES / name
        if not path.is_file():
            self.fail("missing expected fixture: {0}".format(path))
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            self.fail("unreadable fixture {0}: {1}".format(name, exc))

    def value(self, obj, *path):
        current = obj
        for key in path:
            if not isinstance(current, dict) or key not in current:
                dotted = ".".join(str(part) for part in path)
                self.fail("missing expected fixture field: {0}".format(dotted))
            current = current[key]
        return current

    def implementation(self):
        for name in MODULE_CANDIDATES:
            try:
                return importlib.import_module(name)
            except Exception as exc:
                last = "{0}: {1}".format(type(exc).__name__, exc)
        self.fail("missing/unusable implementation module benchmark_contracts: {0}".format(last))

    def symbol(self, name):
        module = self.implementation()
        if not hasattr(module, name):
            self.fail("missing implementation symbol: {0}".format(name))
        func = getattr(module, name)
        if not callable(func):
            self.fail("implementation symbol is not callable: {0}".format(name))
        return func

    def walk_values(self, obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if isinstance(key, str) and key.lower() in BANNED_FIELDS:
                    self.fail("forbidden free-form field in fixture: {0}".format(key))
                yield from self.walk_values(value)
        elif isinstance(obj, list):
            for value in obj:
                yield from self.walk_values(value)
        elif isinstance(obj, str):
            yield obj

    def test_fixtures_have_no_raw_prompt_text_or_credential_shaped_values(self):
        for name in (
            "task_generation_contract.json",
            "experiment_matrix_contract.json",
            "hill_climb_contract.json",
        ):
            payload = self.fixture(name)
            for text in self.walk_values(payload):
                for pattern in CREDENTIAL_PATTERNS:
                    if pattern.search(text):
                        self.fail("credential-shaped value in {0}".format(name))

    def test_source_count_fixture_invariants(self):
        counts = self.value(self.fixture("task_generation_contract.json"), "source_counts")
        self.assertEqual(counts["n"], 609)
        self.assertEqual(counts["parse_errors"], 0)
        self.assertEqual(counts["schema_error_count"], 0)
        self.assertEqual(sum(counts["host_counts"].values()), counts["n"])
        self.assertEqual(sum(counts["harness_counts"].values()), counts["n"])

    def test_route_allowlist_fixture_is_exactly_approved_ids(self):
        allow = self.value(self.fixture("experiment_matrix_contract.json"), "route_allowlist")
        self.assertEqual(allow["provider"], "OpenCode Go")
        self.assertEqual(set(allow["ids"]), {"hy4-flash", "iceman-contributor-free"})

    def test_holdout_fixture_is_sealed_and_dev_only_for_tuning(self):
        split = self.value(self.fixture("task_generation_contract.json"), "split")
        self.assertIs(split["sealed"], True)
        self.assertEqual(split["tuning_split"], "dev")
        self.assertEqual(set(split["allowed_values"]), {"dev", "holdout-sealed"})

    def test_hill_climb_fixture_requires_bootstrap_and_full_gates(self):
        keep = self.value(self.fixture("hill_climb_contract.json"), "keep_rule")
        bootstrap = keep["paired_bootstrap"]
        self.assertIs(bootstrap["required"], True)
        self.assertEqual(bootstrap["resample_unit"], "overlap_group")
        self.assertGreaterEqual(bootstrap["min_iterations"], 10000)
        self.assertEqual(bootstrap["p_two_sided_lt"], 0.05)
        self.assertEqual(keep["all_gates_pass_rate"], 1.0)

    # Task generation contracts.

    def test_task_theme_taxonomy_matches_spec(self):
        expected = self.value(self.fixture("task_generation_contract.json"), "theme_taxonomy")
        self.assertEqual(self.symbol("task_theme_taxonomy")(), expected)

    def test_task_split_contract_is_sealed(self):
        expected = self.value(self.fixture("task_generation_contract.json"), "split")
        actual = self.symbol("task_split_contract")()
        self.assertIs(actual["sealed"], expected["sealed"])
        self.assertEqual(set(actual["allowed_values"]), set(expected["allowed_values"]))

    def test_source_counts_match_dataset_of_record(self):
        expected = self.value(self.fixture("task_generation_contract.json"), "source_counts")
        self.assertEqual(self.symbol("source_counts")(), expected)

    def test_sanitization_contract_forbids_raw_text_and_secrets(self):
        expected = self.value(self.fixture("task_generation_contract.json"), "sanitization")
        self.assertEqual(self.symbol("sanitization_contract")(), expected)

    # Experiment matrix and runbook contracts.

    def test_minimum_five_trials_per_cell(self):
        expected = self.value(
            self.fixture("experiment_matrix_contract.json"),
            "trial_contract",
            "min_trials_per_cell",
        )
        self.assertGreaterEqual(self.symbol("trial_contract")()["min_trials_per_cell"], expected)

    def test_concurrency_levels_are_one_five_twenty(self):
        expected = self.value(
            self.fixture("experiment_matrix_contract.json"),
            "trial_contract",
            "concurrency_levels",
        )
        self.assertEqual(set(self.symbol("concurrency_levels")()), set(expected))

    def test_randomized_order_is_enabled(self):
        expected = self.value(
            self.fixture("experiment_matrix_contract.json"),
            "trial_contract",
            "randomized_order",
        )
        self.assertIs(self.symbol("randomized_order_enabled")(), expected)

    def test_cache_axis_covers_cold_and_warm(self):
        expected = self.value(
            self.fixture("experiment_matrix_contract.json"),
            "trial_contract",
            "cache_axis",
        )
        self.assertEqual(set(self.symbol("cache_axis")()), set(expected))

    def test_route_allowlist_matches_open_code_go_ids(self):
        expected = self.value(self.fixture("experiment_matrix_contract.json"), "route_allowlist")
        self.assertEqual(self.symbol("route_allowlist")(), expected)

    def test_result_rows_carry_all_required_columns(self):
        expected = self.value(
            self.fixture("experiment_matrix_contract.json"), "result_row_columns_minimum"
        )
        self.assertEqual(self.symbol("result_row_columns_minimum")(), expected)

    # Hill-climb keep/reject contracts.

    def test_paired_bootstrap_gate_requires_cluster_resampling(self):
        expected = self.value(
            self.fixture("hill_climb_contract.json"), "keep_rule", "paired_bootstrap"
        )
        actual = self.symbol("paired_bootstrap_gate")()
        self.assertEqual(actual, expected)

    def test_all_gates_must_pass_on_every_holdout_trial(self):
        expected = self.value(self.fixture("hill_climb_contract.json"), "keep_rule")
        actual = self.symbol("keep_rule")()
        self.assertEqual(actual["all_gates_pass_rate"], expected["all_gates_pass_rate"])
        self.assertIs(actual["no_partial_keeps"], expected["no_partial_keeps"])

    def test_explicit_gate_names_are_present(self):
        expected = self.value(
            self.fixture("hill_climb_contract.json"), "keep_rule", "gate_names"
        )
        self.assertEqual(set(self.symbol("gate_names")()), set(expected))

    def test_fast_fails_never_enter_latency_gates(self):
        expected = self.value(
            self.fixture("hill_climb_contract.json"),
            "keep_rule",
            "fast_fail_excluded_from_latency",
        )
        self.assertIs(self.symbol("fast_fail_excluded_from_latency")(), expected)


if __name__ == "__main__":
    unittest.main()
