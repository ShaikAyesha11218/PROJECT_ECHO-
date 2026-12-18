import sqlite3

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import ai
import backend

app = FastAPI(title="PROJECT ECHO API")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    conversation_id: int | None = Field(default=None, ge=1)


class CitationResponse(BaseModel):
    document_id: int
    document_title: str
    chunk_id: int
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationResponse]
    conversation_id: int


class InterviewPlanRequest(BaseModel):
    career_goal: str | None = Field(default=None, max_length=300)
    days: int = Field(default=7, ge=3, le=14)
    conversation_id: int | None = Field(default=None, ge=1)


class DailyTaskResponse(BaseModel):
    day: int
    focus: str
    tasks: list[str]


class InterviewPlanResponseData(BaseModel):
    career_goal: str
    duration_days: int
    daily_tasks: list[DailyTaskResponse]


class InterviewPlanResponse(BaseModel):
    answer: str
    plan: InterviewPlanResponseData
    citations: list[CitationResponse]
    conversation_id: int


@app.post("/api/ask", response_model=AskResponse)
def ask(request: AskRequest) -> backend.AnswerResult:
    return backend.answer_question(
        request.question,
        conversation_id=request.conversation_id,
    )


@app.post("/api/interview-plan", response_model=InterviewPlanResponse)
def interview_plan(
    request: InterviewPlanRequest,
) -> backend.InterviewPlanResult:
    return backend.create_interview_plan(
        career_goal=request.career_goal or "",
        days=request.days,
        conversation_id=request.conversation_id,
    )


@app.exception_handler(ai.AIConfigurationError)
async def handle_ai_configuration_error(
    request: Request,
    error: ai.AIConfigurationError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(ai.AIRequestError)
async def handle_ai_request_error(
    request: Request,
    error: ai.AIRequestError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(ai.AIServiceError)
async def handle_ai_service_error(
    request: Request,
    error: ai.AIServiceError,
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(sqlite3.Error)
async def handle_database_error(
    request: Request,
    error: sqlite3.Error,
) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database persistence is unavailable. Try again later."
        },
    )


@app.exception_handler(ValueError)
async def handle_validation_error(
    request: Request,
    error: ValueError,
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(RuntimeError)
async def handle_unexpected_error(
    request: Request,
    error: RuntimeError,
) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"detail": "The request could not be completed safely."},
    )
