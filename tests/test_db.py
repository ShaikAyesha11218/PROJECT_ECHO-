import sqlite3
import tempfile
import unittest
from pathlib import Path

import db


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temporary_directory.name) / "test_echo.db"
        db.initialize_database(self.db_path)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_initialization_is_repeatable(self) -> None:
        db.initialize_database(self.db_path)

        with db.open_database(self.db_path) as connection:
            table_names = {
                row["name"]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = ?",
                    ("table",),
                )
            }

        self.assertTrue(
            {"documents", "chunks", "conversations", "messages"}.issubset(
                table_names
            )
        )

    def test_insert_and_read_helpers_for_all_tables(self) -> None:
        document_id = db.insert_document(
            self.db_path,
            "Fictional Portfolio",
            "portfolio.txt",
            "portfolio",
            "A fictional sample profile.",
            "2026-12-16T00:00:00Z",
            "fictional-hash-1",
        )
        chunk_id = db.insert_chunk(
            self.db_path, document_id, 0, "A fictional profile chunk."
        )
        conversation_id = db.insert_conversation(
            self.db_path,
            "Demo conversation",
            "2026-12-16T00:00:00Z",
            "2026-12-16T00:00:00Z",
        )
        message_id = db.insert_message(
            self.db_path,
            conversation_id,
            "user",
            "What is in this profile?",
            "2026-12-16T00:00:01Z",
        )

        document = db.get_document(self.db_path, document_id)
        chunk = db.get_chunk(self.db_path, chunk_id)
        self.assertEqual(document["title"], "Fictional Portfolio")
        self.assertEqual(chunk["content"], "A fictional profile chunk.")
        self.assertEqual(
            db.get_conversation(self.db_path, conversation_id)["title"],
            "Demo conversation",
        )
        message = db.get_message(self.db_path, message_id)
        self.assertEqual(message["content"], "What is in this profile?")
        self.assertEqual(message["citations_json"], "[]")

    def test_foreign_keys_are_enabled_on_each_connection(self) -> None:
        with db.open_database(self.db_path) as connection:
            enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]

        self.assertEqual(enabled, 1)
        with self.assertRaises(sqlite3.IntegrityError):
            db.insert_chunk(self.db_path, 999, 0, "No parent document.")

    def test_get_documents_returns_metadata_and_chunk_counts(self) -> None:
        document_id = db.insert_document_with_chunks(
            self.db_path,
            "Fictional Portfolio",
            "portfolio.txt",
            "portfolio",
            "Fictional sample profile.",
            "2026-12-16T00:00:00Z",
            "fictional-hash-list",
            ["First fictional chunk.", "Second fictional chunk."],
        )

        documents = db.get_documents(self.db_path)

        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0]["id"], document_id)
        self.assertEqual(documents[0]["filename"], "portfolio.txt")
        self.assertEqual(documents[0]["source_type"], "portfolio")
        self.assertEqual(documents[0]["chunk_count"], 2)

    def test_deleting_document_cascades_to_chunks(self) -> None:
        document_id = db.insert_document(
            self.db_path,
            "Fictional Resume",
            "resume.txt",
            "resume",
            "Fictional resume content.",
            "2026-12-16T00:00:00Z",
            "fictional-hash-2",
        )
        chunk_id = db.insert_chunk(
            self.db_path, document_id, 0, "A resume excerpt."
        )

        self.assertTrue(db.delete_document(self.db_path, document_id))
        self.assertIsNone(db.get_document(self.db_path, document_id))
        self.assertIsNone(db.get_chunk(self.db_path, chunk_id))
        self.assertFalse(db.delete_document(self.db_path, document_id))

    def test_messages_reload_in_timestamp_order_after_reopening(self) -> None:
        conversation_id = db.insert_conversation(
            self.db_path,
            "Ordered conversation",
            "2026-12-16T00:00:00+00:00",
            "2026-12-16T00:00:00+00:00",
        )
        assistant_id = db.insert_message(
            self.db_path,
            conversation_id,
            "assistant",
            "First answer",
            "2026-12-16T00:00:02+00:00",
            '[{"document_id":1,"chunk_id":2}]',
        )
        user_id = db.insert_message(
            self.db_path,
            conversation_id,
            "user",
            "First question",
            "2026-12-16T00:00:01+00:00",
        )

        messages = db.get_messages_for_conversation(
            self.db_path, conversation_id
        )
        conversation = db.get_conversation(self.db_path, conversation_id)

        self.assertEqual(
            [message["id"] for message in messages],
            [user_id, assistant_id],
        )
        self.assertEqual(
            messages[1]["citations_json"],
            '[{"document_id":1,"chunk_id":2}]',
        )
        self.assertEqual(
            conversation["updated_at"], "2026-12-16T00:00:01+00:00"
        )

    def test_delete_conversation_removes_only_its_messages(self) -> None:
        first_id = db.insert_conversation(
            self.db_path,
            "First conversation",
            "2026-12-16T00:00:00+00:00",
            "2026-12-16T00:00:00+00:00",
        )
        second_id = db.insert_conversation(
            self.db_path,
            "Second conversation",
            "2026-12-16T00:00:00+00:00",
            "2026-12-16T00:00:00+00:00",
        )
        db.insert_message(
            self.db_path,
            first_id,
            "user",
            "First question",
            "2026-12-16T00:00:01+00:00",
        )
        db.insert_message(
            self.db_path,
            second_id,
            "assistant",
            "Second answer",
            "2026-12-16T00:00:02+00:00",
        )

        self.assertTrue(db.delete_conversation(self.db_path, first_id))
        self.assertIsNone(db.get_conversation(self.db_path, first_id))
        self.assertEqual(
            db.get_messages_for_conversation(self.db_path, first_id),
            [],
        )
        self.assertIsNotNone(
            db.get_conversation(self.db_path, second_id)
        )
        self.assertEqual(
            len(db.get_messages_for_conversation(self.db_path, second_id)),
            1,
        )
        self.assertFalse(db.delete_conversation(self.db_path, first_id))


if __name__ == "__main__":
    unittest.main()
