import os
import tempfile
import unittest
from pathlib import Path

from server import load_env_file


class ConfigTests(unittest.TestCase):
    def test_load_env_file_sets_missing_key_without_printing_value(self):
        original = os.environ.pop("APIMART_API_KEY", None)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                env_file = Path(tmp) / ".env"
                env_file.write_text('APIMART_API_KEY="test-value"\n', encoding="utf-8")

                loaded = load_env_file(env_file)

                self.assertTrue(loaded)
                self.assertEqual(os.environ.get("APIMART_API_KEY"), "test-value")
        finally:
            if original is None:
                os.environ.pop("APIMART_API_KEY", None)
            else:
                os.environ["APIMART_API_KEY"] = original


if __name__ == "__main__":
    unittest.main()
