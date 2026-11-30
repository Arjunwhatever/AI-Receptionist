from app.documents import chunk_text


def test_empty_text_gives_no_chunks():
    assert chunk_text("   \n\n ") == []


def test_short_text_is_one_chunk():
    assert chunk_text("We open at 9.") == ["We open at 9."]


def test_paragraphs_are_packed_up_to_the_limit():
    text = "aaaa\n\nbbbb\n\ncccc"
    assert chunk_text(text, max_chars=10) == ["aaaa\n\nbbbb", "cccc"]


def test_long_paragraph_splits_on_word_boundaries():
    text = " ".join(["word"] * 50)
    chunks = chunk_text(text, max_chars=100)
    assert all(len(c) <= 100 for c in chunks)
    assert all(c == c.strip() for c in chunks)
    assert " ".join(chunks).split() == text.split()


def test_no_words_are_lost():
    text = ("Haircut: 500 rupees.\n\nBeard trim: 250 rupees.\n\n"
            + "Cancellation policy applies. " * 40)
    chunks = chunk_text(text, max_chars=120)
    assert all(len(c) <= 120 for c in chunks)
    assert " ".join(chunks).split() == text.split()


def test_oversized_word_is_hard_cut():
    assert chunk_text("x" * 25, max_chars=10) == ["x" * 10, "x" * 10, "x" * 5]