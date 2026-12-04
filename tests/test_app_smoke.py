import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class StreamlitAppSmokeTests(unittest.TestCase):
    def test_dashboard_renders_without_streamlit_exceptions(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = str(Path(temp_dir) / "paper-trading-test.sqlite3")
            with patch.dict(os.environ, {"FOREX_AI_DB_PATH": database_path}):
                app = AppTest.from_file(str(app_path)).run(timeout=30)

        self.assertEqual(
            len(app.exception),
            0,
            msg="The Streamlit dashboard raised an exception during its initial render.",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
