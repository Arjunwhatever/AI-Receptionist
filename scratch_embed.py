import math

from app.embeddings import embed


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


passages = [
    "We are open Monday to Saturday from 9 AM to 5 PM.",
    "A haircut costs 500 rupees and a beard trim costs 250 rupees.",
    "Free parking is available behind the building.",
]
passage_vectors = embed(passages)

for question in ["What time do you open?", "How much is a haircut?", "Where can I park?"]:
    query_vector = embed([question], kind="query")[0]
    scores = [(round(cosine(query_vector, v), 3), p) for p, v in zip(passages, passage_vectors)]
    print("\n" + question)
    for score, passage in sorted(scores, reverse=True):
        print(f"  {score}  {passage}")