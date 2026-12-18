# PROJECT ECHO – Coding-agent build prompts

Give these prompts to the coding agent one at a time. Each task is deliberately small enough to run and test in under 30 minutes. Before starting a prompt, confirm the prior prompt passes its test and its changes are committed. **[MVP]** marks required work; if time is short, skip unmarked polish/media tasks, but do not skip MVP prompts. Do not use real personal data.

## Prompt 1 – Create the project skeleton and setup README [MVP] (Day 2, owner: Team Lead)

Goal: Create the minimal Python project structure, Git-safe local configuration, approved dependency list, and a README with setup/run instructions.

Files: `README.md`, `requirements.txt`, `.gitignore`, `.env.example`, `app.py`, `backend.py`, `db.py`, `ai.py`, `api.py`, `data/sample_profile/` (placeholder only).

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not add secrets or real personal data.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: I can create a virtual environment, install only the listed packages, see `.env` and SQLite files ignored by Git, and run a minimal Streamlit page.

Commit message: "Set up PROJECT ECHO project skeleton"

## Prompt 2 – Verify Gemini client configuration [MVP] (Day 2, owner: Member 1 – Y Likitha)

Goal: Implement a small `ai.py` client wrapper for the configured Gemini OpenAI-compatible endpoint; load the API key and model from environment variables and return a clear error if configuration is missing.

Files: `ai.py`, `.env.example`, `requirements.txt` only if a dependency is missing from the SRS allowlist.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Never print or log the API key.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: With a valid local `.env`, a short live test returns Gemini text; with the key removed, the wrapper raises a clear configuration error and reveals no secret.

Commit message: "Add configured Gemini client"

## Prompt 3 – Add the evidence-only system prompt [MVP] (Day 2, owner: Team Lead)

Goal: Put the complete PROJECT ECHO system prompt from `docs/SRS.md` in one named constant/helper and add a small test that verifies core safety rules are present.

Files: `ai.py`, `tests/test_backend.py` or a focused prompt test file.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not weaken the rules against unsupported claims, prompt injection, off-topic answers, and secret disclosure.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: The test checks for evidence-only answers, citations, injection resistance, and the tool instruction; no API call is required.

Commit message: "Add evidence-grounded assistant prompt"

## Prompt 4 – Build the Streamlit chat shell [MVP] (Day 3, owner: Member 1 – Y Likitha)

Goal: Create the one-page Streamlit UI with the PROJECT ECHO title, fictional-demo/privacy notice, question box, send action, progress indicator, answer area, and citation display using temporary in-memory sample output.

Files: `app.py` only.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not implement backend logic in the page.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: `streamlit run app.py` opens in a browser and the basic form, progress, answer, and source areas are visible.

Commit message: "Add Streamlit chat shell"

## Prompt 5 – Implement the shared backend answer flow [MVP] (Day 3, owner: Team Lead)

Goal: Add a typed `backend.py` question-answering entry point that accepts a question, retrieves evidence through a small placeholder retrieval function, calls `ai.py`, and returns an answer plus citation metadata.

Files: `backend.py`, `ai.py` only if required for a small shared call helper, `tests/test_backend.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Preserve a clear boundary between UI, backend, and AI client; never fabricate citations.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: A mocked AI client receives the system prompt and supplied evidence; the backend returns the mocked answer and only citations from supplied evidence.

Commit message: "Add shared question answering flow"

## Prompt 6 – Create SQLite schema and parameterized helpers [MVP] (Day 3, owner: Member 2 – Shaik Ayesha)

Goal: Implement the four SRS tables and small database helpers to initialize the schema and perform one parameterized insert/read operation for each data type.

Files: `db.py`, `tests/test_db.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Enable foreign keys and bind every variable query value with `?` placeholders.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: Tests initialize twice, write/read rows using a temporary SQLite database, confirm foreign keys, and verify deleting a document cascades to its chunks.

Commit message: "Add SQLite schema and safe helpers"

## Prompt 7 – Save and reload chat history [MVP] (Day 4, owner: Member 2 – Shaik Ayesha)

Goal: Connect conversation/message persistence helpers to the shared backend and load messages in order for the selected conversation.

Files: `db.py`, `backend.py`, `tests/test_db.py`, `tests/test_backend.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Save only successful assistant answers; do not turn provider failures into stored answers.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: After closing and reopening a database connection, a saved conversation and citations reload in order; a failed AI call is not saved as a successful answer.

Commit message: "Persist and reload chat history"

## Prompt 8 – Ingest approved profile documents [MVP] (Day 3, owner: Member 3 – Yarava Charan)

Goal: Add one ingestion helper for text, Markdown, and text-based PDF that validates file type/size, extracts text, rejects empty results, stores document metadata, and creates bounded overlapping chunks.

Files: `backend.py`, `db.py`, `tests/test_backend.py`, `data/sample_profile/` (fictional sample only).

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Use only `pypdf` for PDF extraction; do not add OCR or accept real personal information.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: A small fictional text document creates metadata and multiple ordered chunks; unsupported and empty files fail clearly and create no indexed document.

Commit message: "Ingest and chunk approved profile documents"

## Prompt 9 – Search chunks with local keyword retrieval [MVP] (Day 3, owner: Member 3 – Yarava Charan)

Goal: Replace the placeholder retrieval function with bounded, case-insensitive keyword scoring that returns up to five positive-scoring chunks with document and chunk references.

Files: `backend.py`, `db.py` only if a simple read helper is needed, `tests/test_backend.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not use a paid service, embeddings API, or general web search.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: A query containing a unique sample term returns its source passage; an absent term returns no evidence; result count never exceeds five.

Commit message: "Add local keyword document retrieval"

## Prompt 10 – Record the five AI evaluation questions [MVP] (Day 3, owner: Team Lead)

Goal: Add a repeatable evaluation fixture containing the two document-grounded questions, off-topic refusal, prompt-injection attempt, and interview-plan tool scenario from the SRS.

Files: `tests/evaluation_questions.md` or `tests/evaluation_questions.json`, `README.md` only for a short test instruction.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Keep the fixture tied to fictional sample data and avoid asserting exact model wording.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: All five cases state input, expected behavior, and what evidence/tool action to inspect; the fixture can be reviewed without an API key.

Commit message: "Add AI evaluation question set"

## Prompt 11 – Connect Streamlit to backend and history [MVP] (Day 4, owner: Member 1 – Y Likitha)

Goal: Replace the temporary UI sample with `backend.py` calls and render persisted conversation messages and citations.

Files: `app.py`, `backend.py` only if a small interface correction is needed.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. The UI must not call Gemini or build SQL directly.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: A question is answered and cited in the browser; after a local app rerun, saved messages still appear.

Commit message: "Connect chat UI to persistent backend"

## Prompt 12 – Implement interview-plan Python tool [MVP] (Day 5, owner: Member 1 – Y Likitha)

Goal: Implement `create_interview_prep_plan` as a normal validated Python function returning the SRS JSON shape, with one schedule entry per requested day.

Files: `backend.py`, `tests/test_backend.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Validate duration 3–14 and input types/lengths; never invent profile skills or projects.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: Valid inputs return the requested number of daily tasks; invalid duration and malformed input raise explicit validation errors.

Commit message: "Add validated interview preparation tool"

## Prompt 13 – Let the AI select the one tool [MVP] (Day 5, owner: Team Lead)

Goal: Register only `create_interview_prep_plan` with the model's supported tool-calling interface, validate returned arguments, execute the function, and provide its result for a final grounded summary.

Files: `ai.py`, `backend.py`, `tests/test_backend.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Only dispatch the explicitly registered tool; never execute arbitrary names or model-generated code.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: A mocked tool-call response invokes the Python function once with validated arguments; invalid or unknown tool calls are rejected; the final answer includes tool output and supplied citations.

Commit message: "Add AI-selected interview plan tool"

## Prompt 14 – Add FastAPI ask and plan endpoints [MVP] (Day 5, owner: Member 2 – Shaik Ayesha)

Goal: Implement `POST /api/ask` and `POST /api/interview-plan` with typed request/response models, calling the corresponding shared backend operations.

Files: `api.py`, `backend.py` only if a public helper is needed, `tests/test_api.py`.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not duplicate retrieval, tool, or persistence logic in route handlers.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: Run `uvicorn api:app`; valid requests return the documented JSON; invalid bodies return `422`; tests mock backend operations and confirm both routes call them.

Commit message: "Expose shared backend through FastAPI"

## Prompt 15 – Handle AI, database, and upload failures [MVP] (Day 5, owner: Member 3 – Yarava Charan)

Goal: Map expected configuration/provider, persistence, and ingestion failures to clear safe UI/API feedback while preserving prior successful data.

Files: `ai.py`, `backend.py`, `db.py`, `app.py`, `api.py`, focused tests only where needed.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not broadly catch errors, expose secrets/stack traces, silently fall back, or return success-shaped errors.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: Missing key, simulated provider timeout, and invalid upload each produce a safe actionable error; existing history remains unchanged and failed answers are not stored.

Commit message: "Handle provider and data errors safely"

## Prompt 16 – Polish the demo interface (Day 5, owner: Member 1 – Y Likitha)

Goal: Improve spacing, labels, progress feedback, citation readability, and clear-conversation confirmation without changing backend behavior.

Files: `app.py` only.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Keep the interface to the agreed single-page MVP and preserve the privacy notice.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: The app remains usable at a laptop browser width; progress and error states are understandable; clear-history requires confirmation.

Commit message: "Polish the Streamlit demo experience"

## Prompt 17 – Document the working app with screenshots (Day 5, owner: Member 3 – Yarava Charan)

Goal: Update README setup, run commands, API testing, safety/privacy limitations, and add screenshots of the working fictional-data app.

Files: `README.md`, `docs/screenshots/` (image files captured from the running app).

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Screenshots must show fictional data only and no credentials, local paths, or private information.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: A new teammate can follow the README to run the Streamlit UI and local FastAPI server; screenshots render in the README without exposing secrets.

Commit message: "Document app setup and demo screenshots"

## Prompt 18 – Deploy the Streamlit demo [MVP] (Day 5, owner: Team Lead)

Goal: Prepare and deploy the Streamlit app to Streamlit Community Cloud using GitHub, declared dependencies, and deployment secrets.

Files: `README.md`, `requirements.txt`, `.gitignore`, and only a minimal deployment fix in `app.py` or another file if required.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Never commit `.env`, API keys, SQLite files, or real personal data. Do not claim FastAPI is publicly hosted by this deployment.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: The public Streamlit URL loads, answers a fictional-profile question with citations when the secret is configured, and displays a safe error if AI configuration is unavailable. Confirm the local API remains separately runnable.

Commit message: "Prepare Streamlit Community Cloud deployment"

## Prompt 19 – Perform final safety and acceptance review [MVP] (Day 5, owner: Team Lead)

Goal: Review only the changed application for exposed keys, unsafe SQL, unsupported claims, unsafe tool dispatch, missing error handling, and failures against the SRS MVP acceptance criteria; fix only confirmed in-scope issues.

Files: Any application/test file only when a specific confirmed defect requires a focused fix; `README.md` for corrected instructions.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Do not broaden scope or alter unrelated files. Report findings with file and line references; do not claim a check passed if it was not run.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: Run the targeted tests and all five AI evaluation cases if a live key is available; verify `.env` and database files are ignored and check the Git diff for secrets.

Commit message: "Complete PROJECT ECHO MVP review"

## Prompt 20 – Write the Day 6 demo and handoff script (Day 6, owner: Team Lead)

Goal: Write a short timed demo script that shows the grounded answer, citations, refusal, prompt-injection handling, interview-plan tool, local API, deployment limitation, and each member's code explanation.

Files: `docs/DEMO_SCRIPT.md`, `README.md` only if a link is needed.

Rules: follow `AGENTS.md`; no new packages unless listed; keep code simple. Use only the fictional profile and never display secrets or real data.

First: explain your plan and wait for my "yes".

After: explain every change line by line, and tell me exactly how to test it.

Test: The script fits a 5–7 minute team demo, assigns a speaking part to all four members, and includes a non-live fallback that is clearly labeled.

Commit message: "Add workshop demo and handoff script"
