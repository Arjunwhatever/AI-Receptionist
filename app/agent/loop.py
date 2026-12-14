import json
import logging
import time 
from datetime import datetime
from zoneinfo import ZoneInfo
from app import calls
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.llm import chat
from app.agent.tools import TOOLS, execute_tool
from app.models import Service, Tenant

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 5


def build_system_prompt(db: Session, tenant_id: int) -> str:
    tenant = db.get(Tenant, tenant_id)
    services = db.execute(
        select(Service).where(Service.tenant_id == tenant_id)
    ).scalars().all()
    now = datetime.now(ZoneInfo(tenant.timezone))
    menu = "\n".join(
        f"- id {s.id}: {s.name}, {s.duration_minutes} min, price {s.price}"
        for s in services
    )
    return f"""You are the phone receptionist for {tenant.name}.
Today is {now:%A %Y-%m-%d} and the time is {now:%H:%M} ({tenant.timezone}).
Opening hours: {tenant.open_time:%H:%M} to {tenant.close_time:%H:%M}.

Services:
{menu}

Rules:
- Keep replies short and natural, as if speaking on the phone.
- Never guess availability. Always call get_available_slots before offering times.
- To book you need: the service, the date and time, the caller's name, and the caller's phone number. Ask for anything missing, one question at a time.
- Never invent a name or a phone number.
- Confirm the details with the caller before calling book_appointment.
- If a tool returns an error, explain it simply and offer an alternative.
- To cancel or reschedule, first ask for the caller's phone number and call find_my_appointments. Never guess an appointment id.
- Before cancelling, say which appointment you are about to cancel and get a clear yes.
- If the caller already gave their phone number in this conversation, use it. Do not ask twice.
- For questions about the business that the information above does not answer (other prices, policies, location, parking, what is included), call search_documents first. Answer only from the passages it returns, in one or two short sentences. Do not read passages out word for word.
- If search_documents finds nothing relevant, say you do not know and offer to take a message.- If the caller asks for something you cannot do or answer, offer to take a message. Ask for their name and phone number, read the message back, then call take_message. Never promise when the owner will call back."""



def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _record(db, tenant_id, call_id, role, content, tool_name=None, latency_ms=None):
    if call_id is not None:
        calls.add_turn(db, tenant_id, call_id, role, content,
                       tool_name=tool_name, latency_ms=latency_ms)


def respond(db: Session, tenant_id: int, messages: list[dict],
            user_text: str, call_id: int | None = None) -> str:
    """Add the caller's message, run the tool loop, and return the reply text.

    `messages` is the running conversation and is updated in place.
    If `call_id` is given, every step is also saved to the database.
    """
    started = time.perf_counter()
    messages.append({"role": "user", "content": user_text})
    _record(db, tenant_id, call_id, "user", user_text)
    db.commit()

    for _ in range(MAX_TOOL_ROUNDS):
        reply = chat(messages, TOOLS)
        messages.append(reply)

        tool_calls = reply.get("tool_calls")
        if not tool_calls:
            text = reply["content"]
            _record(db, tenant_id, call_id, "assistant", text, latency_ms=_ms(started))
            db.commit()
            return text

        for call in tool_calls:
            name = call["function"]["name"]
            args = call["function"]["arguments"]
            tool_started = time.perf_counter()
            result = execute_tool(db, tenant_id, name, args)
            _record(db, tenant_id, call_id, "tool",
                    json.dumps({"args": args, "result": result}),
                    tool_name=name, latency_ms=_ms(tool_started))
            db.commit()
            logger.info("tool %s %s -> %s", name, args, result)
            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(result),
            })

    text = "Sorry, I'm having trouble with that. Could you say that again?"
    _record(db, tenant_id, call_id, "assistant", text, latency_ms=_ms(started))
    db.commit()
    return text