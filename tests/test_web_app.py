"""SCRUM-42: tests for the web interface (SCRUM-18).

The Streamlit page is run with Streamlit's own test tool (AppTest), and the
answers are faked, so no browser, internet or API key is needed.
"""
import os
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

import errors
from microassist import assistant
from microassist.assistant import Reply

APP = str(Path(__file__).resolve().parent.parent / "app.py")
GOOD = {"verified": [("ESP32", "ESP32 (ESP32-WROOM-32)")], "unverified_parts": [], "unverified_specs": []}
BAD = {"verified": [], "unverified_parts": ["ESP32-Z9"], "unverified_specs": ["300 MHz"]}
SEARCH = {"arguments": {"name": "", "needs_wifi": True, "needs_bluetooth": False, "min_flash_kb": 0,
                        "min_ram_kb": 0, "logic_level_v": 0, "max_results": 5}, "result_ids": ["esp32"]}


class TestAsk(unittest.TestCase):
    """assistant.ask() sends each request to the right agent."""

    def setUp(self):
        patch_env = mock.patch.dict(os.environ, {"MICROASSIST_CACHE": "off"})
        patch_env.start()
        self.addCleanup(patch_env.stop)

    def test_selection_is_answered_and_verified(self):
        with mock.patch("microassist.assistant.route", return_value="selection"), \
                mock.patch("microassist.assistant.get_recommendation", return_value="Use the ESP32."):
            reply = assistant.ask("weather station")
        self.assertEqual(reply.label, "Recommendation agent")
        self.assertEqual(reply.text, "Use the ESP32.")
        self.assertIsNotNone(reply.verification)

    def test_debugging_is_not_verified(self):
        with mock.patch("microassist.assistant.route", return_value="debugging"), \
                mock.patch("microassist.assistant.get_debug_help", return_value="Check the power."):
            reply = assistant.ask("my board resets")
        self.assertEqual(reply.label, "Debugging agent")
        self.assertIsNone(reply.verification)

    def test_unclear_gets_clarification(self):
        with mock.patch("microassist.assistant.route", return_value="unclear"):
            reply = assistant.ask("hello")
        self.assertIn("not sure what you need", reply.text)

    def test_empty_request(self):
        with self.assertRaises(errors.MicroAssistError):
            assistant.ask("   ")


class TestWebPage(unittest.TestCase):
    """The Streamlit page itself (acceptance criteria of SCRUM-18)."""

    def send(self, at, text):
        at.chat_input[0].set_value(text).run()
        self.assertFalse(at.exception)
        return at

    def page_text(self, at):
        return " ".join(m.value for m in at.markdown)

    def test_page_has_a_text_box(self):
        at = AppTest.from_file(APP).run()
        self.assertEqual(len(at.chat_input), 1)
        self.assertIn("MicroAssist", at.title[0].value)

    def test_answer_and_agent_are_shown(self):
        reply = Reply("selection", "Recommendation agent", "Use the ESP32.", GOOD, [SEARCH])
        with mock.patch("microassist.assistant.ask", return_value=reply):
            at = self.send(AppTest.from_file(APP).run(), "weather station")
        text = self.page_text(at)
        self.assertIn("weather station", text)
        self.assertIn("[Recommendation agent]", text)
        self.assertIn("Use the ESP32.", text)

    def test_verified_answer_shows_green_box(self):
        reply = Reply("selection", "Recommendation agent", "Use the ESP32.", GOOD)
        with mock.patch("microassist.assistant.ask", return_value=reply):
            at = self.send(AppTest.from_file(APP).run(), "weather station")
        self.assertIn("ESP32 (ESP32-WROOM-32)", at.success[0].value)

    def test_unverified_answer_shows_warning(self):
        reply = Reply("selection", "Recommendation agent", "Use the ESP32-Z9.", BAD)
        with mock.patch("microassist.assistant.ask", return_value=reply):
            at = self.send(AppTest.from_file(APP).run(), "smartwatch")
        self.assertIn("ESP32-Z9", at.warning[0].value)
        self.assertIn("official datasheet", at.warning[0].value)

    def test_database_searches_are_listed(self):
        reply = Reply("selection", "Recommendation agent", "Use the ESP32.", GOOD, [SEARCH])
        with mock.patch("microassist.assistant.ask", return_value=reply):
            at = self.send(AppTest.from_file(APP).run(), "weather station")
        self.assertIn("Database searches made by the AI (1)", at.expander[0].label)

    def test_previous_messages_stay_visible(self):
        first = Reply("selection", "Recommendation agent", "Use the ESP32.", GOOD)
        second = Reply("debugging", "Debugging agent", "Check the power supply.")
        with mock.patch("microassist.assistant.ask", side_effect=[first, second]):
            at = AppTest.from_file(APP).run()
            self.send(at, "weather station")
            self.send(at, "my ESP32 resets")
        text = self.page_text(at)
        for expected in ("weather station", "Use the ESP32.", "my ESP32 resets", "Check the power supply."):
            self.assertIn(expected, text)

    def test_errors_are_shown_as_readable_messages(self):
        with mock.patch("microassist.assistant.ask", side_effect=errors.MicroAssistError(errors.BUSY)):
            at = self.send(AppTest.from_file(APP).run(), "weather station")
        self.assertEqual(at.error[0].value, errors.BUSY)

    def test_clear_chat_button(self):
        reply = Reply("debugging", "Debugging agent", "Check the power supply.")
        with mock.patch("microassist.assistant.ask", return_value=reply):
            at = self.send(AppTest.from_file(APP).run(), "my board resets")
            at.sidebar.button[0].click().run()
        self.assertNotIn("Check the power supply.", self.page_text(at))


if __name__ == "__main__":
    unittest.main()