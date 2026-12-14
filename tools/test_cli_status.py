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
                f"#!{sys.executable}\nimport sys\n"
                "if sys.argv[2] == 'bad.raw':\n"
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


if __name__ == "__main__":
    unittest.main()
