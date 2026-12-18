import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import ai
import api


class InterviewPlanAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(api.app)

    def test_ask_calls_shared_backend_and_returns_documented_shape(self) -> None:
        backend_result = {
            "answer": "The profile describes a fictional library catalog demo.",
            "citations": [
                {
                    "document_id": 7,
                    "document_title": "Fictional Project Notes",
                    "chunk_id": 2,
                    "excerpt": "Built a library catalog demo.",
                }
            ],
            "conversation_id": 12,
        }

        with patch(
            "api.backend.answer_question",
            return_value=backend_result,
        ) as answer_question:
            response = self.client.post(
                "/api/ask",
                json={
                    "question": "Which project was built?",
                    "conversation_id": 12,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), backend_result)
        answer_question.assert_called_once_with(
            "Which project was built?",
            conversation_id=12,
        )

    def test_ask_rejects_empty_and_oversized_bodies_with_422(self) -> None:
        empty_response = self.client.post(
            "/api/ask",
            json={"question": ""},
        )
        oversized_response = self.client.post(
            "/api/ask",
            json={"question": "x" * 1001},
        )

        self.assertEqual(empty_response.status_code, 422)
        self.assertEqual(oversized_response.status_code, 422)

    def test_interview_plan_calls_shared_backend_and_returns_shape(self) -> None:
        backend_result = {
            "answer": "Here is your seven-day preparation plan.",
            "plan": {
                "career_goal": "Backend developer",
                "duration_days": 7,
                "daily_tasks": [
                    {
                        "day": 1,
                        "focus": "Review skills",
                        "tasks": ["Review general interview fundamentals"],
                    }
                ],
            },
            "citations": [],
            "conversation_id": 15,
        }

        with patch(
            "api.backend.create_interview_plan",
            return_value=backend_result,
        ) as create_interview_plan:
            response = self.client.post(
                "/api/interview-plan",
                json={
                    "career_goal": "Backend developer",
                    "days": 7,
                    "conversation_id": 15,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), backend_result)
        create_interview_plan.assert_called_once_with(
            career_goal="Backend developer",
            days=7,
            conversation_id=15,
        )

    def test_interview_plan_rejects_invalid_duration_with_422(self) -> None:
        for days in (2, 15):
            response = self.client.post(
                "/api/interview-plan",
                json={"career_goal": "Backend developer", "days": days},
            )
            self.assertEqual(response.status_code, 422)

    def test_missing_key_is_returned_as_safe_503(self) -> None:
        safe_message = (
            "GROQ_API_KEY is missing. Set it in your local .env file "
            "or in the deployment secrets."
        )

        with patch(
            "api.backend.answer_question",
            side_effect=ai.AIConfigurationError(safe_message),
        ):
            response = self.client.post(
                "/api/ask",
                json={"question": "Which project was built?"},
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": safe_message})


if __name__ == "__main__":
    unittest.main()
