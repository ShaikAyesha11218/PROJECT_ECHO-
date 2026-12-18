import hashlib
import json
import re
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import NotRequired, TypedDict

import ai
import db
from pypdf import PdfReader
from pypdf.errors import PdfReadError


MAX_QUESTION_LENGTH = 1000
MAX_EVIDENCE_CHUNKS = 5
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
CHUNK_SIZE = 700
CHUNK_OVERLAP = 100
MAX_PLAN_SKILLS = 10
MAX_PLAN_PROJECTS = 5
MAX_PLAN_TEXT_LENGTH = 300
MIN_PLAN_DAYS = 3
MAX_PLAN_DAYS = 14
SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}
SUPPORTED_SOURCE_TYPES = {
    "resume",
    "portfolio",
    "certificate",
    "skills",
    "project",
    "goals",
    "other",
}


class RetrievedEvidence(TypedDict):
    document_id: int
    document_title: str
    chunk_id: int
    content: str


class Citation(TypedDict):
    document_id: int
    document_title: str
    chunk_id: int
    excerpt: str


class AnswerResult(TypedDict):
    answer: str
    citations: list[Citation]
    conversation_id: int
    plan: NotRequired[InterviewPlan]


class IngestResult(TypedDict):
    document_id: int
    title: str
    filename: str
    chunk_count: int


class DailyTask(TypedDict):
    day: int
    focus: str
    tasks: list[str]


class InterviewPlan(TypedDict):
    career_goal: str
    duration_days: int
    daily_tasks: list[DailyTask]


class InterviewPlanResult(TypedDict):
    answer: str
    plan: InterviewPlan
    citations: list[Citation]
    conversation_id: int


def _validate_plan_strings(
    value: object,
    field_name: str,
    maximum_items: int,
    maximum_text_length: int,
) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list of strings.")
    if len(value) > maximum_items:
        raise ValueError(
            f"{field_name} must contain at most {maximum_items} items."
        )

    normalized_items: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"{field_name} must contain only strings.")
        normalized_item = item.strip()
        if not normalized_item:
            raise ValueError(
                f"{field_name} must not contain empty strings."
            )
        if len(normalized_item) > maximum_text_length:
            raise ValueError(
                f"Each {field_name} item must be "
                f"{maximum_text_length} characters or fewer."
            )
        normalized_items.append(normalized_item)
    return normalized_items


def create_interview_prep_plan(
    skills: list[str],
    projects: list[str],
    career_goal: str = "",
    days: int = 7,
) -> InterviewPlan:
    normalized_skills = _validate_plan_strings(
        skills,
        "skills",
        MAX_PLAN_SKILLS,
        MAX_PLAN_TEXT_LENGTH,
    )
    normalized_projects = _validate_plan_strings(
        projects,
        "projects",
        MAX_PLAN_PROJECTS,
        MAX_PLAN_TEXT_LENGTH,
    )

    if not isinstance(career_goal, str):
        raise ValueError("career_goal must be a string.")
    normalized_goal = career_goal.strip()
    if len(normalized_goal) > MAX_PLAN_TEXT_LENGTH:
        raise ValueError(
            f"career_goal must be {MAX_PLAN_TEXT_LENGTH} characters or fewer."
        )

    if isinstance(days, bool) or not isinstance(days, int):
        raise ValueError("days must be an integer.")
    if days < MIN_PLAN_DAYS or days > MAX_PLAN_DAYS:
        raise ValueError(
            f"days must be between {MIN_PLAN_DAYS} and {MAX_PLAN_DAYS}."
        )

    daily_tasks: list[DailyTask] = []
    goal_text = (
        f" for the goal: {normalized_goal}"
        if normalized_goal
        else ""
    )

    for day in range(1, days + 1):
        cycle = (day - 1) % 4
        if cycle == 0:
            focus = "Review skills"
            tasks = (
                [
                    f"Review the supplied skill: {skill}"
                    for skill in normalized_skills
                ]
                if normalized_skills
                else [
                    "Review general interview fundamentals"
                    " because no profile skills were supplied"
                    f"{goal_text}"
                ]
            )
        elif cycle == 1:
            focus = "Explain projects"
            tasks = (
                [
                    f"Prepare to explain the project: {project}"
                    for project in normalized_projects
                ]
                if normalized_projects
                else [
                    "Practice a general project story"
                    " because no profile projects were supplied"
                    f"{goal_text}"
                ]
            )
        elif cycle == 2:
            focus = "Practice interview questions"
            tasks = [
                "Practice one technical question"
                " and explain your reasoning"
                f"{goal_text}",
            ]
        else:
            focus = "Conduct mock interview"
            tasks = [
                "Run a timed mock interview",
                "Record weak answers and prepare improvements",
            ]

        daily_tasks.append(
            {"day": day, "focus": focus, "tasks": tasks}
        )

    return {
        "career_goal": normalized_goal,
        "duration_days": days,
        "daily_tasks": daily_tasks,
    }


def chunk_text(text: str) -> list[str]:
    normalized_text = "\n".join(
        " ".join(line.split()) for line in text.splitlines()
    ).strip()
    if not normalized_text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(normalized_text):
        max_end = min(start + CHUNK_SIZE, len(normalized_text))
        end = max_end

        if max_end < len(normalized_text):
            minimum_boundary = start + CHUNK_SIZE // 2
            paragraph_boundary = normalized_text.rfind(
                "\n\n", start, max_end
            )
            sentence_boundary = max(
                normalized_text.rfind(". ", start, max_end),
                normalized_text.rfind("! ", start, max_end),
                normalized_text.rfind("? ", start, max_end),
            )
            if paragraph_boundary >= minimum_boundary:
                end = paragraph_boundary
            elif sentence_boundary >= minimum_boundary:
                end = sentence_boundary + 1
            else:
                word_boundary = normalized_text.rfind(" ", start, max_end)
                if word_boundary > start:
                    end = word_boundary

        chunk = normalized_text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end == len(normalized_text):
            break

        next_start = max(start + 1, end - CHUNK_OVERLAP)
        word_boundary = next(
            (
                index
                for index in range(next_start, end)
                if normalized_text[index].isspace()
            ),
            None,
        )
        if word_boundary is not None:
            next_start = word_boundary + 1
            while (
                next_start < end
                and normalized_text[next_start].isspace()
            ):
                next_start += 1
        start = next_start

    return chunks


def _extract_text(filename: str, file_content: bytes) -> str:
    extension = Path(filename).suffix.lower()
    if extension in {".txt", ".md"}:
        try:
            return file_content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("Text files must use UTF-8 encoding.") from error

    try:
        reader = PdfReader(BytesIO(file_content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except PdfReadError as error:
        raise ValueError(
            "The PDF could not be read. Upload a valid text-based PDF."
        ) from error


def ingest_document(
    filename: str,
    file_content: bytes,
    source_type: str,
    db_path: str | Path = db.DEFAULT_DB_PATH,
) -> IngestResult:
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("A filename is required.")
    filename = filename.strip()
    if Path(filename).name != filename or filename in {".", ".."}:
        raise ValueError("Use a filename without directory paths.")

    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Only .txt, .md, and .pdf files are supported.")
    if not isinstance(file_content, bytes):
        raise ValueError("File content must be provided as bytes.")
    if len(file_content) > MAX_UPLOAD_BYTES:
        raise ValueError("File exceeds the 5 MB upload limit.")
    if not file_content:
        raise ValueError("The uploaded file is empty.")
    if not isinstance(source_type, str) or source_type not in SUPPORTED_SOURCE_TYPES:
        raise ValueError("Choose a supported profile document type.")

    raw_text = _extract_text(filename, file_content).strip()
    if not raw_text:
        raise ValueError(
            "No text could be extracted. Scanned PDFs are not supported."
        )

    chunks = chunk_text(raw_text)
    if not chunks:
        raise ValueError("No text could be extracted from the uploaded file.")

    title = Path(filename).stem
    content_hash = hashlib.sha256(file_content).hexdigest()
    created_at = datetime.now(timezone.utc).isoformat()
    db.initialize_database(db_path)
    existing_document = db.get_document_by_hash(db_path, content_hash)
    if existing_document is not None:
        existing_id = existing_document["id"]
        if not isinstance(existing_id, int):
            raise RuntimeError(
                "SQLite returned an invalid existing document ID."
            )
        chunk_count = len(
            [
                chunk
                for chunk in db.get_chunks_with_documents(db_path)
                if chunk["document_id"] == existing_id
            ]
        )
        return {
            "document_id": existing_id,
            "title": str(existing_document["title"]),
            "filename": str(existing_document["filename"]),
            "chunk_count": chunk_count,
        }

    document_id = db.insert_document_with_chunks(
        db_path,
        title,
        filename,
        source_type,
        raw_text,
        created_at,
        content_hash,
        chunks,
    )
    return {
        "document_id": document_id,
        "title": title,
        "filename": filename,
        "chunk_count": len(chunks),
    }


def retrieve_evidence(
    question: str,
    db_path: str | Path = db.DEFAULT_DB_PATH,
) -> list[RetrievedEvidence]:
    query_terms = set(re.findall(r"\w+", question.casefold()))
    if not query_terms:
        return []

    scored_chunks: list[tuple[int, RetrievedEvidence]] = []
    for chunk in db.get_chunks_with_documents(db_path):
        chunk_terms = set(re.findall(r"\w+", chunk["content"].casefold()))
        score = len(query_terms.intersection(chunk_terms))
        if score > 0:
            scored_chunks.append(
                (
                    score,
                    {
                        "document_id": chunk["document_id"],
                        "document_title": chunk["document_title"],
                        "chunk_id": chunk["chunk_id"],
                        "content": chunk["content"],
                    },
                )
            )

    scored_chunks.sort(
        key=lambda item: (
            -item[0],
            item[1]["document_id"],
            item[1]["chunk_id"],
        )
    )
    return [
        evidence
        for _, evidence in scored_chunks[:MAX_EVIDENCE_CHUNKS]
    ]


def get_conversation_history(
    conversation_id: int,
    db_path: str | Path = db.DEFAULT_DB_PATH,
) -> list[dict[str, object]]:
    if db.get_conversation(db_path, conversation_id) is None:
        raise ValueError("Conversation does not exist.")
    return db.get_messages_for_conversation(db_path, conversation_id)


def clear_conversation(
    conversation_id: int,
    db_path: str | Path = db.DEFAULT_DB_PATH,
) -> bool:
    if not isinstance(conversation_id, int) or isinstance(conversation_id, bool):
        raise ValueError("conversation_id must be an integer.")
    if conversation_id < 1:
        raise ValueError("conversation_id must be positive.")
    return db.delete_conversation(db_path, conversation_id)


def create_interview_plan(
    career_goal: str = "",
    days: int = 7,
    conversation_id: int | None = None,
    db_path: str | Path = db.DEFAULT_DB_PATH,
) -> InterviewPlanResult:
    request_text = (
        f"Create a {days}-day interview preparation plan"
        f" for the goal: {career_goal.strip()}"
        if isinstance(career_goal, str) and career_goal.strip()
        else f"Create a {days}-day interview preparation plan."
    )
    result = answer_question(
        request_text,
        conversation_id=conversation_id,
        db_path=db_path,
    )
    plan = result.get("plan")
    if plan is None:
        raise ValueError(
            "The AI did not select the interview plan tool."
        )
    return {
        "answer": result["answer"],
        "plan": plan,
        "citations": result["citations"],
        "conversation_id": result["conversation_id"],
    }


def answer_question(
    question: str,
    conversation_id: int | None = None,
    db_path: str | Path = db.DEFAULT_DB_PATH,
) -> AnswerResult:
    normalized_question = question.strip()
    if not normalized_question:
        raise ValueError("Question must not be empty.")
    if len(normalized_question) > MAX_QUESTION_LENGTH:
        raise ValueError(
            f"Question must be {MAX_QUESTION_LENGTH} characters or fewer."
        )

    db.initialize_database(db_path)
    timestamp = datetime.now(timezone.utc).isoformat()
    if conversation_id is None:
        conversation_id = db.insert_conversation(
            db_path,
            normalized_question[:80],
            timestamp,
            timestamp,
        )
    elif db.get_conversation(db_path, conversation_id) is None:
        raise ValueError("Conversation does not exist.")

    db.insert_message(
        db_path,
        conversation_id,
        "user",
        normalized_question,
        timestamp,
    )

    evidence = retrieve_evidence(normalized_question, db_path)
    request_data = {
        "question": normalized_question,
        "retrieved_profile_evidence": evidence,
    }
    messages: list[ai.ChatMessage] = [
        {"role": "system", "content": ai.SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "Answer the question using the retrieved evidence in this JSON. "
                "If the evidence list is empty, say the profile does not contain "
                "the answer.\n\n"
                + json.dumps(request_data, ensure_ascii=False)
            ),
        },
    ]

    ai_response = ai.generate_response(
        messages,
        tools=[ai.INTERVIEW_PLAN_TOOL],
    )
    plan_result: InterviewPlan | None = None
    if isinstance(ai_response, dict) and "tool_calls" in ai_response:
        tool_calls = ai_response["tool_calls"]
        if len(tool_calls) != 1:
            raise ValueError(
                "The AI must return exactly one interview plan tool call."
            )

        tool_call = tool_calls[0]
        if tool_call["name"] != "create_interview_prep_plan":
            raise ValueError(
                f"Unknown tool call: {tool_call['name']}"
            )

        try:
            arguments = json.loads(tool_call["arguments"])
        except json.JSONDecodeError as error:
            raise ValueError(
                "The interview plan tool arguments must be valid JSON."
            ) from error
        if not isinstance(arguments, dict):
            raise ValueError(
                "The interview plan tool arguments must be a JSON object."
            )

        allowed_arguments = {
            "skills",
            "projects",
            "career_goal",
            "days",
        }
        if not set(arguments).issubset(allowed_arguments):
            raise ValueError(
                "The interview plan tool received unsupported arguments."
            )
        if "skills" not in arguments or "projects" not in arguments:
            raise ValueError(
                "The interview plan tool requires skills and projects."
            )

        plan = create_interview_prep_plan(**arguments)
        plan_result = plan
        tool_messages: list[dict[str, object]] = [
            *messages,
            {
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": json.dumps(plan, ensure_ascii=False),
            },
            {
                "role": "user",
                "content": (
                    "Summarize the returned interview plan without changing "
                    "its schedule. Treat missing skills or projects as general "
                    "preparation, and cite supplied profile passages only."
                ),
            },
        ]
        final_response = ai.generate_response(tool_messages)
        if not isinstance(final_response, str):
            raise ValueError(
                "The AI returned another tool call instead of a final answer."
            )
        answer = final_response
    else:
        answer = ai_response

    if not isinstance(answer, str):
        raise RuntimeError("AI returned an invalid response.")
    if not answer.strip():
        raise RuntimeError("AI returned an empty response.")

    citations: list[Citation] = [
        {
            "document_id": item["document_id"],
            "document_title": item["document_title"],
            "chunk_id": item["chunk_id"],
            "excerpt": item["content"][:300],
        }
        for item in evidence
    ]
    db.insert_message(
        db_path,
        conversation_id,
        "assistant",
        answer,
        datetime.now(timezone.utc).isoformat(),
        json.dumps(citations, ensure_ascii=False),
    )
    result: AnswerResult = {
        "answer": answer,
        "citations": citations,
        "conversation_id": conversation_id,
    }
    if plan_result is not None:
        result["plan"] = plan_result
    return result
