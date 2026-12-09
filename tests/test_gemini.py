import json
import unittest
from unittest.mock import MagicMock, Mock

from bilibili_study_mcp.core import StudyError
from bilibili_study_mcp.gemini import GeminiClient, API_URL


class TestGeminiOptIn(unittest.TestCase):
    def test_requires_explicit_per_call_consent(self):
        client = GeminiClient(api_key="TEST_ONLY_KEY")
        client._opener = Mock()
        with self.assertRaises(StudyError) as error:
            client.summarize_subtitle_excerpt("测试字幕")
        self.assertEqual(error.exception.code, "consent_required")
        client._opener.open.assert_not_called()

    def test_requires_configuration_after_consent(self):
        client = GeminiClient(api_key="")
        with self.assertRaises(StudyError) as error:
            client.summarize_subtitle_excerpt(
                "测试字幕", confirm_external_processing=True
            )
        self.assertEqual(error.exception.code, "ai_not_configured")

    def test_sends_only_explicit_excerpt_to_fixed_endpoint(self):
        client = GeminiClient(api_key="TEST_ONLY_KEY")
        response = Mock()
        response.headers = {}
        response.read.return_value = json.dumps({
            "choices": [{"message": {"content": "核心知识点：测试摘要"}}]
        }).encode("utf-8")
        client._opener = MagicMock()
        client._opener.open.return_value.__enter__.return_value = response

        result = client.summarize_subtitle_excerpt(
            "这是用户明确提供的字幕摘录。",
            confirm_external_processing=True,
        )
        request = client._opener.open.call_args.args[0]
        self.assertEqual(request.full_url, API_URL)
        self.assertEqual(request.get_header("Authorization"), "Bearer TEST_ONLY_KEY")
        payload = json.loads(request.data.decode("utf-8"))
        self.assertIn("这是用户明确提供的字幕摘录。", payload["messages"][1]["content"])
        self.assertEqual(result["summary"], "核心知识点：测试摘要")
        self.assertTrue(result["external_processing"])
        self.assertNotIn("TEST_ONLY_KEY", str(result))

    def test_rejects_unapproved_models_and_oversized_input(self):
        client = GeminiClient(api_key="TEST_ONLY_KEY")
        client._opener = Mock()
        with self.assertRaises(StudyError):
            client.summarize_subtitle_excerpt(
                "测试", confirm_external_processing=True, model="unknown-model"
            )
        with self.assertRaises(StudyError):
            client.summarize_subtitle_excerpt(
                "x" * 18001, confirm_external_processing=True
            )
        client._opener.open.assert_not_called()

    def test_http_429_is_not_retried(self):
        from urllib.error import HTTPError
        client = GeminiClient(api_key="TEST_ONLY_KEY")
        client._opener = Mock()
        client._opener.open.side_effect = HTTPError(
            API_URL, 429, "rate limited", {}, None
        )
        with self.assertRaises(StudyError) as error:
            client.summarize_subtitle_excerpt(
                "测试", confirm_external_processing=True
            )
        self.assertEqual(error.exception.code, "ai_rate_limited")
        self.assertEqual(client._opener.open.call_count, 1)


if __name__ == "__main__":
    unittest.main()
