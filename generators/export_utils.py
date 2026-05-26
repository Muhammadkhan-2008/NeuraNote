"""
Export helpers — all free, no paid APIs.
  - summary_to_pdf(text, title) → bytes
  - quiz_to_pdf(questions, title) → bytes
  - flashcards_to_csv(cards) → str (CSV text)
  - quiz_to_csv(questions) → str (CSV text)

Requires: pip install fpdf2
"""
import io
import csv
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# ─── PDF ─────────────────────────────────────────────────────────────────────

def _make_pdf(title: str, body_lines: list) -> bytes:
    """Internal helper: create a basic PDF and return bytes."""
    try:
        from fpdf import FPDF
    except ImportError:
        raise RuntimeError("fpdf2 not installed. Run: pip install fpdf2")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(124, 58, 237)   # purple accent
    pdf.multi_cell(0, 10, title, align="C")
    pdf.ln(4)
    pdf.set_draw_color(124, 58, 237)
    pdf.set_line_width(0.5)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(6)

    # Body
    pdf.set_font("Helvetica", size=11)
    pdf.set_text_color(30, 30, 30)

    for line in body_lines:
        if line.startswith("##"):
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(124, 58, 237)
            pdf.multi_cell(0, 7, line.lstrip("#").strip())
            pdf.set_font("Helvetica", size=11)
            pdf.set_text_color(30, 30, 30)
        elif line.startswith("#"):
            pdf.set_font("Helvetica", "B", 14)
            pdf.set_text_color(80, 30, 180)
            pdf.multi_cell(0, 9, line.lstrip("#").strip())
            pdf.set_font("Helvetica", size=11)
            pdf.set_text_color(30, 30, 30)
        else:
            pdf.multi_cell(0, 6, line)

    return pdf.output()


def summary_to_pdf(text: str, title: str = "NeuraNote Summary") -> bytes:
    """Convert a plain-text summary to PDF bytes."""
    lines = text.split("\n")
    return _make_pdf(title, lines)


def quiz_to_pdf(questions: list, title: str = "NeuraNote Quiz") -> bytes:
    """Convert quiz questions list to a PDF."""
    lines = []
    for i, q in enumerate(questions, 1):
        lines.append(f"## Q{i}: {q.get('question', '')}")
        for opt in q.get("options", []):
            lines.append(f"   {opt}")
        lines.append(f"Answer: {q.get('correct', '')}")
        lines.append(f"Explanation: {q.get('explanation', '')}")
        lines.append("")
    return _make_pdf(title, lines)


# ─── CSV ─────────────────────────────────────────────────────────────────────

def flashcards_to_csv(cards: list) -> str:
    """Return flashcard list as CSV string."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Question", "Answer", "Difficulty", "Topic"])
    for c in cards:
        writer.writerow([
            c.get("question", ""),
            c.get("answer", ""),
            c.get("difficulty", "medium"),
            c.get("topic", ""),
        ])
    return out.getvalue()


def quiz_to_csv(questions: list) -> str:
    """Return quiz questions as CSV string."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Question", "Option A", "Option B", "Option C", "Option D",
                     "Correct", "Explanation", "Difficulty"])
    for q in questions:
        opts = q.get("options", ["", "", "", ""])
        while len(opts) < 4:
            opts.append("")
        writer.writerow([
            q.get("question", ""),
            opts[0], opts[1], opts[2], opts[3],
            q.get("correct", ""),
            q.get("explanation", ""),
            q.get("difficulty", "medium"),
        ])
    return out.getvalue()
