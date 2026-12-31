"""Unit tests for YAML test descriptions.

These tests run offline. They do not start tmux or talk to hardware.
"""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.test_descriptions import (  # noqa: E402
    DescriptionError,
    DescriptionModifier,
    load_descriptions,
    main,
)


VALID_ITEM = """\
  - id: demo.id
    suite: Boot
    test: NUCLEO Reports Boot And Ready
    purpose: Proves the pane contains the expected line.
    tags: [smoke]
    requirements: []
    hardware: ["none"]
    duration_s: null
    destructive: false
    preconditions: []
    evidence: ["a log line"]
"""


def _write(directory, name, text):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class LoadDescriptionsTest(unittest.TestCase):
    def test_mapping_catalog_returns_one_normalized_entry(self):
        # Breaks if a `tests:` catalog is dropped, mistyped, or not normalized.
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", "tests:\n" + VALID_ITEM)
            loaded = load_descriptions(path)
        self.assertEqual(
            loaded,
            [
                {
                    "id": "demo.id",
                    "suite": "Boot",
                    "test": "NUCLEO Reports Boot And Ready",
                    "purpose": "Proves the pane contains the expected line.",
                    "tags": ["smoke"],
                    "requirements": [],
                    "hardware": ["none"],
                    "duration_s": None,
                    "destructive": False,
                    "preconditions": [],
                    "evidence": ["a log line"],
                }
            ],
        )

    def test_bare_list_is_accepted(self):
        # Breaks if a one-suite file (a bare list) is rejected.
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "suite.yaml", VALID_ITEM)
            loaded = load_descriptions(path)
        self.assertEqual(loaded[0]["id"], "demo.id")
        self.assertEqual(loaded[0]["duration_s"], None)

    def test_unknown_key_names_file_and_test(self):
        text = "tests:\n" + VALID_ITEM.replace(
            "evidence: [\"a log line\"]",
            "evidence: [\"a log line\"]\n    owner: someone",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", text)
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        message = str(caught.exception)
        self.assertIn(path, message)
        self.assertIn("demo.id", message)
        self.assertIn("unknown keys: owner", message)

    def test_missing_required_key_names_file_and_item(self):
        text = "tests:\n" + "\n".join(
            line for line in VALID_ITEM.splitlines() if not line.startswith("    purpose:")
        )
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", text + "\n")
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        message = str(caught.exception)
        self.assertIn(path, message)
        self.assertIn("demo.id", message)
        self.assertIn("missing required keys: purpose", message)

    def test_wrong_types_are_rejected(self):
        # Each case is a value the loader must not coerce into the field.
        cases = [
            ("tags: [smoke]", "tags: smoke", "tags: expected a list of non-empty strings"),
            ("tags: [smoke]", "tags: [1]", "tags: expected a list of non-empty strings"),
            ("duration_s: null", "duration_s: true", "duration_s: expected a non-negative number or null"),
            ("duration_s: null", "duration_s: -1", "duration_s: expected a non-negative number or null"),
            ("duration_s: null", 'duration_s: "10"', "duration_s: expected a non-negative number or null"),
            ("destructive: false", 'destructive: "false"', "destructive: expected a bool"),
            (
                "purpose: Proves the pane contains the expected line.",
                'purpose: ""',
                "purpose: expected a non-empty string",
            ),
            ("hardware: [\"none\"]", "hardware: [\"\"]", "hardware: expected a list of non-empty strings"),
        ]
        for old, new, expected in cases:
            text = "tests:\n" + VALID_ITEM.replace(old, new)
            with tempfile.TemporaryDirectory() as directory:
                path = _write(directory, "catalog.yaml", text)
                with self.assertRaises(DescriptionError) as caught:
                    load_descriptions(path)
            message = str(caught.exception)
            self.assertIn(path, message, message)
            self.assertIn("demo.id", message, message)
            self.assertIn(expected, message, message)

    def test_null_duration_and_numbers_are_kept(self):
        text = """\
tests:
  - id: a.zero
    suite: Boot
    test: Zero
    purpose: Takes no measured time.
    tags: []
    requirements: []
    hardware: []
    duration_s: 0
    destructive: false
    preconditions: []
    evidence: []
  - id: a.fraction
    suite: Boot
    test: Fraction
    purpose: Takes a second and a half.
    tags: []
    requirements: []
    hardware: []
    duration_s: 1.5
    destructive: false
    preconditions: []
    evidence: []
"""
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", text)
            loaded = load_descriptions(path)
        self.assertEqual(loaded[0]["duration_s"], 0)
        self.assertEqual(loaded[1]["duration_s"], 1.5)
        self.assertEqual(loaded[0]["hardware"], [])

    def test_duplicate_ids_are_rejected(self):
        text = "tests:\n" + VALID_ITEM + VALID_ITEM.replace(
            "test: NUCLEO Reports Boot And Ready",
            "test: Another Test",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", text)
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        message = str(caught.exception)
        self.assertIn(path, message)
        self.assertIn("duplicate id 'demo.id'", message)

    def test_duplicate_suite_and_test_are_rejected(self):
        text = "tests:\n" + VALID_ITEM + VALID_ITEM.replace("id: demo.id", "id: demo.other")
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", text)
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        message = str(caught.exception)
        self.assertIn(path, message)
        self.assertIn("demo.other", message)
        self.assertIn("duplicate test 'Boot :: NUCLEO Reports Boot And Ready'", message)

    def test_duplicate_yaml_key_names_file_and_line(self):
        text = "tests:\n" + VALID_ITEM.replace(
            "    suite: Boot\n",
            "    suite: Boot\n    suite: Other\n",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", text)
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        message = str(caught.exception)
        self.assertIn(path, message)
        self.assertIn("duplicate key 'suite'", message)

    def test_invalid_yaml_names_the_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", "tests: [\n")
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        self.assertIn(path, str(caught.exception))
        self.assertIn("invalid YAML", str(caught.exception))

    def test_missing_file_names_the_path(self):
        path = os.path.join(tempfile.gettempdir(), "no-such-catalog.yaml")
        with self.assertRaises(DescriptionError) as caught:
            load_descriptions(path)
        message = str(caught.exception)
        self.assertIn(path, message)
        self.assertIn("cannot read catalog", message)

    def test_empty_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", "")
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        self.assertIn("catalog is empty", str(caught.exception))

    def test_top_level_shape_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", "owner: someone\ntests: []\n")
            with self.assertRaises(DescriptionError) as caught:
                load_descriptions(path)
        self.assertIn("unknown keys: owner", str(caught.exception))


class ModifierTest(unittest.TestCase):
    def _catalog(self, directory):
        text = """\
tests:
  - id: boot.alpha
    suite: Boot
    test: Alpha
    purpose: Proves the pane contains the expected line.
    tags: [hil]
    requirements: [REQ-1]
    hardware: ["none"]
    duration_s: 10
    destructive: false
    preconditions: ["tmux is installed"]
    evidence: ["tests/tmux_output.log"]
  - id: boot.beta
    suite: Boot
    test: Beta
    purpose: Resets the board and checks the counter.
    tags: [board]
    requirements: []
    hardware: [nucleo]
    duration_s: null
    destructive: true
    preconditions: []
    evidence: ["reset log"]
  - id: can.alpha
    suite: Can
    test: Alpha
    purpose: Talks to a different suite that reuses the test name.
    tags: [can]
    requirements: []
    hardware: [can-adapter]
    duration_s: 1.5
    destructive: false
    preconditions: []
    evidence: []
"""
        return _write(directory, "catalog.yaml", text)

    def _suite(self):
        from robot.api import TestSuite

        root = TestSuite(name="Root")
        boot = root.suites.create(name="Boot")
        boot.tests.create(name="Alpha", doc="original", tags=["keep"])
        boot.tests.create(name="Gamma", doc="leave me", tags=["old"])
        beta = boot.tests.create(name="Beta", doc="original beta", tags=["keep"])
        can = root.suites.create(name="Can")
        can.tests.create(name="Alpha", doc="can original", tags=["wire"])
        return root, boot, can, beta

    def test_modifier_replaces_documentation_and_adds_tags(self):
        # Breaks if documentation is appended, replaced with only the purpose,
        # or if existing tags are dropped.
        with tempfile.TemporaryDirectory() as directory:
            modifier = DescriptionModifier(self._catalog(directory))
            root, boot, _can, _beta = self._suite()
            root.visit(modifier)
        alpha = boot.tests[0]
        self.assertEqual(
            alpha.doc,
            "\n".join(
                [
                    "boot.alpha",
                    "",
                    "Proves the pane contains the expected line.",
                    "",
                    "Requirements: REQ-1",
                    "Hardware: none",
                    "Duration: 10s",
                    "Destructive: no",
                    "Preconditions:",
                    "- tmux is installed",
                    "Evidence:",
                    "- tests/tmux_output.log",
                ]
            ),
        )
        self.assertEqual(set(alpha.tags), {"keep", "hil"})

    def test_destructive_tag_follows_the_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            modifier = DescriptionModifier(self._catalog(directory))
            root, boot, _can, beta = self._suite()
            root.visit(modifier)
        self.assertEqual(set(beta.tags), {"keep", "board", "destructive"})
        self.assertIn("Destructive: yes", beta.doc)
        self.assertIn("Duration: unknown", beta.doc)
        alpha = boot.tests[0]
        self.assertNotIn("destructive", set(alpha.tags))

    def test_other_suite_and_unknown_test_stay_unchanged(self):
        # Breaks if matching uses the test name alone, or the root suite name.
        with tempfile.TemporaryDirectory() as directory:
            modifier = DescriptionModifier(self._catalog(directory))
            root, boot, can, _beta = self._suite()
            root.visit(modifier)
        self.assertEqual(boot.tests[1].doc, "leave me")
        self.assertEqual(set(boot.tests[1].tags), {"old"})
        self.assertEqual(
            can.tests[0].doc,
            "\n".join(
                [
                    "can.alpha",
                    "",
                    "Talks to a different suite that reuses the test name.",
                    "",
                    "Requirements: none",
                    "Hardware: can-adapter",
                    "Duration: 1.5s",
                    "Destructive: no",
                    "Preconditions:",
                    "- none",
                    "Evidence:",
                    "- none",
                ]
            ),
        )
        self.assertEqual(set(can.tests[0].tags), {"wire", "can"})


class CheckCommandTest(unittest.TestCase):
    def test_non_string_keys_report_the_catalog_and_line(self):
        cases = [
            ("? [a, b]\n: value\n", 1),
            ("tests:\n  - id: demo.id\n    on: value\n", 3),
        ]
        with tempfile.TemporaryDirectory() as directory:
            for text, line in cases:
                with self.subTest(text=text):
                    path = _write(directory, "catalog.yaml", text)
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        code = main(["check", path, "unused.robot"])
                    self.assertEqual(code, 1)
                    self.assertEqual(
                        stderr.getvalue(),
                        f"{path}: expected a string key at line {line}\n",
                    )

    def test_directory_matches_child_suite_name(self):
        # Breaks if the folder name is used instead of the file's suite name.
        robot = "*** Test Cases ***\nNUCLEO Reports Boot And Ready\n    No Operation\n"
        catalog = "tests:\n" + VALID_ITEM
        with tempfile.TemporaryDirectory() as directory:
            suite_dir = os.path.join(directory, "suites")
            os.makedirs(suite_dir)
            _write(suite_dir, "boot.robot", robot)
            path = _write(directory, "catalog.yaml", catalog)
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(["check", path, suite_dir])
        self.assertEqual(code, 0, stdout.getvalue())
        self.assertEqual(stdout.getvalue(), "ok\n")

    def test_lists_missing_and_stale_entries(self):
        robot = (
            "*** Test Cases ***\n"
            "Only In Robot\n"
            "    No Operation\n"
            "Shared\n"
            "    No Operation\n"
        )
        catalog = """\
tests:
  - id: boot.shared
    suite: Boot
    test: Shared
    purpose: Still in the suite.
    tags: []
    requirements: []
    hardware: ["none"]
    duration_s: null
    destructive: false
    preconditions: []
    evidence: []
  - id: boot.gone
    suite: Boot
    test: Only In Catalog
    purpose: Removed from the suite.
    tags: []
    requirements: []
    hardware: ["none"]
    duration_s: null
    destructive: false
    preconditions: []
    evidence: []
"""
        with tempfile.TemporaryDirectory() as directory:
            robot_path = _write(directory, "boot.robot", robot)
            path = _write(directory, "catalog.yaml", catalog)
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = main(["check", path, robot_path])
        self.assertEqual(code, 1)
        self.assertEqual(
            stdout.getvalue(),
            "tests with no description:\n"
            "- Boot :: Only In Robot\n"
            "descriptions whose test no longer exists:\n"
            "- boot.gone: Boot :: Only In Catalog\n",
        )

    def test_invalid_catalog_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", "tests: {}\n")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(["check", path, "unused.robot"])
        self.assertEqual(code, 1)
        self.assertIn(path, stderr.getvalue())
        self.assertIn("tests: expected a list of test mappings", stderr.getvalue())

    def test_missing_robot_file_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "catalog.yaml", "tests: []\n")
            missing = os.path.join(directory, "missing.robot")
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = main(["check", path, missing])
        self.assertEqual(code, 1)
        self.assertIn(missing, stderr.getvalue())

    def test_module_check_command(self):
        # Breaks if `python -m src.test_descriptions check` stops working.
        robot = "*** Test Cases ***\nAlpha\n    No Operation\n"
        catalog = """\
tests:
  - id: boot.alpha
    suite: Boot
    test: Alpha
    purpose: Covers the module entry point.
    tags: []
    requirements: []
    hardware: ["none"]
    duration_s: null
    destructive: false
    preconditions: []
    evidence: []
"""
        with tempfile.TemporaryDirectory() as directory:
            robot_path = _write(directory, "boot.robot", robot)
            path = _write(directory, "catalog.yaml", catalog)
            proc = subprocess.run(
                [sys.executable, "-m", "src.test_descriptions", "check", path, robot_path],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "ok\n")

    def test_prerunmodifier_cli_sets_doc_and_tags(self):
        # Breaks if Robot Framework cannot load the file path as a modifier.
        robot = (
            "*** Test Cases ***\n"
            "Alpha Case Runs\n"
            "    [Documentation]    original\n"
            "    [Tags]    keep\n"
            "    No Operation\n"
        )
        catalog = """\
tests:
  - id: alpha.runs
    suite: Alpha Case
    test: Alpha Case Runs
    purpose: Applied through the pre-run modifier.
    tags: [hil]
    requirements: []
    hardware: ["none"]
    duration_s: 10
    destructive: true
    preconditions: []
    evidence: ["output.xml"]
"""
        with tempfile.TemporaryDirectory() as directory:
            robot_path = _write(directory, "alpha_case.robot", robot)
            catalog_path = _write(directory, "catalog.yaml", catalog)
            output = os.path.join(directory, "output.xml")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "robot",
                    "--prerunmodifier",
                    "src/test_descriptions.py:" + catalog_path,
                    "--dryrun",
                    "--output",
                    output,
                    "--log",
                    "NONE",
                    "--report",
                    "NONE",
                    "--console",
                    "quiet",
                    robot_path,
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            tree = ElementTree.parse(output)
        doc = tree.find(".//test/doc")
        tags = [element.text for element in tree.findall(".//test/tag")]
        self.assertIsNotNone(doc)
        self.assertIn("Applied through the pre-run modifier.", doc.text)
        self.assertIn("Duration: 10s", doc.text)
        self.assertIn("Destructive: yes", doc.text)
        self.assertIn("keep", tags)
        self.assertIn("hil", tags)
        self.assertIn("destructive", tags)


class ShippedCatalogTest(unittest.TestCase):
    def test_tmux_example_matches_the_robot_suite(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(
                [
                    "check",
                    str(ROOT / "examples" / "tmux_robot_test.yaml"),
                    str(ROOT / "tests" / "tmux_robot_test.robot"),
                ]
            )
        self.assertEqual(code, 0, stdout.getvalue())
        self.assertEqual(stdout.getvalue(), "ok\n")

    def test_kfsw_draft_catalog_loads(self):
        # Breaks if the draft catalog is not valid YAML of this schema.
        loaded = load_descriptions(ROOT / "examples" / "kfsw-hil.yaml")
        ids = [item["id"] for item in loaded]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreater(len(loaded), 0)


if __name__ == "__main__":
    unittest.main()
