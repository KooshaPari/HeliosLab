"""Local closure test for the pinned-manifest generator.

Read-only against the dataset of record. Writes only to a caller-supplied
output directory inside the checkout. No benchmark is executed.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bench_manifest_pin as generator  # noqa: E402

EXPECTED_COUNTS = {
    "n": 609,
    "parse_errors": 0,
    "schema_error_count": 0,
    "real_failures": 198,
    "annoyance_marker_true": 146,
    "host_counts": {"mac": 458, "nixos": 150, "desk": 1},
    "harness_counts": {"codex": 201, "kcode": 153, "cursor": 150, "jcode": 105},
}


def main():
    if len(sys.argv) != 2:
        print("usage: python3 tools/bench_manifest_closure_test.py <output-dir>")
        return 2
    out_dir = Path(sys.argv[1])
    manifest, tasks = generator.write_output(out_dir)
    on_disk_manifest = json.loads((out_dir / "pinned_manifest.json").read_text(encoding="utf-8"))
    on_disk_tasks = json.loads((out_dir / "task_records.json").read_text(encoding="utf-8"))
    problems = []
    for field in generator.NINE_MANIFEST_FIELDS:
        if on_disk_manifest.get(field) is None:
            problems.append("null-manifest-field:{0}".format(field))
    if on_disk_manifest["source_counts"] != EXPECTED_COUNTS:
        problems.append("source-count-mismatch")
    for index, task in enumerate(on_disk_tasks):
        for field in generator.TEN_TASK_FIELDS:
            if field not in task:
                problems.append("task[{0}]-missing:{1}".format(index, field))
    matches = generator.scan_payload(on_disk_manifest) + generator.scan_payload(on_disk_tasks)
    if matches:
        problems.append("scan-matches:{0}".format(len(matches)))
    if manifest != on_disk_manifest or tasks != on_disk_tasks:
        problems.append("on-disk-drift")
    print("closure.output_dir={0}".format(out_dir))
    print("closure.manifest_fields_non_null={0}".format(len(generator.NINE_MANIFEST_FIELDS)))
    print("closure.count_fields={0}".format(len(EXPECTED_COUNTS)))
    print("closure.task_count={0}".format(len(on_disk_tasks)))
    print("closure.task_fields_checked={0}".format(len(generator.TEN_TASK_FIELDS)))
    print("closure.scan_matches={0}".format(len(matches)))
    print("closure.problems={0}".format(",".join(problems) if problems else "none"))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
