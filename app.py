import json
import os
import sqlite3

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

import ai
import backend
import db


for secret_name in ("GROQ_API_KEY", "GROQ_MODEL"):
    if not os.getenv(secret_name, "").strip():
        try:
            secret_value = st.secrets.get(secret_name, "")
        except StreamlitSecretNotFoundError:
            secret_value = ""
        if isinstance(secret_value, str) and secret_value.strip():
            os.environ[secret_name] = secret_value.strip()


st.set_page_config(
    page_title="PROJECT ECHO | Digital Twin",
    layout="centered",
)

with st.container(border=True):
    st.badge("PERSONAL KNOWLEDGE ASSISTANT", color="blue")
    st.title("PROJECT ECHO", icon=":material/graphic_eq:")
    st.markdown("### Build your own digital twin")
    st.caption(
        "Ask about a profile's skills, projects, and goals. "
        "Answers are grounded in the documents you choose to index."
    )

st.warning(
    "Use fictional or public sample information only. "
    "This workshop demo is shared; do not enter private or confidential data.",
    title="Privacy first",
    icon=":material/lock:",
)

with st.container(border=True):
    st.subheader("Profile documents", icon=":material/folder_open:")
    st.caption(
        "Add approved text, Markdown, or text-based PDF files as answer sources."
    )
    uploaded_file = st.file_uploader(
        "Upload a profile document",
        type=["txt", "md", "pdf"],
        accept_multiple_files=False,
        help="Scanned PDFs are not supported. Use fictional or public sample data.",
    )
    source_type = st.selectbox(
        "Document type",
        [
            "resume",
            "portfolio",
            "certificate",
            "skills",
            "project",
            "goals",
            "other",
        ],
    )

    if st.button(
        "Index document",
        type="primary",
        icon=":material/upload_file:",
        width="stretch",
    ):
        if uploaded_file is None:
            st.warning("Choose a .txt, .md, or text-based .pdf file first.")
        else:
            try:
                with st.spinner("Validating and indexing the document..."):
                    upload_result = backend.ingest_document(
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        source_type,
                    )
            except sqlite3.Error:
                st.error(
                    "The document could not be saved. "
                    "Check the local database and try again."
                )
            except ValueError as error:
                st.error(str(error))
            else:
                st.success(
                    f"Indexed {upload_result['filename']} "
                    f"with {upload_result['chunk_count']} text chunks."
                )

try:
    documents = db.get_documents(db.DEFAULT_DB_PATH)
except sqlite3.Error:
    st.error(
        "Indexed documents could not be loaded. "
        "Check the local database and try again."
    )
else:
    if documents:
        st.caption(f"{len(documents)} profile document(s) indexed")
        with st.expander(
            "View indexed documents",
            icon=":material/library_books:",
        ):
            for document in documents:
                st.markdown(f"**{document['filename']}**")
                st.caption(
                    f"{document['source_type']} · "
                    f"{document['chunk_count']} text chunks"
                )
    else:
        st.caption(
            "No profile documents indexed yet. Add one above to enable "
            "document-grounded answers and citations."
        )

conversation_id = st.session_state.get("conversation_id")

st.subheader("Your conversation", icon=":material/forum:")
if conversation_id is not None:
    clear_columns = st.columns([3, 1], vertical_alignment="center")
    with clear_columns[0]:
        st.caption("Review answers alongside their supporting passages.")
    with clear_columns[1]:
        if st.button(
            "Clear chat",
            icon=":material/delete:",
            width="stretch",
        ):
            st.session_state["confirm_clear_conversation"] = True

    if st.session_state.get("confirm_clear_conversation"):
        st.warning(
            "This removes the current conversation and its saved messages. "
            "Indexed documents will remain.",
            title="Confirm clearing this chat",
        )
        confirm_columns = st.columns(2)
        with confirm_columns[0]:
            if st.button(
                "Yes, clear chat",
                type="primary",
                width="stretch",
            ):
                try:
                    backend.clear_conversation(conversation_id)
                except sqlite3.Error:
                    st.error(
                        "The conversation could not be cleared. "
                        "Check the local database and try again."
                    )
                except ValueError as error:
                    st.error(str(error))
                else:
                    st.session_state.pop("conversation_id", None)
                    st.session_state.pop("confirm_clear_conversation", None)
                    st.rerun()
        with confirm_columns[1]:
            if st.button("Keep conversation", width="stretch"):
                st.session_state.pop("confirm_clear_conversation", None)
                st.rerun()

with st.container(border=True):
    if conversation_id is not None:
        try:
            history = backend.get_conversation_history(conversation_id)
            if not history:
                st.caption("Your chat is ready. Ask your first question below.")
            for message in history:
                role = message["role"]
                content = message["content"]
                if not isinstance(role, str) or role not in {"user", "assistant"}:
                    raise ValueError("Stored chat history contains an invalid role.")
                if not isinstance(content, str):
                    raise ValueError("Stored chat history contains invalid message text.")

                with st.chat_message(role):
                    st.markdown(content)
                    if role == "assistant":
                        citations_json = message["citations_json"]
                        if not isinstance(citations_json, str):
                            raise ValueError("Stored citation data is invalid.")
                        citations = json.loads(citations_json)
                        if not isinstance(citations, list):
                            raise ValueError("Stored citation data must be a list.")
                        st.caption("Supporting sources")
                        if not citations:
                            st.info(
                                "No supporting document passages were found; "
                                "citations are unavailable."
                            )
                        else:
                            with st.expander(
                                f"View {len(citations)} supporting source"
                                f"{'s' if len(citations) != 1 else ''}",
                                icon=":material/description:",
                                expanded=False,
                            ):
                                for citation in citations:
                                    if not isinstance(citation, dict):
                                        raise ValueError("A stored citation is invalid.")
                                    title = citation["document_title"]
                                    document_id = citation["document_id"]
                                    chunk_id = citation["chunk_id"]
                                    excerpt = citation["excerpt"]
                                    if not isinstance(title, str) or not isinstance(
                                        excerpt, str
                                    ):
                                        raise ValueError("A stored citation is invalid.")
                                    st.markdown(
                                        f"**{title}** · document {document_id}, "
                                        f"chunk {chunk_id}"
                                    )
                                    st.caption(excerpt)
        except sqlite3.Error:
            st.error(
                "Chat history could not be loaded. "
                "Check the local database and try again."
            )
        except (json.JSONDecodeError, ValueError) as error:
            st.error(str(error))
    else:
        st.markdown("Your chat will appear here.")
        st.caption(
            "Ask a question below to get an answer grounded in indexed profile "
            "documents."
        )

with st.container(border=True):
    st.subheader("Ask about the profile", icon=":material/chat:")
    st.caption(
        "Try asking about skills, project experience, or career goals in the "
        "indexed documents."
    )
    with st.form("question_form", border=False):
        question = st.text_input(
            "Your question",
            placeholder="For example: Which skills did the student use in a project?",
            max_chars=1000,
        )
        submitted = st.form_submit_button(
            "Send question",
            type="primary",
            icon=":material/send:",
            width="stretch",
        )

if submitted:
    if not question.strip():
        st.warning("Enter a question before sending.")
    else:
        try:
            with st.spinner(
                "Searching approved documents and preparing an answer..."
            ):
                result = backend.answer_question(
                    question.strip(),
                    conversation_id=conversation_id,
                )
        except (
            ai.AIConfigurationError,
            ai.AIRequestError,
            ai.AIServiceError,
        ) as error:
            st.error(str(error))
        except sqlite3.Error:
            st.error(
                "Chat history could not be saved or loaded. "
                "Check the local database and try again."
            )
        except ValueError as error:
            st.error(str(error))
        else:
            st.session_state["conversation_id"] = result["conversation_id"]
            st.rerun()
