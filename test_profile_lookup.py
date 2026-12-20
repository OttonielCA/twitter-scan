"""Exercise the two standalone readers without a database or network."""
import os
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import Mock, patch


class ProfileLookupTest(unittest.TestCase):
    scripts = ("link twitter/link_twitter_profiles_fuzzy.py", "python-scripts/farmer_scanner.py")

    def readers(self, **keys):
        for script in self.scripts:
            env = dict(SUPABASE_URL="unused", SUPABASE_SERVICE_KEY="unused", **keys)
            with patch.dict(os.environ, env, clear=True), \
                    patch.dict(sys.modules, supabase=Mock()), patch("dotenv.load_dotenv"):
                yield runpy.run_path(str(Path(__file__).parent / script))["fetch_twitter_user"]

    @patch("requests.get")
    def test_blipbird_without_a_legacy_key(self, get):
        user = {"id": "11", "userName": "demo", "name": "Demo"}
        get.return_value.status_code = 200
        get.return_value.json.return_value = {"status": "success", "data": user}
        for read in self.readers(SCAN_BLIPBIRD_KEY=" new "):
            self.assertEqual(read("demo"), user)
            self.assertEqual(get.call_args.args[0], "https://api.blipbird.com/twitter/user/info")
            self.assertEqual(get.call_args.kwargs["params"], {"userName": "demo"})
            self.assertEqual(get.call_args.kwargs["headers"]["X-API-Key"], "new")
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch("requests.get")
    def test_redirect_never_replays_the_legacy_key(self, get):
        get.return_value.status_code = 302
        for read in self.readers(TWITTER_API_KEY="old", SCAN_BLIPBIRD_KEY="new"):
            self.assertIsNone(read("demo"))
            self.assertEqual(get.call_args.kwargs["headers"]["X-API-Key"], "new")
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
        self.assertEqual(get.call_count, 2)

    @patch("requests.get")
    def test_legacy_gone_is_terminal(self, get):
        get.return_value.status_code = 410
        for read in self.readers(TWITTER_API_KEY="old", SCAN_BLIPBIRD_KEY="  "):
            self.assertIsNone(read("demo"))
            self.assertEqual(get.call_args.args[0], "https://api.twitterapi.io/twitter/user/info")
            self.assertEqual(get.call_args.kwargs["headers"]["X-API-Key"], "old")
        self.assertEqual(get.call_count, 2)
