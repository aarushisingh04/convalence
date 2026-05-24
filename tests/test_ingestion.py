import pytest
from pydantic import ValidationError

from ingestion.schema import ConversationIn


def test_conversation_payload_accepts_valid_turns() -> None:
    payload = ConversationIn(
        session_id="sess_test",
        agent_id="support-bot-v2",
        turns=[
            {
                "role": "user",
                "content": "I need help with billing",
                "ts": "2026-05-01T09:00:00Z",
            }
        ],
    )

    # This test stays intentionally small because the main goal is to lock the basic payload contract in place.
    assert payload.turns[0].role == "user"


def test_conversation_payload_strips_identity_fields() -> None:
    payload = ConversationIn(
        session_id="  sess_trim  ",
        agent_id="  support-bot-v2  ",
        turns=[
            {
                "role": "user",
                "content": "  I need help with billing  ",
                "ts": "2026-05-01T09:00:00Z",
            }
        ],
    )

    assert payload.session_id == "sess_trim"
    assert payload.agent_id == "support-bot-v2"
    assert payload.turns[0].content == "I need help with billing"


def test_conversation_payload_rejects_blank_turn_content() -> None:
    with pytest.raises(ValidationError):
        ConversationIn(
            session_id="sess_test",
            agent_id="support-bot-v2",
            turns=[
                {
                    "role": "user",
                    "content": "   ",
                    "ts": "2026-05-01T09:00:00Z",
                }
            ],
        )
