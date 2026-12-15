import io

import pytest
from reportlab.pdfgen import canvas

from app import booking, documents


def make_pdf(pages: list[list[str]]) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for lines in pages:
        y = 800
        for line in lines:
            pdf.drawString(72, y, line)
            y -= 20
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_text_from_every_page_is_extracted_in_order():
    pdf = make_pdf([["Haircut 500 rupees"], ["Parking behind the building"]])
    text = documents.extract_pdf_text(pdf)
    assert text.index("Haircut") < text.index("Parking")


def test_pages_are_separated_by_a_blank_line():
    pdf = make_pdf([["Page one text"], ["Page two text"]])
    assert "\n\n" in documents.extract_pdf_text(pdf)


def test_not_a_pdf_is_rejected():
    with pytest.raises(booking.InvalidDetails):
        documents.extract_pdf_text(b"this is not a pdf")


def test_pdf_without_text_is_rejected():
    with pytest.raises(booking.InvalidDetails):
        documents.extract_pdf_text(make_pdf([[]]))