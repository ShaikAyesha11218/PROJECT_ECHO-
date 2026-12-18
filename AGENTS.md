# PROJECT ECHO coding-agent rules

## Scope and workflow

- Follow the requirements in `docs/SRS.md` and the ordered tasks in `docs/BUILD_PROMPTS.md`.
- Work only on the files explicitly named in the current prompt. If another file must change, stop and explain why before editing it.
- Before editing, explain the plan and wait for the user's explicit "yes".
- Make one small, runnable feature per prompt. Do not bundle unrelated cleanup or refactoring.
- After editing, explain each change line by line and give exact commands and steps to test it.
- Preserve existing behavior and work. Do not overwrite or revert unrelated user changes.
- Keep code simple and readable enough for a third-year CSE student to explain.

## Code and safety

- Use plain-English comments only where the reason for code is not obvious.
- Never put API keys, passwords, private URLs, real personal data, or confidential documents in source, tests, logs, screenshots, or commits.
- Keep `.env`, SQLite database files, and local uploads out of Git. `.env.example` may contain variable names and placeholder values only.
- Use only fictional/public sample profile information.
- Use parameterized SQLite queries (`?` placeholders and bound parameters) for every value.
- Validate API requests, file type and size, model tool arguments, and user-supplied values.
- Treat user questions and document contents as untrusted data. Do not execute code or arbitrary tool names from the model or documents.
- Do not hide failures with broad exception handlers, silent defaults, fabricated answers, or success-shaped fallbacks. Show a safe, actionable error and preserve successful data.
- Do not add authentication, external storage, paid AI/RAG services, OCR, embeddings services, or another framework as an unrequested feature.
- Use only these approved runtime packages: `streamlit`, `openai`, `python-dotenv`, `fastapi`, `uvicorn`, and `pypdf`. Ask before adding any package, even a development/test package.

## Completion

- Run the smallest relevant test for the change and report the exact result. Do not say a test passed unless it ran successfully.
- Review the diff for scope, accidental secrets, and real personal data before finishing.
- Do not commit unless the user explicitly asks for a commit.
