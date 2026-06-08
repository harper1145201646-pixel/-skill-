import os
import tempfile
import unittest
from pathlib import Path

from server import save_apimart_key


class SettingsTests(unittest.TestCase):
    def test_save_apimart_key_writes_local_env_and_updates_process(self):
        original = os.environ.pop("APIMART_API_KEY", None)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / ".env.local"

                save_apimart_key("secret-key", target)

                self.assertEqual(target.read_text(encoding="utf-8"), 'APIMART_API_KEY="secret-key"\n')
                self.assertEqual(os.environ.get("APIMART_API_KEY"), "secret-key")
        finally:
            if original is None:
                os.environ.pop("APIMART_API_KEY", None)
            else:
                os.environ["APIMART_API_KEY"] = original

    def test_save_apimart_key_rejects_blank_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / ".env.local"

            with self.assertRaises(ValueError):
                save_apimart_key("   ", target)


if __name__ == "__main__":
    unittest.main()
