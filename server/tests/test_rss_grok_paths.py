import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import rss_grok_cli


class GrokPathTests(unittest.TestCase):
    def test_relocated_home_contains_executable_and_login(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            binary = home / "bin" / ("grok.exe" if os.name == "nt" else "grok")
            binary.parent.mkdir()
            binary.touch()
            with patch.dict(os.environ, {"GROK_HOME": directory}), patch.object(
                rss_grok_cli.shutil, "which", return_value=None
            ):
                self.assertEqual(rss_grok_cli.grok_executable(), binary)
                self.assertFalse(rss_grok_cli.cli_status()["available"])
                (home / "auth.json").write_text("{}", encoding="utf-8")
                self.assertTrue(rss_grok_cli.cli_status()["available"])

    def test_default_home_when_environment_is_empty(self):
        with patch.dict(os.environ, {"GROK_HOME": ""}):
            self.assertEqual(rss_grok_cli.grok_home(), Path.home() / ".grok")
