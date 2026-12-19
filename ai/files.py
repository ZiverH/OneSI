import base64
import io
from dataclasses import dataclass
from pathlib import Path

MAX_IMAGE_BYTES = 4_500_000
MAX_IMAGE_SIDE = 2400

IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
SUPPORTED = {".pdf", ".docx", *IMAGE_TYPES}


@dataclass
class LoadedFile:
    kind: str  # "pdf" | "image" | "text"
    mime: str
    data: bytes = b""
    text: str = ""

    @property
    def b64(self) -> str:
        return base64.standard_b64encode(self.data).decode("ascii")


def sniff_pdf(path: Path) -> bool:
    with open(path, "rb") as fh:
        return fh.read(5) == b"%PDF-"


def docx_to_text(path: Path) -> str:
    import docx

    d = docx.Document(str(path))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for table in d.tables:
        for row in table.rows:
            cells = []
            for c in row.cells:
                t = c.text.strip()
                if t and (not cells or cells[-1] != t):
                    cells.append(t)
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _shrink_image(data: bytes) -> tuple[bytes, str]:
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    quality = 85
    while True:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        if buf.tell() <= MAX_IMAGE_BYTES or quality <= 40:
            return buf.getvalue(), "image/jpeg"
        quality -= 15


def load_file(file_path: str) -> LoadedFile:
    path = Path(file_path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"Dəstəklənməyən fayl növü: {ext}")
    if ext == ".pdf" or sniff_pdf(path):
        return LoadedFile("pdf", "application/pdf", data=path.read_bytes())
    if ext == ".docx":
        return LoadedFile("text", "text/plain", text=docx_to_text(path))
    data, mime = path.read_bytes(), IMAGE_TYPES[ext]
    if len(data) > MAX_IMAGE_BYTES:
        data, mime = _shrink_image(data)
    return LoadedFile("image", mime, data=data)
