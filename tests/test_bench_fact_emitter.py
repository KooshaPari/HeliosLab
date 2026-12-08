"""Focused stdlib tests for the deterministic pinned benchmark fact emitter.

These tests never execute a benchmark, harness, model, network call or
subprocess. The only generation used is the repo-local pinned-manifest builder
already present at ``tools/bench_manifest_pin.py``.
"""

from __future__ import annotations

import ast
import json
import socket
import subprocess
import sys
import unittest
import urllib.request
from pathlib import Path
from typing import Any
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import bench_manifest_pin as pin  # noqa: E402
from helios_bench import bench_fact_emitter as emitter  # noqa: E402

FORBIDDEN_IMPORT_ROOTS = {
    "socket",
    "urllib",
    "http",
    "requests",
    "httpx",
    "asyncio",
    "multiprocessing",
    "shutil",
    "ctypes",
}
FORBIDDEN_CALLS = {"system", "popen", "exec", "spawn", "fork", "urlopen", "create_connection"}


class BenchFactEmitterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest, cls.tasks = pin.build_task_set()

    def payload(self, tasks: Any = None) -> dict[str, Any]:
        return emitter.emit(self.manifest, self.tasks if tasks is None else tasks)

    def test_deterministic_output_ordering_under_input_reordering(self) -> None:
        first = json.dumps(self.payload(), sort_keys=True, separators=(",", ":"))
        second = json.dumps(self.payload(), sort_keys=True, separators=(",", ":"))
        reversed_payload = self.payload(list(reversed(self.tasks)))
        third = json.dumps(reversed_payload, sort_keys=True, separators=(",", ":"))
        self.assertEqual(first, second)
        self.assertEqual(first, third)
        keys = [
            (row["task_id"], row["source_record_digest"])
            for row in reversed_payload["fact_rows"]
        ]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(
            [row["emission_index"] for row in reversed_payload["fact_rows"]],
            list(range(len(keys))),
        )
        spans = reversed_payload["trace_spans"]
        self.assertEqual([span["sequence"] for span in spans], [0, 1] * len(keys))

    def test_exact_task_and_manifest_counts_from_pinned_source(self) -> None:
        payload = self.payload()
        expected_counts = {
            "n": 609,
            "parse_errors": 0,
            "schema_error_count": 0,
            "real_failures": 198,
            "annoyance_marker_true": 146,
            "host_counts": {"mac": 458, "nixos": 150, "desk": 1},
            "harness_counts": {"codex": 201, "kcode": 153, "cursor": 150, "jcode": 105},
        }
        self.assertEqual(self.manifest["source_counts"], expected_counts)
        self.assertEqual(len(self.tasks), emitter.EXPECTED_TASK_COUNT)
        self.assertEqual(len(pin.NINE_MANIFEST_FIELDS), 9)
        self.assertEqual(len(pin.TEN_TASK_FIELDS), 11)
        self.assertEqual(payload["task_count"], emitter.EXPECTED_TASK_COUNT)
        self.assertEqual(len(payload["fact_rows"]), emitter.EXPECTED_TASK_COUNT)
        self.assertEqual(len(payload["trace_spans"]), emitter.EXPECTED_TASK_COUNT * 2)
        self.assertEqual(payload["fact_rows"][0]["task_set_digest"], self.manifest["task_set_digest"])
        self.assertEqual(payload["fact_rows"][0]["split_digest"], self.manifest["split_digest"])

    def test_no_raw_prompt_text_or_credential_shaped_values(self) -> None:
        payload = self.payload()
        self.assertEqual(emitter._scan_text(payload), [])
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=True)
        self.assertNotIn("raw_prompt", serialized)
        self.assertNotIn("source_text", serialized)
        for banned in ("prompt", "message", "body", "content"):
            self.assertNotIn('"{0}":'.format(banned), serialized)
        for task in self.tasks:
            self.assertNotIn("prompt", task)
        self.assertEqual(sum(1 for span in payload["trace_spans"] if span["span_type"] == "fact-row"), emitter.EXPECTED_TASK_COUNT)

    def test_required_fact_row_fields_present(self) -> None:
        payload = self.payload()
        for row in payload["fact_rows"]:
            for field in emitter.FACT_ROW_FIELDS:
                self.assertIn(field, row)
            self.assertEqual(set(row), set(emitter.FACT_ROW_FIELDS))
            self.assertEqual(row["row_type"], "pinned-task-fact")
            self.assertIsInstance(row["emission_index"], int)
            self.assertIn(row["split"], {"dev", "holdout-sealed"})
        self.assertEqual(len({row["row_id"] for row in payload["fact_rows"]}), emitter.EXPECTED_TASK_COUNT)

    def test_required_trace_span_fields_present(self) -> None:
        payload = self.payload()
        for span in payload["trace_spans"]:
            for field in emitter.TRACE_SPAN_FIELDS:
                self.assertIn(field, span)
            self.assertEqual(set(span), set(emitter.TRACE_SPAN_FIELDS))
            self.assertIn(span["span_type"], {"fact-emission", "fact-row"})
            self.assertIsInstance(span["sequence"], int)
        self.assertEqual(len({span["span_id"] for span in payload["trace_spans"]}), emitter.EXPECTED_TASK_COUNT * 2)
        roots = [span for span in payload["trace_spans"] if span["sequence"] == 0]
        children = [span for span in payload["trace_spans"] if span["sequence"] == 1]
        self.assertEqual(len(roots), emitter.EXPECTED_TASK_COUNT)
        self.assertEqual(len(children), emitter.EXPECTED_TASK_COUNT)
        self.assertTrue(all(span["parent_span_id"] is None for span in roots))
        self.assertTrue(
            all(
                child["parent_span_id"] in {root["span_id"] for root in roots}
                for child in children
            )
        )

    def test_no_benchmark_model_or_network_side_effects(self) -> None:
        source = Path(emitter.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name.split(".")[0], FORBIDDEN_IMPORT_ROOTS)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], FORBIDDEN_IMPORT_ROOTS)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, FORBIDDEN_CALLS)
            elif isinstance(node, ast.Attribute):
                self.assertNotIn(node.attr, FORBIDDEN_CALLS)
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("subprocess")):
            payload = self.payload()
        self.assertEqual(payload["emitter"], "helios_bench.bench_fact_emitter")
        self.assertEqual(payload["emitter_version"], 1)
        self.assertEqual(len(payload["fact_rows"]), emitter.EXPECTED_TASK_COUNT)

    def test_validate_pinned_fails_closed_on_drift(self) -> None:
        with self.assertRaises(ValueError):
            emitter.emit(self.manifest, list(self.tasks)[: emitter.EXPECTED_TASK_COUNT - 1])
        drifted = dict(self.manifest)
        drifted["source_counts"] = dict(self.manifest["source_counts"])
        drifted["source_counts"]["n"] = 608
        with self.assertRaises(ValueError):
            emitter.emit(drifted, self.tasks)


if __name__ == "__main__":
    unittest.main()
