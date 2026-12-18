# PROJECT ECHO – Build Your Own Digital Twin

A workshop personal knowledge assistant grounded in deliberately approved profile documents. Use fictional or public sample information only. This demo has no accounts and is not suitable for private documents.

## Requirements

- Python 3.11 or newer
- The runtime packages listed in `requirements.txt`
- A Groq API key only if you want live AI answers

## Set up on Windows PowerShell

From the project folder:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, use the environment's interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a local `.env` file and set:

```text
GROQ_API_KEY=your_new_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

Create a new key in Groq Console; do not reuse any key that was exposed in chat. Do not commit `.env`, share it, or put a real key in source files. The app can start without a key, but AI requests return a safe configuration error.

## Run the Streamlit app

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Streamlit prints a local URL; open it in a browser. Stop the server with `Ctrl+C`.

Ask only about fictional or public profile documents. The app searches approved documents, saves conversation messages in the local SQLite database, shows citations, and supports validated interview-plan requests.

Use the **Profile documents** uploader to index a `.txt`, `.md`, or text-based `.pdf` file. Choose a document type before indexing. Files larger than 5 MB, unsupported formats, empty text, and scanned PDFs are rejected. Re-uploading identical file content reuses the existing document and does not add duplicate chunks.

## Prepare Streamlit Community Cloud

This workspace is not currently a Git repository, so there is no GitHub remote or public URL to publish here. Prepare a GitHub repository with these files, without committing `.env`, `.streamlit/secrets.toml`, `echo.db`, or SQLite sidecar files:

```text
app.py
ai.py
backend.py
db.py
api.py
requirements.txt
README.md
docs/screenshots/
```

On Streamlit Community Cloud:

1. Create or sign in to a Streamlit account.
2. Connect the GitHub repository.
3. Select `app.py` as the entry point.
4. Under app secrets, add:

```toml
GROQ_API_KEY = "your_new_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-20b"
```

5. Deploy the app and test the public URL with fictional profile questions.
6. Remove or replace secrets before any public demonstration if live AI use is not available.

The app displays a safe configuration error when the key or model secret is unavailable. Streamlit Community Cloud deployment hosts only `app.py`; FastAPI remains local unless separately deployed and verified.

## Run the local FastAPI server

Open a second PowerShell window in the project folder:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for interactive API testing.

Example ask request:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/ask" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"question":"Which fictional project was built?"}'
```

Example interview-plan request:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/interview-plan" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"career_goal":"Backend developer","days":7}'
```

The FastAPI server remains local unless separately deployed. The Streamlit deployment is a separate entry point and should not claim that this API is publicly hosted.

## Demo screenshots

The screenshots use fictional interface content only and contain no credentials or private paths.

![PROJECT ECHO Streamlit demo](docs/screenshots/streamlit-demo.png)

![Local FastAPI documentation](docs/screenshots/api-docs.png)

## Day 6 demo

The timed team demo and handoff script is in
[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). It includes a clearly labeled
non-live fallback.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```

## Safety and privacy

- Enter fictional or public sample information only.
- Do not enter credentials, private documents, passwords, or confidential profile data.
- Profile answers use retrieved approved passages and should cite supporting sources.
- Unsupported questions are refused or reported as missing from the profile.
- Prompt-injection text is treated as untrusted data.
- Failed AI calls are not saved as successful assistant answers.
- Invalid uploads are rejected before indexing.
- SQLite is local demo persistence and is excluded from Git.
- Clearing a conversation from the Streamlit UI removes that conversation and its messages from the local SQLite database.
- API and AI failures use safe messages without provider secrets or stack traces.

## Git safety

The `.gitignore` excludes environment files, local SQLite databases, upload files, and Python-generated files. The workspace may need to be initialized as a Git repository before `git check-ignore` can be used to verify ignore rules.

## Project layout

- `app.py` – Streamlit demo interface
- `backend.py` – shared application, retrieval, persistence, and plan logic
- `db.py` – SQLite helpers
- `ai.py` – Groq OpenAI-compatible client and tool registration
- `api.py` – local FastAPI routes
- `tests/` – backend, database, API, and UI tests

