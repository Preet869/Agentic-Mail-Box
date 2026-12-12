"""The model proposes a tool call; our code decides what actually runs."""

from datetime import date

import pytest
from langchain_core.messages import AIMessage

import agent
from tools import TOOL_MAP


class ModelReplying:
    """Stands in for Claude and always gives the same reply."""

    def __init__(self, *tool_calls):
        self.reply = AIMessage(content="", tool_calls=list(tool_calls))

    def invoke(self, messages):
        return self.reply


def tool_call(name, **args):
    return {"name": name, "args": args, "id": "call-1"}


@pytest.fixture
def run_tool_step(monkeypatch):
    def run(*tool_calls):
        monkeypatch.setattr(agent, "_llm_with_tools", ModelReplying(*tool_calls))
        return agent._run_tool_step("Sam", "Meeting", "Can we meet on Friday?", {})

    return run


def test_the_model_has_no_tool_that_can_send_email():
    assert set(TOOL_MAP) == {"get_current_date", "check_holidays", "scrape_url"}


def test_no_tool_runs_when_the_model_asks_for_none(run_tool_step):
    context, log = run_tool_step()

    assert context == ""
    assert log == []


def test_a_requested_tool_runs_and_its_result_reaches_the_draft(run_tool_step):
    context, log = run_tool_step(tool_call("get_current_date"))

    assert log[0]["tool"] == "get_current_date"
    assert date.today().isoformat() in log[0]["result"]
    assert date.today().isoformat() in context


def test_a_made_up_tool_is_refused_without_crashing(run_tool_step):
    _, log = run_tool_step(tool_call("send_email", to="sam@example.com"))

    assert log[0]["result"] == "Unknown tool: send_email"


def test_bad_arguments_become_an_error_message_not_a_crash(run_tool_step):
    _, log = run_tool_step(tool_call("check_holidays", wrong_name="2026-12-25"))

    assert log[0]["result"].startswith("Tool error:")
