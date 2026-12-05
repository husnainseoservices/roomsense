import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from fastapi import HTTPException
from pydantic import ValidationError

from app import ai_assistant
from app.database import settings
from app.schemas import AssistantAudioRequest, AssistantReply, AssistantRequest


class AssistantSchemaTests(unittest.TestCase):
    def test_request_rejects_blank_messages(self):
        with self.assertRaises(ValidationError):
            AssistantRequest(message="   ")

    def test_audio_request_requires_a_nonempty_base64_payload(self):
        self.assertEqual(AssistantAudioRequest(audio_base64="dGVzdA==").audio_base64, "dGVzdA==")
        with self.assertRaises(ValidationError):
            AssistantAudioRequest(audio_base64="")

    def test_reply_only_allows_known_unique_device_actions(self):
        answer = AssistantReply.model_validate({
            "reply": "Turning on the light.",
            "actions": [{"device_type": "light", "is_on": True}],
        })
        self.assertEqual(answer.actions[0].device_type, "light")

        with self.assertRaises(ValidationError):
            AssistantReply.model_validate({
                "reply": "Done.",
                "actions": [
                    {"device_type": "light", "is_on": True},
                    {"device_type": "light", "is_on": False},
                ],
            })

        with self.assertRaises(ValidationError):
            AssistantReply.model_validate({
                "reply": "Done.",
                "actions": [{"device_type": "door_lock", "is_on": True}],
            })

    def test_missing_provider_key_is_reported_without_network_call(self):
        original_key = settings.assistant_api_key
        settings.assistant_api_key = ""
        try:
            with patch("app.ai_assistant.urlopen") as open_url:
                with self.assertRaises(HTTPException) as raised:
                    ai_assistant.respond("status?", {})
            self.assertEqual(raised.exception.status_code, 503)
            open_url.assert_not_called()
        finally:
            settings.assistant_api_key = original_key

    def test_provider_reply_is_parsed_as_a_constrained_response(self):
        original_key = settings.assistant_api_key
        settings.assistant_api_key = "test-key"
        provider_response = {
            "choices": [{
                "message": {
                    "content": json.dumps({"reply": "The room is 24 C.", "actions": []})
                }
            }]
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps(provider_response).encode()

        try:
            with patch("app.ai_assistant.urlopen", return_value=FakeResponse()):
                answer = ai_assistant.respond("What is the temperature?", {"room": "lab1"})
            self.assertEqual(answer.reply, "The room is 24 C.")
            self.assertEqual(answer.actions, [])
        finally:
            settings.assistant_api_key = original_key

    def test_audio_is_sent_as_wav_input_to_the_provider(self):
        original_key = settings.assistant_api_key
        settings.assistant_api_key = "test-key"
        captured = {}
        provider_response = {
            "choices": [{
                "message": {
                    "content": json.dumps({"reply": "I heard you.", "actions": []})
                }
            }]
        }

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps(provider_response).encode()

        def fake_urlopen(request, timeout):
            captured["body"] = json.loads(request.data)
            captured["timeout"] = timeout
            return FakeResponse()

        try:
            with patch("app.ai_assistant.urlopen", side_effect=fake_urlopen):
                answer = ai_assistant.respond(
                    "Respond to the user's spoken request.",
                    {"room": "lab1"},
                    "UklGRg==",
                )
            audio_part = captured["body"]["messages"][1]["content"][1]
            self.assertEqual(audio_part["type"], "input_audio")
            self.assertEqual(audio_part["input_audio"], {"data": "UklGRg==", "format": "wav"})
            self.assertEqual(answer.reply, "I heard you.")
        finally:
            settings.assistant_api_key = original_key

    def test_exhausted_provider_credits_have_an_actionable_error(self):
        original_key = settings.assistant_api_key
        settings.assistant_api_key = "test-key"
        provider_error = HTTPError(
            "https://provider.invalid/chat/completions",
            429,
            "Too Many Requests",
            {},
            io.BytesIO(b'{"error":{"code":"credit_balance_exhausted","type":"insufficient_quota"}}'),
        )
        try:
            with patch("app.ai_assistant.urlopen", side_effect=provider_error):
                with self.assertRaises(HTTPException) as raised:
                    ai_assistant.respond("Hello.", {})
            self.assertEqual(raised.exception.status_code, 502)
            self.assertIn("credits are exhausted", raised.exception.detail)
        finally:
            settings.assistant_api_key = original_key


if __name__ == "__main__":
    unittest.main()
