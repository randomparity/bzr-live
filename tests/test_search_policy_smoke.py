"""The search policy smoke's cleanup restores the policy before it removes anything (#107)."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Each stub logs its last argument, which for `uv` is the bridge action, and fails.
STUB = """\
#!/bin/sh
for last; do :; done
echo "${0##*/} $last" >>"$STUB_LOG"
exit 3
"""


class SearchPolicySmokeCleanupTest(unittest.TestCase):
    def test_restore_comes_before_a_failing_removal(self):
        with tempfile.TemporaryDirectory() as sandbox_name:
            sandbox = Path(sandbox_name)
            log = sandbox / "calls"
            for name in ("uv", "rm"):
                stub = sandbox / name
                stub.write_text(STUB)
                stub.chmod(0o755)
            env = dict(os.environ, BZ_PORT="8080", BZR_LIVE_BZR="true", TMPDIR=sandbox_name,
                       STUB_LOG=str(log),
                       PATH=os.pathsep.join([sandbox_name, os.environ["PATH"]]))
            done = subprocess.run(
                ["bash", str(ROOT / "tests" / "search_policy_smoke.sh")], cwd=ROOT, env=env,
                capture_output=True, text=True, timeout=60, check=False)
            calls = log.read_text().splitlines()
        self.assertEqual(calls[:2], ["uv mint-key", "uv permissive"], done.stderr)
        self.assertEqual([call.split()[0] for call in calls[2:]], ["rm"])
        self.assertIn("could not restore the permissive policy", done.stderr)
        self.assertEqual(done.returncode, 3)


if __name__ == "__main__":
    unittest.main()
