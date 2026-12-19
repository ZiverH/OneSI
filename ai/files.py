import base64
import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

MAX_IMAGE_BYTES = 4_500_000
MAX_IMAGE_SIDE = 2400

IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
SUPPORTED = {".pdf", ".docx", ".txt", *IMAGE_TYPES}


MIN_DOCX_TEXT = 200
MAX_DOCX_IMAGES = 5


@dataclass
class LoadedFile:
    kind: str  # "pdf" | "image" | "text"
    mime: str
    data: bytes = b""
    text: str = ""
    images: list[tuple[bytes, str]] = field(default_factory=list)  # (data, mime) scans embedded in a docx

    @property
    def b64(self) -> str:
        return b64(self.data)


def b64(data: bytes) -> str:
    return base64.standard_b64encode(data).decode("ascii")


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


def _normalize_image(data: bytes, mime: str) -> tuple[bytes, str] | None:
    if mime in ("image/jpeg", "image/png", "image/webp") and len(data) <= MAX_IMAGE_BYTES:
        return data, mime
    try:
        return _shrink_image(data)
    except Exception:
        return None  # emf/wmf and other formats PIL cannot read


def docx_images(path: Path) -> list[tuple[bytes, str]]:
    ext_mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
                ".gif": "image/gif", ".bmp": "image/bmp", ".tif": "image/tiff", ".tiff": "image/tiff"}
    out = []
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if n.startswith("word/media/"))
        for n in names:
            mime = ext_mime.get(Path(n).suffix.lower())
            if not mime:
                continue
            img = _normalize_image(z.read(n), mime)
            if img and len(img[0]) > 5_000:  # skip logos/icons
                out.append(img)
            if len(out) >= MAX_DOCX_IMAGES:
                break
    return out


def load_file(file_path: str) -> LoadedFile:
    path = Path(file_path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"Dəstəklənməyən fayl növü: {ext}")
    if ext == ".pdf" or sniff_pdf(path):
        return LoadedFile("pdf", "application/pdf", data=path.read_bytes())
    if ext == ".txt":
        return LoadedFile("text", "text/plain", text=path.read_text(encoding="utf-8", errors="replace"))
    if ext == ".docx":
        text = docx_to_text(path)
        images = docx_images(path) if len(text.strip()) < MIN_DOCX_TEXT else []
        return LoadedFile("text", "text/plain", text=text, images=images)
    data, mime = path.read_bytes(), IMAGE_TYPES[ext]
    if len(data) > MAX_IMAGE_BYTES:
        data, mime = _shrink_image(data)
    return LoadedFile("image", mime, data=data)
