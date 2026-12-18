import io
import re
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PyPdfError
from sqlalchemy import delete, select, func
from sqlalchemy.orm import Session

from app.booking import InvalidDetails, NotFound
from app.embeddings import embed
from app.models import Document, DocumentChunk, Tenant


# ---------- chunking ----------

def _split_long(paragraph: str, max_chars: int) -> list[str]:
    """Split one long paragraph into lines of at most max_chars, on word boundaries."""
    pieces = []
    current = ""
    for word in paragraph.split():
        # A single word longer than the limit is the one case where a word gets cut.
        while len(word) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(word[:max_chars])
            word = word[max_chars:]
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= max_chars:
            current += " " + word
        else:
            pieces.append(current)
            current = word
    if current:
        pieces.append(current)
    return pieces


def chunk_text(text: str, max_chars: int = 800) -> list[str]:
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")

    # 1. Paragraphs: split on blank lines, strip, drop empties.
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text)]

    # 2. Keep short paragraphs whole, break long ones on word boundaries.
    pieces = []
    for paragraph in paragraphs:
        if not paragraph:
            continue
        if len(paragraph) <= max_chars:
            pieces.append(paragraph)
        else:
            pieces.extend(_split_long(paragraph, max_chars))

    # 3. Pack pieces into chunks without going over max_chars.
    chunks = []
    current = ""
    for piece in pieces:
        if not current:
            current = piece
        elif len(current) + 2 + len(piece) <= max_chars:
            current += "\n\n" + piece
        else:
            chunks.append(current)
            current = piece
    if current:
        chunks.append(current)
    return chunks


# ---------- PDF ----------

def extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InvalidDetails("Password-protected PDFs are not supported")
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except PyPdfError as error:
        raise InvalidDetails("That file is not a readable PDF") from error

    text = "\n\n".join(page for page in pages if page)
    if not text:
        raise InvalidDetails(
            "The PDF has no readable text (scanned PDFs are not supported)"
        )
    return text


# ---------- storage and search ----------

@dataclass
class Hit:
    content: str
    filename: str
    score: float


def search(db: Session, tenant_id: int, question: str,
           limit: int = 4, min_score: float = 0.0) -> list[Hit]:
    query_vector = embed([question], kind="query")[0]
    distance = DocumentChunk.embedding.cosine_distance(query_vector)
    rows = db.execute(
        select(DocumentChunk.content, Document.filename, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.tenant_id == tenant_id)
        .order_by(distance)
        .limit(limit)
    ).all()
    hits = [Hit(row.content, row.filename, 1 - row.distance) for row in rows]
    return [hit for hit in hits if hit.score >= min_score]


def add_document(db: Session, tenant_id: int, filename: str, text: str,
                 max_chars: int = 800) -> Document:
    if db.get(Tenant, tenant_id) is None:
        raise NotFound("Business not found")

    chunks = chunk_text(text, max_chars)
    if not chunks:
        raise InvalidDetails("The document has no text")

    # Embedding is slow and can fail, so do it before touching the database.
    vectors = embed(chunks)

    document = Document(tenant_id=tenant_id, filename=filename)
    db.add(document)
    db.flush()

    for index, (content, vector) in enumerate(zip(chunks, vectors)):
        db.add(DocumentChunk(
            document_id=document.id,
            tenant_id=tenant_id,
            chunk_index=index,
            content=content,
            embedding=vector,
        ))
    db.flush()
    return document


def delete_document(db: Session, tenant_id: int, document_id: int) -> None:
    document = db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == tenant_id,
        )
    ).scalar_one_or_none()
    if document is None:
        raise NotFound("Document not found")

    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    db.delete(document)
    db.flush()


def list_documents(db: Session, tenant_id: int) -> list[dict]:
    rows = db.execute(
        select(Document.id, Document.filename, Document.created_at,
               func.count(DocumentChunk.id).label("chunks"))
        .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
        .where(Document.tenant_id == tenant_id)
        .group_by(Document.id)
        .order_by(Document.id)
    ).all()
    return [
        {"id": r.id, "filename": r.filename, "created_at": r.created_at, "chunks": r.chunks}
        for r in rows
    ]