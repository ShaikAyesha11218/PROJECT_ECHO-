import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import ai
import backend
import db
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def make_text_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    fonts = DictionaryObject(
        {NameObject("/F1"): writer._add_object(font)}
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): fonts}
    )
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class InterviewPlanTests(unittest.TestCase):
    def test_valid_plan_returns_one_task_entry_per_day(self) -> None:
        plan = backend.create_interview_prep_plan(
            skills=["Python", "SQL"],
            projects=["Library catalog demo"],
            career_goal="Backend developer",
            days=7,
        )

        self.assertEqual(plan["career_goal"], "Backend developer")
        self.assertEqual(plan["duration_days"], 7)
        self.assertEqual(len(plan["daily_tasks"]), 7)
        self.assertEqual(
            [task["day"] for task in plan["daily_tasks"]],
            list(range(1, 8)),
        )
        combined_tasks = " ".join(
            task_text
            for task in plan["daily_tasks"]
            for task_text in task["tasks"]
        )
        self.assertIn("Python", combined_tasks)
        self.assertIn("SQL", combined_tasks)
        self.assertIn("Library catalog demo", combined_tasks)

    def test_empty_profile_fields_use_general_preparation(self) -> None:
        plan = backend.create_interview_prep_plan(
            skills=[],
            projects=[],
            career_goal="",
            days=3,
        )

        combined_tasks = " ".join(
            task_text
            for task in plan["daily_tasks"]
            for task_text in task["tasks"]
        )
        self.assertIn("no profile skills were supplied", combined_tasks)
        self.assertIn("no profile projects were supplied", combined_tasks)

    def test_duration_boundaries_are_valid(self) -> None:
        minimum_plan = backend.create_interview_prep_plan(
            [], [], days=3
        )
        maximum_plan = backend.create_interview_prep_plan(
            [], [], days=14
        )

        self.assertEqual(len(minimum_plan["daily_tasks"]), 3)
        self.assertEqual(len(maximum_plan["daily_tasks"]), 14)

    def test_invalid_duration_and_malformed_inputs_raise_errors(self) -> None:
        with self.assertRaisesRegex(ValueError, "between 3 and 14"):
            backend.create_interview_prep_plan([], [], days=2)
        with self.assertRaisesRegex(ValueError, "between 3 and 14"):
            backend.create_interview_prep_plan([], [], days=15)
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            backend.create_interview_prep_plan([], [], days=True)
        with self.assertRaisesRegex(ValueError, "skills must be a list"):
            backend.create_interview_prep_plan("Python", [])
        with self.assertRaisesRegex(ValueError, "only strings"):
            backend.create_interview_prep_plan(["Python", 3], [])
        with self.assertRaisesRegex(ValueError, "career_goal"):
            backend.create_interview_prep_plan([], [], career_goal=3)
        with self.assertRaisesRegex(ValueError, "at most 10"):
            backend.create_interview_prep_plan(
                [f"Skill {index}" for index in range(11)], []
            )
        with self.assertRaisesRegex(ValueError, "at most 5"):
            backend.create_interview_prep_plan(
                [], [f"Project {index}" for index in range(6)]
            )
        with self.assertRaisesRegex(ValueError, "300 characters"):
            backend.create_interview_prep_plan(
                [], [], career_goal="x" * 301
            )


class AIInterviewPlanToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temporary_directory.name) / "test_echo.db"
        db.initialize_database(self.db_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_tool_call_invokes_plan_once_and_summarizes_output(self) -> None:
        evidence: list[backend.RetrievedEvidence] = [
            {
                "document_id": 7,
                "document_title": "Fictional Skills",
                "chunk_id": 2,
                "content": "The profile lists Python and SQL.",
            }
        ]
        tool_response = {
            "content": None,
            "tool_calls": [
                {
                    "id": "call-plan-1",
                    "name": "create_interview_prep_plan",
                    "arguments": (
                        '{"skills":["Python","SQL"],'
                        '"projects":["Library catalog demo"],'
                        '"career_goal":"Backend developer","days":7}'
                    ),
                }
            ],
        }

        with (
            patch("backend.retrieve_evidence", return_value=evidence),
            patch(
                "backend.ai.generate_response",
                side_effect=[
                    tool_response,
                    "Here is your seven-day backend interview plan.",
                ],
            ) as generate_response,
            patch(
                "backend.create_interview_prep_plan",
                wraps=backend.create_interview_prep_plan,
            ) as plan_tool,
        ):
            result = backend.answer_question(
                "Make me a seven-day interview plan.",
                db_path=self.db_path,
            )

        plan_tool.assert_called_once_with(
            skills=["Python", "SQL"],
            projects=["Library catalog demo"],
            career_goal="Backend developer",
            days=7,
        )
        self.assertEqual(
            result["answer"],
            "Here is your seven-day backend interview plan.",
        )
        self.assertEqual(result["citations"], [
            {
                "document_id": 7,
                "document_title": "Fictional Skills",
                "chunk_id": 2,
                "excerpt": "The profile lists Python and SQL.",
            }
        ])

        final_messages = generate_response.call_args_list[1].args[0]
        tool_message = next(
            message for message in final_messages
            if message.get("role") == "tool"
        )
        tool_output = json.loads(tool_message["content"])
        self.assertEqual(tool_output["duration_days"], 7)
        self.assertEqual(len(tool_output["daily_tasks"]), 7)
        self.assertEqual(result["plan"]["duration_days"], 7)

    def test_unknown_tool_call_is_rejected(self) -> None:
        tool_response = {
            "content": None,
            "tool_calls": [
                {
                    "id": "call-unknown",
                    "name": "delete_profile",
                    "arguments": "{}",
                }
            ],
        }

        with (
            patch("backend.retrieve_evidence", return_value=[]),
            patch(
                "backend.ai.generate_response",
                return_value=tool_response,
            ),
        ):
            with self.assertRaisesRegex(ValueError, "Unknown tool call"):
                backend.answer_question(
                    "Run another tool.",
                    db_path=self.db_path,
                )

    def test_invalid_tool_arguments_are_rejected(self) -> None:
        tool_response = {
            "content": None,
            "tool_calls": [
                {
                    "id": "call-invalid",
                    "name": "create_interview_prep_plan",
                    "arguments": '{"skills":[],"projects":[],"days":2}',
                }
            ],
        }

        with (
            patch("backend.retrieve_evidence", return_value=[]),
            patch(
                "backend.ai.generate_response",
                return_value=tool_response,
            ),
        ):
            with self.assertRaisesRegex(ValueError, "between 3 and 14"):
                backend.answer_question(
                    "Make a two-day plan.",
                    db_path=self.db_path,
                )

    def test_malformed_tool_arguments_are_rejected(self) -> None:
        tool_response = {
            "content": None,
            "tool_calls": [
                {
                    "id": "call-malformed",
                    "name": "create_interview_prep_plan",
                    "arguments": "{not-json",
                }
            ],
        }

        with (
            patch("backend.retrieve_evidence", return_value=[]),
            patch(
                "backend.ai.generate_response",
                return_value=tool_response,
            ),
        ):
            with self.assertRaisesRegex(ValueError, "valid JSON"):
                backend.answer_question(
                    "Make an interview plan.",
                    db_path=self.db_path,
                )


class ReviewDefectFixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temporary_directory.name) / "test_echo.db"
        db.initialize_database(self.db_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_create_interview_plan_requires_tool_selection(self) -> None:
        with patch(
            "backend.answer_question",
            return_value={
                "answer": "A plan summary.",
                "citations": [],
                "conversation_id": 1,
            },
        ):
            with self.assertRaisesRegex(
                ValueError,
                "did not select the interview plan tool",
            ):
                backend.create_interview_plan(
                    career_goal="Backend developer",
                    days=7,
                    db_path=self.db_path,
                )

    def test_clear_conversation_removes_existing_conversation(self) -> None:
        conversation_id = db.insert_conversation(
            self.db_path,
            "Conversation to clear",
            "2026-12-16T00:00:00+00:00",
            "2026-12-16T00:00:00+00:00",
        )
        db.insert_message(
            self.db_path,
            conversation_id,
            "user",
            "A profile question",
            "2026-12-16T00:00:01+00:00",
        )

        self.assertTrue(
            backend.clear_conversation(conversation_id, self.db_path)
        )
        self.assertIsNone(
            db.get_conversation(self.db_path, conversation_id)
        )


class AnswerQuestionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temporary_directory.name) / "test_echo.db"
        db.initialize_database(self.db_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_sends_system_prompt_and_retrieved_evidence_to_ai(self) -> None:
        evidence: list[backend.RetrievedEvidence] = [
            {
                "document_id": 7,
                "document_title": "Fictional Project Notes",
                "chunk_id": 2,
                "content": "The student built a library catalog demo.",
            }
        ]
        with (
            patch("backend.retrieve_evidence", return_value=evidence),
            patch(
                "backend.ai.generate_response",
                return_value="The profile describes a library catalog demo.",
            ) as generate_response,
        ):
            result = backend.answer_question(
                " Which project was built? ", db_path=self.db_path
            )

        messages = generate_response.call_args.args[0]
        self.assertEqual(messages[0], {"role": "system", "content": ai.SYSTEM_PROMPT})
        request_data = json.loads(messages[1]["content"].split("\n\n", 1)[1])
        self.assertEqual(request_data["question"], "Which project was built?")
        self.assertEqual(request_data["retrieved_profile_evidence"], evidence)
        self.assertEqual(
            result["answer"], "The profile describes a library catalog demo."
        )
        self.assertEqual(
            result["citations"],
            [
                {
                    "document_id": 7,
                    "document_title": "Fictional Project Notes",
                    "chunk_id": 2,
                    "excerpt": "The student built a library catalog demo.",
                }
            ],
        )

        history = backend.get_conversation_history(
            result["conversation_id"], self.db_path
        )
        self.assertEqual(
            [message["role"] for message in history], ["user", "assistant"]
        )
        self.assertEqual(
            json.loads(history[1]["citations_json"]), result["citations"]
        )

    def test_empty_retrieval_sends_no_evidence_and_returns_no_citations(self) -> None:
        with (
            patch("backend.retrieve_evidence", return_value=[]),
            patch(
                "backend.ai.generate_response",
                return_value="I can't find that in the approved profile documents.",
            ) as generate_response,
        ):
            result = backend.answer_question(
                "What is not in the profile?", db_path=self.db_path
            )

        request_data = json.loads(
            generate_response.call_args.args[0][1]["content"].split("\n\n", 1)[1]
        )
        self.assertEqual(request_data["retrieved_profile_evidence"], [])
        self.assertEqual(result["citations"], [])
        self.assertEqual(
            [
                message["role"]
                for message in backend.get_conversation_history(
                    result["conversation_id"], self.db_path
                )
            ],
            ["user", "assistant"],
        )

    def test_rejects_empty_or_oversized_questions_before_calling_ai(self) -> None:
        with patch("backend.ai.generate_response") as generate_response:
            with self.assertRaises(ValueError):
                backend.answer_question("   ", db_path=self.db_path)
            with self.assertRaises(ValueError):
                backend.answer_question(
                    "x" * (backend.MAX_QUESTION_LENGTH + 1),
                    db_path=self.db_path,
                )

        generate_response.assert_not_called()

    def test_failed_ai_call_saves_no_assistant_answer(self) -> None:
        conversation_id = db.insert_conversation(
            self.db_path,
            "Existing conversation",
            "2026-12-16T00:00:00+00:00",
            "2026-12-16T00:00:00+00:00",
        )
        with (
            patch("backend.retrieve_evidence", return_value=[]),
            patch(
                "backend.ai.generate_response",
                side_effect=RuntimeError("Simulated provider failure"),
            ),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "Simulated provider failure"
            ):
                backend.answer_question(
                    "A question during an outage.",
                    conversation_id=conversation_id,
                    db_path=self.db_path,
                )

        history = backend.get_conversation_history(
            conversation_id, self.db_path
        )
        self.assertEqual([message["role"] for message in history], ["user"])
        self.assertNotIn("Simulated provider failure", history[0]["content"])

    def test_ingests_text_into_ordered_overlapping_chunks(self) -> None:
        content = " ".join(
            f"Fictional section {index} describes a sample project and its "
            "testable features."
            for index in range(60)
        )

        result = backend.ingest_document(
            "fictional_portfolio.txt",
            content.encode("utf-8"),
            "portfolio",
            self.db_path,
        )
        document = db.get_document(self.db_path, result["document_id"])
        with db.open_database(self.db_path) as connection:
            chunks = connection.execute(
                """
                SELECT chunk_index, content FROM chunks
                WHERE document_id = ?
                ORDER BY chunk_index
                """,
                (result["document_id"],),
            ).fetchall()

        self.assertEqual(result["title"], "fictional_portfolio")
        self.assertGreater(result["chunk_count"], 1)
        self.assertEqual(document["raw_text"], content)
        self.assertEqual(
            [chunk["chunk_index"] for chunk in chunks],
            list(range(result["chunk_count"])),
        )
        self.assertTrue(all(len(chunk["content"]) <= backend.CHUNK_SIZE for chunk in chunks))
        for first, second in zip(chunks, chunks[1:]):
            overlap = max(
                (
                    size
                    for size in range(
                        1,
                        min(
                            len(first["content"]),
                            len(second["content"]),
                            backend.CHUNK_OVERLAP + 1,
                        ),
                    )
                    if first["content"].endswith(second["content"][:size])
                ),
                default=0,
            )
            self.assertGreaterEqual(overlap, 80)

    def test_ingests_text_based_pdf(self) -> None:
        result = backend.ingest_document(
            "fictional_report.pdf",
            make_text_pdf("Fictional project report"),
            "project",
            self.db_path,
        )

        document = db.get_document(self.db_path, result["document_id"])
        self.assertIn("Fictional project report", document["raw_text"])
        self.assertEqual(result["chunk_count"], 1)

    def test_long_unbroken_text_stays_bounded_and_overlapping(self) -> None:
        chunks = backend.chunk_text("x" * (backend.CHUNK_SIZE * 2 + 50))

        self.assertTrue(all(len(chunk) <= backend.CHUNK_SIZE for chunk in chunks))
        self.assertEqual(len(chunks), 3)
        for first, second in zip(chunks, chunks[1:]):
            self.assertEqual(
                first[-backend.CHUNK_OVERLAP :],
                second[: backend.CHUNK_OVERLAP],
            )

    def test_keyword_search_finds_case_insensitive_unique_term(self) -> None:
        result = backend.ingest_document(
            "fictional_skills.txt",
            b"The student practiced ZephyrQuartz during a fictional project.",
            "skills",
            self.db_path,
        )

        evidence = backend.retrieve_evidence(
            "Tell me about zephyrquartz.", self.db_path
        )

        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["document_id"], result["document_id"])
        self.assertEqual(evidence[0]["document_title"], "fictional_skills")
        self.assertIn("ZephyrQuartz", evidence[0]["content"])

    def test_keyword_search_returns_no_evidence_for_absent_term(self) -> None:
        backend.ingest_document(
            "fictional_project.md",
            b"A fictional student built a small inventory tracker.",
            "project",
            self.db_path,
        )

        self.assertEqual(
            backend.retrieve_evidence("unlistedterm", self.db_path), []
        )

    def test_keyword_search_returns_at_most_five_positive_matches(self) -> None:
        document_id = db.insert_document_with_chunks(
            self.db_path,
            "Fictional Skills",
            "skills.txt",
            "skills",
            "Fictional search fixture.",
            "2026-12-16T00:00:00+00:00",
            "keyword-search-test-hash",
            [
                f"sharedkeyword appears in sample chunk {index}"
                for index in range(8)
            ],
        )

        evidence = backend.retrieve_evidence("SHAREDKEYWORD", self.db_path)

        self.assertEqual(len(evidence), backend.MAX_EVIDENCE_CHUNKS)
        self.assertTrue(all(item["document_id"] == document_id for item in evidence))
        self.assertEqual(
            [item["chunk_id"] for item in evidence],
            sorted(item["chunk_id"] for item in evidence),
        )

    def test_rejects_unsupported_and_empty_files_without_indexing(self) -> None:
        with self.assertRaisesRegex(ValueError, "Only .txt, .md, and .pdf"):
            backend.ingest_document(
                "profile.docx", b"fictional content", "portfolio", self.db_path
            )
        with self.assertRaisesRegex(ValueError, "empty"):
            backend.ingest_document("empty.txt", b"", "portfolio", self.db_path)
        with self.assertRaisesRegex(ValueError, "No text could be extracted"):
            backend.ingest_document(
                "blank.md", b" \n\t ", "portfolio", self.db_path
            )

        with db.open_database(self.db_path) as connection:
            document_count = connection.execute(
                "SELECT COUNT(*) FROM documents"
            ).fetchone()[0]
        self.assertEqual(document_count, 0)

    def test_rejects_oversized_upload_without_indexing(self) -> None:
        with self.assertRaisesRegex(ValueError, "5 MB"):
            backend.ingest_document(
                "large.txt",
                b"x" * (backend.MAX_UPLOAD_BYTES + 1),
                "portfolio",
                self.db_path,
            )

        with db.open_database(self.db_path) as connection:
            document_count = connection.execute(
                "SELECT COUNT(*) FROM documents"
            ).fetchone()[0]
        self.assertEqual(document_count, 0)

    def test_duplicate_upload_reuses_existing_document(self) -> None:
        first = backend.ingest_document(
            "fictional_profile.txt",
            b"Fictional profile content.",
            "portfolio",
            self.db_path,
        )
        duplicate = backend.ingest_document(
            "copy.txt",
            b"Fictional profile content.",
            "resume",
            self.db_path,
        )

        self.assertEqual(first["document_id"], duplicate["document_id"])
        with db.open_database(self.db_path) as connection:
            document_count = connection.execute(
                "SELECT COUNT(*) FROM documents"
            ).fetchone()[0]
        self.assertEqual(document_count, 1)


if __name__ == "__main__":
    unittest.main()
