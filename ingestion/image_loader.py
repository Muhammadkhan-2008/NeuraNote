"""
Image / screenshot ingestion.
Strategy (no paid API needed):
  1. Try pytesseract (local OCR) — works for typed text
  2. If pytesseract not installed, return a clear install message
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def load_image(file_path: str) -> dict:
    """Extract text from an image via OCR."""
    if not os.path.isfile(file_path):
        return {"error": "File not found", "content": None}

    try:
        from PIL import Image
        import pytesseract

        img  = Image.open(file_path)
        text = pytesseract.image_to_string(img).strip()

        if not text:
            return {"error": "No text found in image (try a clearer screenshot)", "content": None}

        filename = os.path.basename(file_path)
        return {
            "source":      file_path,
            "source_type": "image",
            "title":       filename,
            "content":     text,
        }

    except ImportError:
        return {
            "error": (
                "pytesseract or Pillow not installed.\n"
                "Run: pip install pytesseract Pillow\n"
                "Also install Tesseract: https://github.com/tesseract-ocr/tesseract"
            ),
            "content": None,
        }
    except Exception as e:
        return {"error": str(e), "content": None}
