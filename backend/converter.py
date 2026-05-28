"""
converter.py — Conversion routing engine
Routes input/output format pairs to the correct tool:
  - LibreOffice headless (soffice)
  - Pandoc
  - pdf2docx
  - pdfminer.six
  - openpyxl
  - python-docx
"""

import os
import subprocess
import uuid
from dotenv import load_dotenv

load_dotenv()

# ── LibreOffice path (Windows) ────────────────────────────────────────────────
LIBREOFFICE_PATH = os.getenv(
    "LIBREOFFICE_PATH",
    r"C:\Program Files\LibreOffice\program\soffice.exe"
)


# ── LibreOffice headless ──────────────────────────────────────────────────────
def convert_with_libreoffice(input_path: str, output_dir: str, target_format: str) -> str:
    """
    Convert a file using LibreOffice headless mode.
    Returns the path of the converted output file.
    """
    # Always use absolute paths — LibreOffice runs from its own cwd,
    # so relative paths fail to resolve otherwise
    abs_input  = os.path.abspath(input_path)
    abs_outdir = os.path.abspath(output_dir)

    cmd = [
        LIBREOFFICE_PATH,
        "--headless",
        "--norestore",
        "--nofirststartwizard",
        "--convert-to", target_format,
        "--outdir", abs_outdir,
        abs_input,
    ]
    # Run from LibreOffice's own program dir so it can find its platform libraries
    lo_cwd = os.path.dirname(LIBREOFFICE_PATH)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=90, cwd=lo_cwd)
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice failed: {result.stderr.strip()}")

    # LibreOffice names the output file as <original_basename>.<target_format>
    basename = os.path.splitext(os.path.basename(abs_input))[0]
    output_path = os.path.join(abs_outdir, f"{basename}.{target_format}")

    if not os.path.exists(output_path):
        raise RuntimeError(
            f"LibreOffice ran but output not found at: {output_path}\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
    return output_path


# ── Pandoc ────────────────────────────────────────────────────────────────────
def convert_with_pandoc(input_path: str, output_path: str) -> str:
    """Convert using Pandoc. Returns output path."""
    cmd = ["pandoc", input_path, "-o", output_path]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"Pandoc failed: {result.stderr.strip()}")
    if not os.path.exists(output_path):
        raise RuntimeError(f"Pandoc ran but output not found at: {output_path}")
    return output_path


# ── pdf2docx ──────────────────────────────────────────────────────────────────
def convert_pdf_to_docx(input_path: str, output_path: str) -> str:
    """Convert PDF → DOCX using pdf2docx."""
    from pdf2docx import Converter
    cv = Converter(input_path)
    cv.convert(output_path, start=0, end=None)
    cv.close()
    if not os.path.exists(output_path):
        raise RuntimeError(f"pdf2docx failed: output not found at {output_path}")
    return output_path


# ── pdfminer ──────────────────────────────────────────────────────────────────
def convert_pdf_to_txt(input_path: str, output_path: str) -> str:
    """Extract text from PDF using pdfminer.six."""
    from pdfminer.high_level import extract_text
    text = extract_text(input_path)
    if not text or not text.strip():
        raise RuntimeError(
            "No text extracted. The PDF may be image-based (scanned). OCR not supported."
        )
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)
    return output_path


# ── openpyxl ──────────────────────────────────────────────────────────────────
def convert_xlsx_to_csv(input_path: str, output_path: str) -> str:
    """Convert XLSX/XLS → CSV using openpyxl (first sheet only)."""
    import openpyxl
    import csv
    wb = openpyxl.load_workbook(input_path, data_only=True)
    ws = wb.active
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for row in ws.iter_rows(values_only=True):
            writer.writerow([v if v is not None else "" for v in row])
    return output_path


# ── pdf → pptx (pdfminer + python-pptx) ──────────────────────────────────────
def convert_pdf_to_pptx(input_path: str, output_path: str) -> str:
    """Convert PDF → PPTX using pdfminer (text) + python-pptx (slide builder).
    Each PDF page becomes one slide containing the extracted text.
    """
    from pdfminer.high_level import extract_text_to_fp
    from pdfminer.layout import LAParams
    from pptx import Presentation
    from pptx.util import Inches, Pt
    import io

    # Extract text page-by-page using pdfminer
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTTextContainer

    prs = Presentation()
    blank_layout = prs.slide_layouts[6]  # Blank layout

    slide_width  = prs.slide_width
    slide_height = prs.slide_height
    margin = Inches(0.5)

    pages_text = []
    for page_layout in extract_pages(input_path):
        page_text = []
        for element in page_layout:
            if isinstance(element, LTTextContainer):
                page_text.append(element.get_text().strip())
        combined = "\n".join(t for t in page_text if t)
        pages_text.append(combined if combined else "(empty page)")

    if not pages_text:
        raise RuntimeError("No pages found in the PDF.")

    for page_text in pages_text:
        slide = prs.slides.add_slide(blank_layout)
        txBox = slide.shapes.add_textbox(
            margin, margin,
            slide_width - 2 * margin,
            slide_height - 2 * margin,
        )
        tf = txBox.text_frame
        tf.word_wrap = True
        tf.text = page_text
        for para in tf.paragraphs:
            for run in para.runs:
                run.font.size = Pt(12)

    prs.save(output_path)
    return output_path


# ── python-docx ───────────────────────────────────────────────────────────────
def convert_docx_to_txt(input_path: str, output_path: str) -> str:
    """Extract text from DOCX using python-docx."""
    from docx import Document
    doc = Document(input_path)
    text = "\n".join([para.text for para in doc.paragraphs])
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)
    return output_path


# ── Master routing function ───────────────────────────────────────────────────
def convert_file(input_path: str, target_format: str, output_dir: str) -> str:
    """
    Route the conversion to the correct tool based on input/output format pair.
    Returns the absolute path of the converted output file.

    Raises:
        ValueError  — unsupported format combination
        RuntimeError — conversion tool failed
    """
    input_ext = os.path.splitext(input_path)[1].lstrip(".").lower()
    target_fmt = target_format.lower().strip()

    # Generate a unique output filename to avoid collisions
    uid = str(uuid.uuid4())[:8]
    output_filename = f"converted_{uid}.{target_fmt}"
    output_path = os.path.join(output_dir, output_filename)

    # ── PDF input ─────────────────────────────────────────────────────────────
    if input_ext == "pdf":
        if target_fmt == "docx":
            return convert_pdf_to_docx(input_path, output_path)

        elif target_fmt == "txt":
            return convert_pdf_to_txt(input_path, output_path)

        elif target_fmt == "pptx":
            # LibreOffice has no PPTX export filter — use pdfminer + python-pptx
            return convert_pdf_to_pptx(input_path, output_path)

        else:
            raise ValueError(f"Unsupported: pdf → {target_fmt}")

    # ── DOCX / DOC input ──────────────────────────────────────────────────────
    elif input_ext in ("docx", "doc"):
        if target_fmt == "pdf":
            return convert_with_libreoffice(input_path, output_dir, "pdf")

        elif target_fmt == "txt":
            if input_ext == "docx":
                return convert_docx_to_txt(input_path, output_path)
            else:
                # .doc — use LibreOffice to get txt
                return convert_with_libreoffice(input_path, output_dir, "txt")

        elif target_fmt == "odt":
            return convert_with_libreoffice(input_path, output_dir, "odt")

        else:
            raise ValueError(f"Unsupported: {input_ext} → {target_fmt}")

    # ── PPTX / PPT input ──────────────────────────────────────────────────────
    elif input_ext in ("pptx", "ppt"):
        if target_fmt == "pdf":
            return convert_with_libreoffice(input_path, output_dir, "pdf")
        else:
            raise ValueError(f"Unsupported: {input_ext} → {target_fmt}")

    # ── XLSX / XLS input ──────────────────────────────────────────────────────
    elif input_ext in ("xlsx", "xls"):
        if target_fmt == "pdf":
            return convert_with_libreoffice(input_path, output_dir, "pdf")
        elif target_fmt == "csv":
            return convert_xlsx_to_csv(input_path, output_path)
        else:
            raise ValueError(f"Unsupported: {input_ext} → {target_fmt}")

    # ── TXT input ─────────────────────────────────────────────────────────────
    elif input_ext == "txt":
        if target_fmt == "pdf":
            # Use LibreOffice for TXT → PDF (Pandoc needs pdflatex which is too heavy)
            return convert_with_libreoffice(input_path, output_dir, "pdf")
        elif target_fmt == "docx":
            return convert_with_pandoc(input_path, output_path)
        else:
            raise ValueError(f"Unsupported: txt → {target_fmt}")

    # ── RTF input ─────────────────────────────────────────────────────────────
    elif input_ext == "rtf":
        if target_fmt == "pdf":
            return convert_with_libreoffice(input_path, output_dir, "pdf")
        else:
            raise ValueError(f"Unsupported: rtf → {target_fmt}")

    # ── ODT input ─────────────────────────────────────────────────────────────
    elif input_ext == "odt":
        if target_fmt == "pdf":
            return convert_with_libreoffice(input_path, output_dir, "pdf")
        else:
            raise ValueError(f"Unsupported: odt → {target_fmt}")

    else:
        raise ValueError(
            f"Unsupported input format: .{input_ext}. "
            f"Supported inputs: pdf, docx, doc, pptx, ppt, xlsx, xls, txt, rtf, odt"
        )
