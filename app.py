
"""MicroAssist web interface (SCRUM-18). Run with: streamlit run app.py

The page is only a user interface: every request goes through the same
router, agents and verification check as the terminal app (microassist/).
"""

import os

import streamlit as st
from dotenv import load_dotenv

import errors
from microassist.assistant import ask
from microassist.recommender import DEFAULT_MODEL

load_dotenv()

st.set_page_config(
    page_title="MicroAssist",
    page_icon="🔧"
)


def show_reply(reply):
    """Show one answer from MicroAssist."""
    st.markdown(f"**[{reply.label}]**")
    st.markdown(reply.text)


def show_message(message):
    """Display one message in the chat."""

    with st.chat_message(message["role"]):

        if message["role"] == "user":
            st.markdown(message["text"])

        elif "error" in message:
            st.error(message["error"])

        else:
            show_reply(message["reply"])


# ---- Sidebar ----

with st.sidebar:

    st.header("MicroAssist")

    st.write(
        "Describe a project to get a microcontroller recommendation, "
        "or describe a problem to get debugging help."
    )

    st.caption(
        f"Model: {os.getenv('MICROASSIST_MODEL', DEFAULT_MODEL)}"
    )

    if st.button("Clear chat"):
        st.session_state.history = []
        st.rerun()


# ---- Main page ----

st.title("🔧 MicroAssist")

st.caption(
    "Microcontroller selection and debugging assistant, "
    "powered by Google Gemini"
)

# Initialize chat history
if "history" not in st.session_state:
    st.session_state.history = []

# Display previous messages
for message in st.session_state.history:
    show_message(message)

# Chat input
request = st.chat_input(
    "Describe your project requirements or your problem"
)

if request:

    user_message = {
        "role": "user",
        "text": request
    }

    st.session_state.history.append(user_message)

    show_message(user_message)

    with st.spinner("Asking Google AI..."):

        try:
            answer_message = {
                "role": "assistant",
                "reply": ask(request)
            }

        except errors.MicroAssistError as exc:
            answer_message = {
                "role": "assistant",
                "error": str(exc)
            }

    st.session_state.history.append(answer_message)

    show_message(answer_message)
