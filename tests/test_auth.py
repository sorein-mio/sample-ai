import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from streamlit.testing.v1 import AppTest


class TestAuthenticationGate(unittest.TestCase):
    def _app(self, password="correct-password"):
        at = AppTest.from_file(
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py")),
            default_timeout=10,
        )
        if password is not None:
            at.secrets["APP_PASSWORD"] = password
        at.secrets["OPENAI_API_KEY"] = "test-openai-key"
        at.secrets["HUGGING_FACE_TOKEN"] = "test-hf-token"
        return at

    def test_unauthenticated_user_sees_login_only(self):
        at = self._app()
        at.run()

        self.assertFalse(at.exception)
        self.assertEqual(len(at.text_input), 1)
        self.assertEqual(at.text_input[0].label, "パスワード")
        self.assertFalse(any("チャットアプリ" in str(radio.options) for radio in at.radio))
        self.assertNotIn("authenticated", at.session_state)

    def test_missing_password_fails_closed(self):
        at = self._app(password=None)
        at.run()

        self.assertFalse(at.exception)
        self.assertTrue(any("APP_PASSWORD" in error.value for error in at.error))
        self.assertEqual(len(at.radio), 0)

    def test_wrong_password_stays_locked(self):
        at = self._app()
        at.run()
        at.text_input[0].input("wrong-password")
        at.button[0].click().run()

        self.assertFalse(at.exception)
        self.assertTrue(any("パスワードが正しくありません" in error.value for error in at.error))
        self.assertNotEqual(at.session_state.get("authenticated"), True)
        self.assertEqual(len(at.radio), 0)

    def test_correct_password_unlocks_navigation(self):
        at = self._app()
        at.run()
        at.text_input[0].input("correct-password")
        at.button[0].click().run()

        self.assertFalse(at.exception)
        self.assertTrue(at.session_state["authenticated"])
        self.assertGreaterEqual(len(at.radio), 1)
        self.assertIn("チャットアプリ", at.radio[0].options)
        self.assertTrue(any(button.label == "ログアウト" for button in at.button))

    def test_standalone_chat_requires_login(self):
        at = AppTest.from_file(
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "chat.py")),
            default_timeout=10,
        )
        at.secrets["APP_PASSWORD"] = "correct-password"
        at.secrets["OPENAI_API_KEY"] = "test-openai-key"
        at.run()

        self.assertFalse(at.exception)
        self.assertEqual(at.text_input[0].label, "パスワード")
        self.assertFalse(any("最新AIチャットアプリ" in title.value for title in at.title))

    def test_standalone_csv_requires_login(self):
        at = AppTest.from_file(
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "csv_analyzer.py")),
            default_timeout=10,
        )
        at.secrets["APP_PASSWORD"] = "correct-password"
        at.secrets["OPENAI_API_KEY"] = "test-openai-key"
        at.run()

        self.assertFalse(at.exception)
        self.assertEqual(at.text_input[0].label, "パスワード")
        self.assertFalse(any("CSV解析アプリ" in title.value for title in at.title))

    def test_logout_returns_to_login(self):
        at = self._app()
        at.session_state["authenticated"] = True
        at.run()
        logout_buttons = [button for button in at.button if button.label == "ログアウト"]
        self.assertEqual(len(logout_buttons), 1)
        logout_buttons[0].click().run()

        self.assertNotEqual(at.session_state.get("authenticated"), True)
        self.assertEqual(len(at.radio), 0)
        self.assertEqual(at.text_input[0].label, "パスワード")


if __name__ == "__main__":
    unittest.main()
