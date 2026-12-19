"""Free checks before the AI call: empty, fake (extension does not match content) and broken files.

Returns a reason in Azerbaijani when the file must be rejected, otherwise None."""
import zipfile
from pathlib import Path

from ai.files import IMAGE_TYPES, docx_images, docx_to_text

MIN_TEXT_CHARS = 15


def _letters(text: str) -> int:
    return sum(ch.isalpha() for ch in text)


def precheck(file_path: str) -> str | None:
    path = Path(file_path)
    ext = path.suffix.lower()
    try:
        size = path.stat().st_size
    except OSError:
        return "Fayl tapılmadı"
    if size == 0:
        return "Fayl boşdur (0 bayt)"
    with open(path, "rb") as fh:
        head = fh.read(8)

    if head.startswith(b"%PDF-"):
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path), strict=False)
            if len(reader.pages) == 0:
                return "PDF faylında səhifə yoxdur"
        except Exception:
            return "PDF faylı zədələnib, açılmır"
        return None
    if ext == ".pdf":
        return "Saxta fayl: adı .pdf ilə bitir, amma içi PDF deyil"

    if ext == ".docx":
        if not zipfile.is_zipfile(path):
            return "Saxta fayl: adı .docx ilə bitir, amma içi Word sənədi deyil"
        try:
            text = docx_to_text(path)
        except Exception:
            return "Word faylı zədələnib, açılmır"
        if _letters(text) < MIN_TEXT_CHARS and not docx_images(path):
            return "Sənəd boşdur: içində nə mətn, nə də skan şəkli var"
        return None

    if ext == ".txt":
        text = path.read_text(encoding="utf-8", errors="replace")
        return "Mətn boşdur" if _letters(text) < MIN_TEXT_CHARS else None

    if ext in IMAGE_TYPES:
        try:
            from PIL import Image

            with Image.open(path) as img:
                img.verify()
        except Exception:
            return "Şəkil faylı zədələnib və ya şəkil deyil"
    return None
