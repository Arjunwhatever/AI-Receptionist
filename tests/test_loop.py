import json

from app import calls
from app.agent import loop


def scripted(replies):
    it = iter(replies)
    return lambda messages, tools=None: next(it)


def test_respond_runs_tool_and_records_turns(db, tenant, service, monkeypatch):
    monkeypatch.setattr(loop, "chat", scripted([
        {"role": "assistant", "content": "", "tool_calls": [{"function": {
            "name": "get_available_slots",
            "arguments": {"service_id": service.id, "date": "2026-11-02"},
        }}]},
        {"role": "assistant", "content": "We have 9 AM free."},
    ]))
    call = calls.start_call(db, tenant.id)
    conversation = []

    answer = loop.respond(db, tenant.id, conversation, "Anything free on the 2nd?",
                          call_id=call.id)

    assert answer == "We have 9 AM free."
    turns = calls.get_transcript(db, tenant.id, call.id)
    assert [t.role for t in turns] == ["user", "tool", "assistant"]
    assert turns[1].tool_name == "get_available_slots"
    assert "09:00" in json.loads(turns[1].content)["result"]["available_times"]
    assert turns[2].latency_ms is not None


def test_respond_gives_up_after_too_many_tool_rounds(db, tenant, service, monkeypatch):
    looping = {"role": "assistant", "content": "", "tool_calls": [{"function": {
        "name": "get_available_slots",
        "arguments": {"service_id": service.id, "date": "2026-11-02"},
    }}]}
    monkeypatch.setattr(loop, "chat", lambda messages, tools=None: looping)
    answer = loop.respond(db, tenant.id, [], "hello")
    assert answer.startswith("Sorry")