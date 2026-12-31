"""Offline runner tests. The Robot suite sees only a stub tmux on PATH."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def _executable(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)


class RunnerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="runner test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.trace = self.root / "calls"

    def test_launcher_preserves_status_and_paths_from_another_directory(self):
        tests = self.root / "project" / "tests"
        tests.mkdir(parents=True)
        launcher = shutil.copy(TESTS / "run_test.sh", tests)
        stub = """printf '%s\\n' "$0" "$@" > "$TRACE"
exit "$STATUS"
"""
        for binary in (self.root / "robot", tests.parent / "venv" / "bin" / "robot"):
            _executable(binary, stub)
            for status in (0, 23):
                with self.subTest(binary=binary, status=status):
                    env = dict(
                        os.environ,
                        PATH=f"{self.root}:{os.environ['PATH']}",
                        TRACE=str(self.trace),
                        STATUS=str(status),
                    )
                    result = subprocess.run(
                        [launcher], cwd=self.root, env=env, check=False
                    )
                    self.assertEqual(result.returncode, status)
                    program, *args = self.trace.read_text(encoding="utf-8").splitlines()
                    self.assertEqual(Path(program).resolve(), binary)
                    self.assertEqual(
                        args,
                        [
                            "--outputdir",
                            str(tests),
                            str(tests / "tmux_robot_test.robot"),
                        ],
                    )

    def test_cleanup_removes_only_reports_without_touching_tmux(self):
        cleanup = shutil.copy(TESTS / "clean_up.sh", self.root)
        _executable(self.root / "tmux", 'echo called > "$TRACE"\n')
        reports = ["output.xml", "log.html", "report.html", "tmux_output.log"]
        for name in reports + ["other.log"]:
            (self.root / name).touch()
        env = dict(
            os.environ, PATH=f"{self.root}:{os.environ['PATH']}", TRACE=str(self.trace)
        )
        subprocess.run([cleanup], cwd=self.root, env=env, check=True)
        self.assertFalse(self.trace.exists())
        self.assertTrue((self.root / "other.log").exists())
        for name in reports:
            self.assertFalse((self.root / name).exists())

    def _run_suite(self, mode):
        _executable(
            self.root / "tmux",
            """\
printf '%s\\n' "$*" >> "$TRACE"
case "$5" in
    send-keys) if [ "$MODE" = failed ]; then exit 31; fi ;;
    capture-pane)
        echo 'echo "Hello from tmux!"'
        if [ "$MODE" = success ]; then echo 'Hello from tmux!'; fi ;;
esac
""",
        )
        self.trace.write_text("", encoding="utf-8")
        output = self.root / mode
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "robot",
                "--variable",
                "WAIT_TIME:0",
                "--outputdir",
                str(output),
                "--log",
                "NONE",
                "--report",
                "NONE",
                str(TESTS / "tmux_robot_test.robot"),
            ],
            cwd=self.root,
            env=dict(os.environ, PATH=str(self.root), TRACE=str(self.trace), MODE=mode),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0 if mode == "success" else 1,
            result.stdout + result.stderr,
        )
        calls = self.trace.read_text(encoding="utf-8").splitlines()
        self.assertTrue(calls)
        socket = calls[0].split()[1]
        self.assertRegex(socket, r"^robot-runner-[0-9a-f]{32}$")
        for call in calls:
            self.assertTrue(call.startswith(f"-L {socket} -f /dev/null "), call)
        commands = [call.split()[4] for call in calls]
        self.assertEqual(commands[:2], ["new-session", "send-keys"])
        self.assertEqual(commands[-1], "kill-session")
        if mode == "failed":
            self.assertNotIn("capture-pane", commands)
        else:
            self.assertIn("capture-pane", commands)
            log = (output / "tmux_output.log").read_text(encoding="utf-8")
            self.assertIn('echo "Hello from tmux!"', log)
        return socket

    def test_only_a_complete_output_line_passes_and_each_session_is_cleaned_up(self):
        success = self._run_suite("success")
        echo_only = self._run_suite("echo-only")
        self.assertNotEqual(success, echo_only)

    def test_send_failure_still_closes_the_private_session(self):
        self._run_suite("failed")
