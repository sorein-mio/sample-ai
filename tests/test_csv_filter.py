import os
import sys
import time
import unittest

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

SECRETS_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", ".streamlit", "secrets.toml")
)
CREATED_SECRETS = False
if not os.path.exists(SECRETS_PATH):
    os.makedirs(os.path.dirname(SECRETS_PATH), exist_ok=True)
    with open(SECRETS_PATH, "w", encoding="utf-8") as handle:
        handle.write(
            'OPENAI_API_KEY = "test-openai-key"\n'
            'HUGGING_FACE_TOKEN = "test-hf-token"\n'
            'APP_PASSWORD = "correct-password"\n'
        )
    CREATED_SECRETS = True

from csv_analyzer import column_contains_literal
from streamlit.testing.v1 import AppTest

CSV_ANALYZER_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "csv_analyzer.py")
)
SAMPLE_CSV = (
    "name,note\n"
    "alpha,plain text\n"
    "beta,a.c literal\n"
    "gamma,abc wildcard\n"
    "delta,(a+)+$\n"
    "eps,aaaaaaaaaaaaaaaaaaaaaaaaX\n"
).encode("utf-8")


class TestLiteralCsvSearch(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        if CREATED_SECRETS and os.path.exists(SECRETS_PATH):
            os.remove(SECRETS_PATH)

    def test_search_treats_regex_metacharacters_as_literals(self):
        series = pd.Series(["abc", "a.c", "price (usd)", "aaaX"])

        dot_mask = column_contains_literal(series, ".")
        self.assertEqual(dot_mask.tolist(), [False, True, False, False])

        group_mask = column_contains_literal(series, "(usd)")
        self.assertEqual(group_mask.tolist(), [False, False, True, False])

        nested_mask = column_contains_literal(series, "(a+)+$")
        self.assertEqual(nested_mask.tolist(), [False, False, False, False])

    def test_search_is_case_insensitive_and_skips_missing_values(self):
        series = pd.Series(["Tokyo", "osaka", None])
        mask = column_contains_literal(series, "TOKYO")
        self.assertEqual(mask.tolist(), [True, False, False])

    def test_catastrophic_pattern_returns_quickly(self):
        series = pd.Series(["a" * 28 + "X"] * 50)
        started = time.perf_counter()
        mask = column_contains_literal(series, "(a+)+$")
        elapsed = time.perf_counter() - started

        self.assertFalse(mask.any())
        self.assertLess(elapsed, 0.5)


class TestCsvFilterUi(unittest.TestCase):
    def _logged_in_app(self):
        at = AppTest.from_file(CSV_ANALYZER_PATH, default_timeout=15)
        at.secrets["APP_PASSWORD"] = "correct-password"
        at.secrets["OPENAI_API_KEY"] = "test-openai-key"
        at.secrets["HUGGING_FACE_TOKEN"] = "test-hf-token"
        at.run()
        at.text_input[0].input("correct-password")
        at.button[0].click().run()
        at.file_uploader[0].set_value(("sample.csv", SAMPLE_CSV, "text/csv")).run()
        self.assertFalse(at.exception)
        note_boxes = [box for box in at.selectbox if box.label == "検索する列"]
        self.assertEqual(len(note_boxes), 1)
        note_boxes[0].select("note").run()
        self.assertFalse(at.exception)
        return at

    def _search(self, at, term):
        boxes = [box for box in at.text_input if box.label == "検索語"]
        self.assertEqual(len(boxes), 1)
        boxes[0].input(term).run()
        self.assertFalse(at.exception)
        return [item.value for item in at.success]

    def test_filter_tab_treats_dot_as_literal(self):
        at = self._logged_in_app()
        successes = self._search(at, ".")
        self.assertTrue(
            any("1 行にフィルタリングされました" in value for value in successes),
            successes,
        )

    def test_filter_tab_does_not_treat_nested_quantifier_as_regex(self):
        at = self._logged_in_app()
        started = time.perf_counter()
        successes = self._search(at, "(a+)+$")
        elapsed = time.perf_counter() - started
        self.assertTrue(
            any("1 行にフィルタリングされました" in value for value in successes),
            successes,
        )
        self.assertLess(elapsed, 2.0)


if __name__ == "__main__":
    unittest.main()
