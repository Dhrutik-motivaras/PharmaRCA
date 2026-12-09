import io
import pdfplumber


def pdf_to_text(data: bytes) -> str:
    """
    Extracts text from a PDF byte stream using pdfplumber,
    joining the text from all pages with newlines.
    """
    text_content = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_content.append(page_text)

    return "\n\n".join(text_content).strip()
