"""SCRUM-33: clear messages when Google AI is busy or the daily limit is reached.

Found in the Sprint 2 routing evaluation: 503/504/429 errors told the user to
check their API key, although the key was fine. No real API calls are made.
"""
import unittest
from unittest import mock

from google.genai import errors as genai_errors

import errors
from microassist import debugger, recommender, router


def api_error(code):
    return genai_errors.APIError(code, {"error": {"code": code, "message": "test"}})


def daily_limit_error():
    """A 429 error the way Google sends it when the daily quota is used up."""
    return genai_errors.APIError(429, {"error": {"code": 429, "message": "Quota exceeded", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}})


class TestApiErrorMessage(unittest.TestCase):

    def test_daily_limit(self):
        self.assertEqual(errors.api_error_message(daily_limit_error()), errors.DAILY_LIMIT)

    def test_google_busy(self):
        for code in (500, 502, 503, 504):
            with self.subTest(code=code):
                self.assertEqual(errors.api_error_message(api_error(code)), errors.BUSY)

    def test_wrong_key_still_says_check_key(self):
        for code in (400, 401, 403):
            with self.subTest(code=code):
                self.assertEqual(errors.api_error_message(api_error(code)), errors.SERVICE_ERROR)


class TestAgentsUseTheRightMessage(unittest.TestCase):

    def setUp(self):
        patch_env = mock.patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}, clear=True)
        patch_env.start()
        self.addCleanup(patch_env.stop)
        # The gateway waits and retries when Google is busy; skip the real
        # waiting and its messages in these tests (SCRUM-39).
        for target in ("microassist.gateway.time.sleep", "builtins.print"):
            patcher = mock.patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)

    def message(self, module, function, code):
        client = mock.MagicMock()
        client.models.generate_content.side_effect = daily_limit_error() if code == 429 else api_error(code)
        with mock.patch(f"microassist.{module}.genai.Client", return_value=client):
            with self.assertRaises(errors.MicroAssistError) as ctx:
                function("my project")
        return str(ctx.exception)

    def test_recommender_busy(self):
        self.assertEqual(self.message("recommender", recommender.get_recommendation, 503), errors.BUSY)

    def test_debugger_busy(self):
        self.assertEqual(self.message("debugger", debugger.get_debug_help, 504), errors.BUSY)

    def test_router_daily_limit(self):
        self.assertEqual(self.message("router", router.route, 429), errors.DAILY_LIMIT)


if __name__ == "__main__":
    unittest.main()