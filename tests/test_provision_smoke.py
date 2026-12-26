"""Exercise the provision smoke result checks without a running fixture."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tests" / "provision_smoke.sh"
LONG_OUTPUT = "created resource\n" * 100_000


class ProvisionSmokeTest(unittest.TestCase):
    def run_smoke(
        self, first: str, second: str, bzr: str = "printf 'low\\n'\n"
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            for name, output in (("first", first), ("second", second)):
                (scratch / name).write_text(output)
            commands = {
                "docker": "#!/bin/sh\nexit 0\n",
                "bzr": "#!/bin/sh\n" + bzr,
                "uv": """#!/bin/sh
set -eu
while [ "$#" -gt 0 ]; do
  if [ "$1" = --state-root ]; then
    shift
    mkdir -p "$1"
    printf 'fabricated-key' > "$1/admin.key"
  fi
  shift
done
if [ -f "$SMOKE_STUB_ROOT/ran" ]; then
  cat "$SMOKE_STUB_ROOT/second"
else
  touch "$SMOKE_STUB_ROOT/ran"
  cat "$SMOKE_STUB_ROOT/first"
fi
""",
            }
            for name, content in commands.items():
                command = scratch / name
                command.write_text(content)
                command.chmod(0o700)
            environment = {
                **os.environ,
                "PATH": f"{scratch}{os.pathsep}{os.environ['PATH']}",
                "BZR_LIVE_BZR": str(scratch / "bzr"),
                "BZ_PORT": "8080",
                "BZ_ADMIN_EMAIL": "admin@bugzilla.test",
                "SMOKE_STUB_ROOT": str(scratch),
            }
            environment.pop("BASH_ENV", None)
            bash = shutil.which("bash")
            if bash is None:
                self.fail("bash is required to exercise the provision smoke script")
            return subprocess.run(
                [bash, str(SCRIPT)],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )

    def test_first_pass_rejects_unchanged(self) -> None:
        for suffix in ("", LONG_OUTPUT):
            with self.subTest(long_output=bool(suffix)):
                result = self.run_smoke(
                    "unchanged resource\n" + suffix, "unchanged resource\n"
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn(
                    "smoke failed: first run reported unchanged resources",
                    result.stderr,
                )
                self.assertNotIn("provision smoke: second run", result.stdout)

    def test_second_pass_rejects_created(self) -> None:
        for suffix in ("", LONG_OUTPUT):
            with self.subTest(long_output=bool(suffix)):
                result = self.run_smoke(
                    "created resource\n", "created resource\n" + suffix
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn(
                    "smoke failed: second run created resources", result.stderr
                )
                self.assertNotIn(
                    "provision smoke: custom-field readback", result.stdout
                )

    def test_valid_results_pass(self) -> None:
        result = self.run_smoke(LONG_OUTPUT, "unchanged resource\n" * 100_000)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("provision smoke: OK", result.stdout)

    def test_unreadable_text_field_fails(self) -> None:
        result = self.run_smoke(
            "created resource\n",
            "unchanged resource\n",
            """case "$*" in *cf_q4_notes) echo "cf_q4_notes: missing values" >&2; exit 8;; esac
echo low
""",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("smoke failed: cf_q4_notes definition", result.stderr)
        self.assertIn("cf_q4_notes: missing values", result.stderr)


if __name__ == "__main__":
    unittest.main()
