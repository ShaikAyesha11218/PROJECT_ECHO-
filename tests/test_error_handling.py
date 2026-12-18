import asyncio
import json
import os
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import ai
import api
from openai import APIStatusError, APITimeoutError, BadRequestError
from streamlit.testing.v1 import AppTest


class SimulatedBadRequestError(BadRequestError):
    def __init__(self) -> None:
        Exception.__init__(self, "raw provider response detail")


class SimulatedTimeoutError(APITimeoutError):
    def __init__(self) -> None:
        Exception.__init__(self, "raw provider timeout detail")


class SimulatedStatusError(APIStatusError):
    def __init__(self, status_code: int) -> None:
        Exception.__init__(self, "raw provider response detail")
        self.status_code = status_code


class AIErrorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = patch.dict(
            os.environ,
            {
                "GROQ_API_KEY": "test-key-not-for-output",
                "GROQ_MODEL": "openai/gpt-oss-20b",
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.load_dotenv = patch("ai.load_dotenv")
        self.load_dotenv.start()
        self.addCleanup(self.load_dotenv.stop)

    def test_missing_key_has_actionable_safe_message(self) -> None:
        with patch.dict(os.environ, {"GROQ_API_KEY": ""}):
            with self.assertRaises(ai.AIConfigurationError) as raised:
                ai.generate_response([{"role": "user", "content": "Hello"}])

        self.assertIn("GROQ_API_KEY", str(raised.exception))
        self.assertNotIn("test-key-not-for-output", str(raised.exception))

    def test_bad_request_does_not_expose_provider_response(self) -> None:
        client = Mock()
        client.chat.completions.create.side_effect = SimulatedBadRequestError()
        with patch("ai.OpenAI", return_value=client):
            with self.assertRaises(ai.AIRequestError) as raised:
                ai.generate_response([{"role": "user", "content": "Hello"}])

        self.assertIn("GROQ_MODEL", str(raised.exception))
        self.assertNotIn("raw provider response detail", str(raised.exception))

    def test_timeout_has_safe_retry_message(self) -> None:
        client = Mock()
        client.chat.completions.create.side_effect = SimulatedTimeoutError()
        with patch("ai.OpenAI", return_value=client):
            with self.assertRaises(ai.AIServiceError) as raised:
                ai.generate_response([{"role": "user", "content": "Hello"}])

        self.assertIn("try again later", str(raised.exception))
        self.assertNotIn("raw provider timeout detail", str(raised.exception))

    def test_status_error_reports_code_without_provider_response(self) -> None:
        client = Mock()
        client.chat.completions.create.side_effect = SimulatedStatusError(503)
        with patch("ai.OpenAI", return_value=client):
            with self.assertRaises(ai.AIServiceError) as raised:
                ai.generate_response([{"role": "user", "content": "Hello"}])

        self.assertIn("HTTP 503", str(raised.exception))
        self.assertIn("Groq Console", str(raised.exception))
        self.assertNotIn("raw provider response detail", str(raised.exception))

    def test_client_uses_groq_endpoint_and_configured_model(self) -> None:
        client = Mock()
        client.chat.completions.create.return_value.choices = [
            Mock(message=Mock(content="A fictional answer.", tool_calls=None))
        ]
        with patch("ai.OpenAI", return_value=client) as openai_client:
            response = ai.generate_response(
                [{"role": "user", "content": "Hello"}]
            )

        self.assertEqual(response, "A fictional answer.")
        self.assertEqual(
            openai_client.call_args.kwargs["base_url"],
            "https://api.groq.com/openai/v1",
        )
        self.assertEqual(
            client.chat.completions.create.call_args.kwargs["model"],
            "openai/gpt-oss-20b",
        )


class APIErrorHandlerTests(unittest.TestCase):
    def test_ai_error_handler_returns_safe_service_response(self) -> None:
        handler = api.app.exception_handlers[ai.AIRequestError]
        response = asyncio.run(
            handler(Mock(), ai.AIRequestError("Safe configuration guidance."))
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            json.loads(response.body),
            {"detail": "Safe configuration guidance."},
        )

    def test_database_error_handler_does_not_expose_database_details(self) -> None:
        handler = api.app.exception_handlers[sqlite3.Error]
        response = asyncio.run(
            handler(Mock(), sqlite3.OperationalError("private database path"))
        )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"private database path", response.body)


class UIErrorTests(unittest.TestCase):
    def test_bad_request_is_shown_without_traceback(self) -> None:
        app_file = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_file)).run(timeout=15)
        safe_message = (
            "Groq rejected the request. Verify GROQ_MODEL is a supported "
            "model and the request is compatible with Groq."
        )

        with patch(
            "backend.answer_question",
            side_effect=ai.AIRequestError(safe_message),
        ):
            app.text_input[0].set_value("A fictional profile question.")
            app.button[-1].click().run(timeout=15)

        self.assertFalse(app.exception)
        self.assertEqual(app.error[0].value, safe_message)

    def test_timeout_is_shown_without_traceback(self) -> None:
        app_file = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_file)).run(timeout=15)
        safe_message = "Groq timed out. Please try again later."

        with patch(
            "backend.answer_question",
            side_effect=ai.AIServiceError(safe_message),
        ):
            app.text_input[0].set_value("A fictional profile question.")
            app.button[-1].click().run(timeout=15)

        self.assertFalse(app.exception)
        self.assertEqual(app.error[0].value, safe_message)


if __name__ == "__main__":
    unittest.main()
