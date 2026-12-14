from app.db import SessionLocal
from app import documents

QUESTIONS = [
    "is there parking at the salon",
    "do you have parking",
    "cancellation policy free cancellation",
    "do you do bridal makeup",
    "do you offer facials",
    "can I pay by card",
    "what is the capital of France",
]

with SessionLocal() as db:
    for q in QUESTIONS:
        top = documents.search(db, 1, q, limit=1)[0]
        print(f"{top.score:.3f}  {q:40}  {top.content[:45]!r}")