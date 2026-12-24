#!/usr/bin/env python3
"""Check the Python command with a local stand-in for the Chapel binary."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliExitCodeTests(unittest.TestCase):
    def test_native_exit_is_not_hidden_by_the_wrapper(self):
        cli = Path(__file__).resolve().parents[1] / "python" / "phasor_cli.py"
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            (workspace / "python").mkdir()
            (workspace / "bin").mkdir()
            wrapper = workspace / "python" / cli.name
            shutil.copyfile(cli, wrapper)
            native = workspace / "bin" / "phasor"
            native.write_text(
                f"#!{sys.executable}\nimport sys\nfrom pathlib import Path\n"
                "if Path(sys.argv[2]).name == 'bad.raw':\n"
                "    print('invalid RAW input', file=sys.stderr)\n"
                "    raise SystemExit(7)\n",
                encoding="utf-8",
            )
            native.chmod(0o755)

            for command in ("solve", "contingency", "estimate", "dynamic", "dispatch"):
                with self.subTest(command=command):
                    process = subprocess.run(
                        [sys.executable, str(wrapper), command, "bad.raw"],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(process.returncode, 7, process.stderr)
                    self.assertIn("invalid RAW input", process.stderr)

            success = subprocess.run(
                [sys.executable, str(wrapper), "solve", "valid.raw"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(success.returncode, 0, success.stderr)


    def test_signal_exit_is_forwarded_as_shell_convention(self):
        cli = Path(__file__).resolve().parents[1] / "python" / "phasor_cli.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "python").mkdir()
            (root / "bin").mkdir()
            wrapper = root / "python" / cli.name
            shutil.copyfile(cli, wrapper)
            native = root / "bin" / "phasor"
            native.write_text(f"#!{sys.executable}\nimport os, signal\nos.kill(os.getpid(),signal.SIGTERM)\n")
            native.chmod(0o755)
            proc = subprocess.run([sys.executable, str(wrapper), "solve", "sample.raw"],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 143, proc.stderr)

    def test_paths_are_relative_to_invocation_directory(self):
        cli = Path(__file__).resolve().parents[1] / "python" / "phasor_cli.py"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            checkout = root / "checkout"
            (checkout / "python").mkdir(parents=True)
            (checkout / "bin").mkdir()
            wrapper = checkout / "python" / cli.name
            shutil.copyfile(cli, wrapper)
            work = root / "caller"
            work.mkdir()
            (work / "local sample.raw").write_text("caller input", encoding="utf-8")
            (checkout / "local sample.raw").write_text("incorrect decoy", encoding="utf-8")
            native = checkout / "bin" / "phasor"
            native.write_text(
                f"#!{sys.executable}\nimport sys\nfrom pathlib import Path\n"
                "contents = Path(sys.argv[2]).read_text()\n"
                "print(contents)\n"
                "for option in sys.argv[3:]:\n"
                "    if option.startswith('--export-json='):\n"
                "        Path(option.split('=', 1)[1]).write_text(contents)\n",
                encoding="utf-8",
            )
            native.chmod(0o755)
            for command in ("solve", "contingency", "estimate", "dynamic", "dispatch"):
                with self.subTest(command=command):
                    args = ["--json", "caller result.json"] if command == "solve" else []
                    process = subprocess.run(
                        [sys.executable, str(wrapper), command, "local sample.raw", *args],
                        cwd=work, capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(process.returncode, 0, process.stderr)
                    self.assertEqual(process.stdout.strip(), "caller input")
            self.assertEqual((work / "caller result.json").read_text(), "caller input")
            self.assertFalse((checkout / "caller result.json").exists())


    def test_successful_build_that_does_not_create_cli_reports_the_problem(self):
        cli = Path(__file__).resolve().parents[1] / "python" / "phasor_cli.py"
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory)
            (checkout / "python").mkdir()
            (checkout / "bin").mkdir()
            wrapper = checkout / "python" / cli.name
            shutil.copyfile(cli, wrapper)
            # Simulate a successful build that produces no usable binary.
            for produce in (":", "touch bin/phasor"):
                with self.subTest(produce=produce):
                    (checkout / "Makefile").write_text(f"phasor:\n\t@{produce}\n")
                    process = subprocess.run(
                        [sys.executable, str(wrapper), "solve", "mock.raw"],
                        cwd=checkout, capture_output=True, text=True, check=False, timeout=10,
                    )
                    self.assertEqual(process.returncode, 1, process.stderr)
                    self.assertIn("build did not produce an executable", process.stderr)
                    self.assertNotIn("Traceback", process.stderr)


if __name__ == "__main__":
    unittest.main()
