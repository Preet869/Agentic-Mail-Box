"""
Shared fixtures. Nothing here touches the network: Gmail and Claude are
replaced at their edges, and each test gets its own temporary SQLite database.
"""

import os

# config.Settings needs a key at import time. This one is never used.
os.environ["ANTHROPIC_API_KEY"] = "test-key"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import database
import main
from agent import AgentResult
from gmail_client import ParsedEmail


@pytest.fixture
def incoming_email():
    return ParsedEmail(
        gmail_id="gmail-1",
        thread_id="gmail-1",
        sender_name="Sam Lee",
        sender_email="sam@example.com",
        subject="Meeting on Friday",
        body="Can we meet on Friday?",
    )


@pytest.fixture
def sent(monkeypatch):
    """Records every email that would have gone out through Gmail."""
    outbox = []
    monkeypatch.setattr(main, "send_reply", lambda **email: outbox.append(email))
    return outbox


@pytest.fixture
def drafts_generated(monkeypatch):
    """Replaces the Claude pipeline and records which emails it was run on."""
    calls = []

    def fake_pipeline(email):
        calls.append(email.gmail_id)
        return AgentResult(
            priority_score=3,
            priority_label="Medium",
            detected_tone="friendly",
            identified_tasks=["confirm Friday"],
            summary="Sam wants to meet.",
            tools_used=[],
            agent_draft_v1="First draft",
            self_critique=[],
            final_draft="Hi Sam, Friday works.",
        )

    monkeypatch.setattr(main, "generate_draft_reply", fake_pipeline)
    return calls


@pytest.fixture
def client(monkeypatch, tmp_path, incoming_email, sent, drafts_generated):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(
        database, "AsyncSessionLocal", async_sessionmaker(engine, expire_on_commit=False)
    )
    monkeypatch.setattr(main, "get_one_unread_email", lambda: incoming_email)
    with TestClient(main.app) as test_client:
        yield test_client


@pytest.fixture
def draft(client):
    """A draft that is waiting for a person to review it."""
    return client.get("/api/email/fetch").json()["session"]
