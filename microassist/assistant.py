
"""One function for the web page: ask(text) -> Reply (SCRUM-18).

It does the same steps as main.py (router, then the chosen agent, then the
verification check for recommendations) but returns the results as data,
so the Streamlit page can show the agent, the answer, the verification and
the database searches the AI made in separate boxes.
"""

from dataclasses import dataclass, field

import errors
from microassist import database
from microassist.debugger import get_debug_help
from microassist.recommender import get_recommendation
from microassist.router import CLARIFICATION, DEBUGGING, SELECTION, route
from microassist.verifier import verify

AGENT_LABELS = {
    SELECTION: "Recommendation agent",
    DEBUGGING: "Debugging agent",
}


@dataclass
class Reply:
    agent: str
    label: str
    text: str
    verification: dict = None
    searches: list = field(default_factory=list)


def ask(text):
    """Send one request through the router and the right agent."""

    text = (text or "").strip()

    if not text:
        raise errors.MicroAssistError(errors.EMPTY_INPUT)

    searches_before = len(database.SEARCH_LOG)

    agent = route(text)

    if agent == SELECTION:
        answer = get_recommendation(text)
        result = verify(answer)

    elif agent == DEBUGGING:
        answer = get_debug_help(text)
        result = None

    else:
        answer = CLARIFICATION
        result = None

    return Reply(
        agent=agent,
        label=AGENT_LABELS.get(agent, "MicroAssist"),
        text=answer,
        verification=result,
        searches=database.SEARCH_LOG[searches_before:],
    )
