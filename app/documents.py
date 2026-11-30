import re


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