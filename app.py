
"""MicroAssist web interface (SCRUM-18).

Run with: py -m streamlit run app.py

The page uses the existing router, agents, and verification module.
Each answer displays its agent, verification result, and database searches.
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


# ---- Verification result ----

def show_verification(result):
    """Display the database verification result."""

    names = sorted({
        db_name for _, db_name in result["verified"]
    })

    problems = (
        [
            f"Part **{p}** is not in the database"
            for p in result["unverified_parts"]
        ]
        +
        [
            f"**{s}** does not match the database"
            for s in result["unverified_specs"]
        ]
    )

    if problems:
        st.warning(
            "**Verification:** some details could not be verified. "
            "Check the official datasheet before relying on them.\n\n"
            + "\n".join(f"- {p}" for p in problems)
            + (
                f"\n\nVerified in database: {', '.join(names)}"
                if names else ""
            )
        )

    elif names:
        st.success(
            f"**Verified in database:** {', '.join(names)}. "
            "All named parts and clock/memory values match."
        )

    else:
        st.info(
            "**Verification:** no microcontroller from the database "
            "was named in this answer."
        )


# ---- Database search history ----

def show_searches(searches):
    """Display the database searches performed by the AI."""

    with st.expander(
        f"Database searches made by the AI ({len(searches)})"
    ):

        for search in searches:

            filters = {
                k: v
                for k, v in search["arguments"].items()
                if k != "max_results" and v not in ("", False, 0)
            }

            found = ", ".join(
                search["result_ids"]
            ) or "nothing found"

            st.markdown(
                f"- `search_microcontrollers({filters})` → {found}"
            )


# ---- Display assistant response ----

def show_reply(reply):
    """Display the agent, answer, verification and searches."""

    st.markdown(f"**[{reply.label}]**")

    st.markdown(reply.text)

    if reply.verification is not None:
        show_verification(reply.verification)

    if reply.searches:
        show_searches(reply.searches)


# ---- Display chat message ----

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

# Receive a new message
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

