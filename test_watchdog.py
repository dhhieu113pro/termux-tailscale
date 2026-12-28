import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import watchdog


class StatusTests(unittest.TestCase):
    def test_only_explicit_running_state_can_trigger_recovery(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, SVDIR=root):
            service = Path(root) / "tailscaled"
            (service / "supervise").mkdir(parents=True)
            (service / "supervise/pid").write_text("123\n")
            with patch("subprocess.check_output") as cli:
                (service / "down").touch()
                self.assertIsNone(watchdog.status())
                cli.assert_not_called()
                (service / "down").unlink()
                for state in ("Stopped", "NeedsLogin", "Starting"):
                    cli.return_value = '{"BackendState":"' + state + '"}'
                    self.assertIsNone(watchdog.status())
                cli.return_value = '{"BackendState":"Running","Self":{"Online":false}}'
                self.assertEqual(watchdog.status(), ("123", False))
                cli.return_value = '{"BackendState":"Running","Self":{"Online":null}}'
                self.assertIsNone(watchdog.status())


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.monitor = watchdog.Watchdog()
        self.status = self.enterContext(patch("watchdog.status", return_value=("123", False)))
        self.internet = self.enterContext(patch("watchdog.reachable", return_value=True))
        self.restart = self.enterContext(patch("watchdog.restart"))

    def test_requires_two_samples_and_rearms_only_after_online(self):
        self.monitor.check()
        self.internet.assert_not_called()
        self.monitor.check()
        self.restart.assert_called_once()
        self.monitor.check()
        self.monitor.check()
        self.restart.assert_called_once()
        self.status.return_value = ("124", True)
        self.monitor.check()
        self.status.return_value = ("124", False)
        self.monitor.check()
        self.monitor.check()
        self.assertEqual(self.restart.call_count, 2)

    def test_no_internet_then_recovery_during_probe(self):
        self.internet.return_value = False
        self.monitor.check()
        self.monitor.check()
        self.restart.assert_not_called()
        self.internet.return_value = True
        self.status.side_effect = [("123", False), ("123", True)]
        self.monitor.check()
        self.restart.assert_not_called()

    def test_ignore_new_daemon_and_unknown_status(self):
        self.status.side_effect = [("123", False), ("456", False), None, ("456", False)]
        for _ in range(4):
            self.monitor.check()
        self.internet.assert_not_called()
        self.restart.assert_not_called()


if __name__ == "__main__":
    unittest.main()
