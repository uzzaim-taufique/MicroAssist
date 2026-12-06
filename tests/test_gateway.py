"""SCRUM-47: tests for the AI gateway, the lite router model, the answer cache
and the model check (SCRUM-39). No real API calls and no real waiting.
"""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from google.genai import errors as genai_errors

import check_models
import errors
from microassist import assistant, cache, gateway, router


def api_error(code, details=None):
    body = {"error": {"code": code, "message": "test"}}
    if details:
        body["error"]["details"] = details
    return genai_errors.APIError(code, body)


def daily_limit():
    return api_error(429, [{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                            "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}])


def minute_limit(seconds="37s"):
    return api_error(429, [{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                            "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
                           {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": seconds}])


OK = SimpleNamespace(text="OK")


class TestClassify(unittest.TestCase):

    def test_kinds(self):
        self.assertEqual(errors.classify_api_error(api_error(503)), errors.KIND_BUSY)
        self.assertEqual(errors.classify_api_error(api_error(404)), errors.KIND_UNAVAILABLE)
        self.assertEqual(errors.classify_api_error(daily_limit()), errors.KIND_DAILY_LIMIT)
        self.assertEqual(errors.classify_api_error(minute_limit()), errors.KIND_RATE_LIMIT)
        self.assertEqual(errors.classify_api_error(api_error(400)), errors.KIND_OTHER)

    def test_retry_delay_is_read_from_google_error(self):
        self.assertEqual(errors.retry_delay_seconds(minute_limit("37s")), 37.0)
        self.assertEqual(errors.retry_delay_seconds(api_error(503), default=20), 20)

    def test_messages(self):
        self.assertEqual(errors.api_error_message(minute_limit()), errors.RATE_LIMIT)
        self.assertEqual(errors.api_error_message(daily_limit()), errors.DAILY_LIMIT)
        self.assertEqual(errors.api_error_message(api_error(404)), errors.MODEL_UNAVAILABLE)


class TestGateway(unittest.TestCase):

    def setUp(self):
        patch_env = mock.patch.dict("os.environ", {"MICROASSIST_FALLBACK_MODELS": "backup-1,backup-2"})
        patch_env.start()
        self.addCleanup(patch_env.stop)
        self.client = mock.MagicMock()
        self.waits, self.messages = [], []

    def run_gateway(self, *answers):
        self.client.models.generate_content.side_effect = list(answers)
        return gateway.generate(self.client, model="main", contents="hi", config=None,
                                sleep=self.waits.append, notify=self.messages.append)

    def models_tried(self):
        return [c.kwargs["model"] for c in self.client.models.generate_content.call_args_list]

    def test_answer_first_time(self):
        self.assertIs(self.run_gateway(OK), OK)
        self.assertEqual(self.waits, [])

    def test_busy_waits_and_tries_again(self):
        self.assertIs(self.run_gateway(api_error(503), api_error(503), OK), OK)
        self.assertEqual(self.models_tried(), ["main"] * 3)
        self.assertEqual(self.waits, [2, 5])

    def test_still_busy_switches_to_backup(self):
        self.assertIs(self.run_gateway(api_error(503), api_error(503), api_error(503), OK), OK)
        self.assertEqual(self.models_tried(), ["main"] * 3 + ["backup-1"])
        self.assertTrue(any("backup-1" in m for m in self.messages))

    def test_minute_limit_waits_as_long_as_google_asks(self):
        self.assertIs(self.run_gateway(minute_limit("37s"), OK), OK)
        self.assertEqual(self.waits, [37.0])

    def test_minute_limit_wait_is_capped(self):
        self.run_gateway(minute_limit("300s"), OK)
        self.assertEqual(self.waits, [gateway.MAX_RATE_LIMIT_WAIT])

    def test_daily_limit_switches_model_without_waiting(self):
        self.assertIs(self.run_gateway(daily_limit(), OK), OK)
        self.assertEqual(self.models_tried(), ["main", "backup-1"])
        self.assertEqual(self.waits, [])

    def test_unavailable_model_is_skipped(self):
        self.assertIs(self.run_gateway(api_error(404), OK), OK)
        self.assertEqual(self.models_tried(), ["main", "backup-1"])

    def test_wrong_key_stops_at_once(self):
        with self.assertRaises(genai_errors.APIError):
            self.run_gateway(api_error(400))
        self.assertEqual(self.models_tried(), ["main"])

    def test_every_model_used_up_raises_last_error(self):
        with self.assertRaises(genai_errors.APIError) as ctx:
            self.run_gateway(daily_limit(), daily_limit(), daily_limit())
        self.assertEqual(errors.classify_api_error(ctx.exception), errors.KIND_DAILY_LIMIT)
        self.assertEqual(self.models_tried(), ["main", "backup-1", "backup-2"])

    def test_main_model_not_repeated_in_backups(self):
        with mock.patch.dict("os.environ", {"MICROASSIST_FALLBACK_MODELS": "main,backup-1"}):
            self.assertEqual(gateway.models_to_try("main"), ["main", "backup-1"])


class TestRouterUsesLiteModel(unittest.TestCase):

    def test_router_uses_lite_model_by_default(self):
        client = mock.MagicMock()
        client.models.generate_content.return_value = SimpleNamespace(text="selection")
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "k"}, clear=True):
            router.route("I need a board", client=client)
        self.assertEqual(client.models.generate_content.call_args.kwargs["model"], "gemini-3.5-flash-lite")


class TestCache(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch_path = mock.patch.object(cache, "CACHE_PATH", Path(folder.name) / "answers.json")
        patch_path.start()
        self.addCleanup(patch_path.stop)
        patch_env = mock.patch.dict("os.environ", {"MICROASSIST_CACHE": "on"})
        patch_env.start()
        self.addCleanup(patch_env.stop)

    def test_saved_answer_is_found_ignoring_case_and_spaces(self):
        cache.put("Wi-Fi  weather station", {"text": "ESP32"})
        self.assertEqual(cache.get("wi-fi weather   STATION"), {"text": "ESP32"})

    def test_old_answers_expire_after_24_hours(self):
        cache.put("question", {"text": "old"}, now=0)
        self.assertIsNone(cache.get("question", now=cache.MAX_AGE_SECONDS + 1))

    def test_cache_can_be_turned_off(self):
        with mock.patch.dict("os.environ", {"MICROASSIST_CACHE": "off"}):
            cache.put("question", {"text": "x"})
            self.assertIsNone(cache.get("question"))

    def test_second_identical_question_does_not_call_google(self):
        with mock.patch("microassist.assistant.route", return_value="selection") as route, \
                mock.patch("microassist.assistant.get_recommendation", return_value="Use the ESP32."):
            first = assistant.ask("Wi-Fi weather station")
            second = assistant.ask("wi-fi WEATHER station")
        self.assertEqual(route.call_count, 1)
        self.assertEqual(second.text, first.text)
        self.assertIn("(saved answer)", second.label)

    def test_unclear_requests_are_not_saved(self):
        with mock.patch("microassist.assistant.route", return_value="unclear") as route:
            assistant.ask("hello")
            assistant.ask("hello")
        self.assertEqual(route.call_count, 2)


class TestCheckModels(unittest.TestCase):

    def test_reports_each_model(self):
        client = mock.MagicMock()
        client.models.generate_content.side_effect = [OK, api_error(503)]
        self.assertTrue(check_models.check_model(client, "a")[0])
        ok, status, _ = check_models.check_model(client, "b")
        self.assertFalse(ok)
        self.assertIn("busy", status)


if __name__ == "__main__":
    unittest.main()
