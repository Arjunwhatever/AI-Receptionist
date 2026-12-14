from app.db import SessionLocal
from app import documents

TEXT = """Haircut costs 500 rupees. Beard trim costs 250 rupees.

We are open Monday to Saturday from 9 AM to 5 PM. Closed on Sundays.

Free parking is available behind the building.

Cancellations are free up to 24 hours before the appointment."""

QUESTIONS = [
    "What time do you open?",
    "How much is a haircut?",
    "Where can I park?",
    "Can I cancel my booking?",
    "Do you do bridal makeup?",        # not in the document
    "What is the capital of France?",  # nothing to do with it
]

with SessionLocal() as db:
    documents.add_document(db, 1, "info.txt", TEXT, max_chars=120)
    db.commit()
    for question in QUESTIONS:
        print("\n" + question)
        for hit in documents.search(db, 1, question, limit=2):
            print(f"  {hit.score:.3f}  {hit.content[:60]!r}")