"""Unpack ZIP/RAR uploads into a list of supported documents, with size/count limits."""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath

from ai.files import SUPPORTED

ARCHIVE_EXTS = {".zip", ".rar"}
MAX_FILES = int(os.getenv("BATCH_MAX_FILES") or 50)
MAX_FILE_BYTES = 30 * 1024 * 1024
MAX_TOTAL_BYTES = 300 * 1024 * 1024


class ArchiveError(ValueError):
    pass


@dataclass
class Member:
    name: str  # display name: "folder/file.ext"
    data: bytes


@dataclass
class Skipped:
    name: str
    reason: str


def _display_name(path: str) -> str:
    parts = [p for p in PurePosixPath(path.replace("\\", "/")).parts if p not in ("", ".", "..")]
    return "/".join(parts[-2:]) if parts else "sened"


def _is_card(name: str, data: bytes) -> bool:
    """Registration cards exported from the university DMS: not incoming documents."""
    base = PurePosixPath(name).name.lower()
    if base.startswith("dms.bsu.edu.az") or base == "qnv.docx":
        return True
    if base.endswith(".docx") and len(data) < 2_000_000:
        try:
            import io

            import docx

            text = "\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs[:80])
            return "Qeydiyyat məlumatları" in text and "Əməliyyat tarixçəsi" in text
        except Exception:
            return False
    return False


def _zip_name(info: zipfile.ZipInfo) -> str:
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode("cp437")
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return info.filename


def _first(*candidates):
    for c in candidates:
        if c and (os.path.isabs(c) and os.path.exists(c) or not os.path.isabs(c) and shutil.which(c)):
            return shutil.which(c) or c
    return None


def _rar_commands(archive: str, out: str) -> list[list[str]]:
    """Extract commands in order of preference; each tool sanitizes '..' and absolute paths itself."""
    cmds = []
    unrar = _first("unrar", r"C:\Program Files\WinRAR\UnRAR.exe", r"C:\Program Files (x86)\WinRAR\UnRAR.exe")
    if unrar:
        cmds.append([unrar, "x", "-o+", "-inul", "-p-", archive, out + os.sep])
    sevenzip = _first("7z", "7zz", r"C:\Program Files\7-Zip\7z.exe")
    if sevenzip:
        cmds.append([sevenzip, "x", "-y", f"-o{out}", archive])
    bsdtar = _first("bsdtar", "tar") if sys.platform != "win32" else _first("tar")
    if bsdtar:  # Windows' bundled bsdtar is old and fails on some RAR5 archives: last resort
        cmds.append([bsdtar, "-xf", archive, "-C", out])
    return cmds


def _rar_entries(path: str):
    import rarfile  # pure-python header parser: names and sizes without extracting

    try:
        r = rarfile.RarFile(path)
    except rarfile.NotRarFile:
        raise ArchiveError("RAR arxivi zədələnib və ya RAR deyil")
    except rarfile.NeedFirstVolume:
        raise ArchiveError("Çoxhissəli RAR arxivi dəstəklənmir")
    with r:
        if r.needs_password():
            raise ArchiveError("Şifrəli arxiv dəstəklənmir")
        infos = [i for i in r.infolist() if not i.is_dir()]
    if sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
        raise ArchiveError("Arxivin açılmış həcmi çox böyükdür")

    cmds = None
    with tempfile.TemporaryDirectory(prefix="onesi_rar_") as out:
        cmds = _rar_commands(path, out)
        if not cmds:
            raise ArchiveError("Serverdə RAR arxivini açmaq üçün proqram yoxdur — ZIP istifadə edin")
        for cmd in cmds:
            shutil.rmtree(out, ignore_errors=True)
            os.makedirs(out, exist_ok=True)
            try:
                if subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=120).returncode == 0:
                    break
            except (OSError, subprocess.TimeoutExpired):
                continue
        else:
            raise ArchiveError("RAR arxivini açmaq mümkün olmadı")
        root = os.path.realpath(out)
        for dirpath, _, files in os.walk(root):
            for fn in sorted(files):
                full = os.path.realpath(os.path.join(dirpath, fn))
                if not full.startswith(root + os.sep) or os.path.islink(full):
                    continue
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                yield rel, os.path.getsize(full), (lambda p=full: open(p, "rb").read())


def _entries(path: str, ext: str):
    """Yields (name, size, read_fn) for every regular file in the archive."""
    if ext == ".zip":
        try:
            z = zipfile.ZipFile(path)
        except zipfile.BadZipFile:
            raise ArchiveError("ZIP arxivi zədələnib və ya ZIP deyil")
        with z:
            for info in z.infolist():
                if not info.is_dir():
                    yield _zip_name(info), info.file_size, (lambda i=info: z.read(i))
        return
    yield from _rar_entries(path)


def unpack(path: str, ext: str) -> tuple[list[Member], list[Skipped]]:
    members, skipped, total = [], [], 0
    try:
        for name, size, read in _entries(path, ext):
            shown = _display_name(name)
            base = PurePosixPath(name.replace("\\", "/")).name
            sub = PurePosixPath(base).suffix.lower()
            if "__MACOSX" in name or base.startswith((".", "~$")):
                continue
            if sub in ARCHIVE_EXTS:
                skipped.append(Skipped(shown, "arxiv içində arxiv dəstəklənmir"))
                continue
            if sub not in SUPPORTED:
                skipped.append(Skipped(shown, "dəstəklənməyən fayl növü"))
                continue
            if size > MAX_FILE_BYTES:
                skipped.append(Skipped(shown, "fayl çox böyükdür"))
                continue
            if len(members) >= MAX_FILES:
                skipped.append(Skipped(shown, f"limit: bir dəfəyə {MAX_FILES} sənəd"))
                continue
            total += size
            if total > MAX_TOTAL_BYTES:
                raise ArchiveError("Arxivin açılmış həcmi çox böyükdür")
            data = read()
            if len(data) > MAX_FILE_BYTES:
                skipped.append(Skipped(shown, "fayl çox böyükdür"))
                continue
            if _is_card(base, data):
                skipped.append(Skipped(shown, "sənəd dövriyyəsi kartı"))
                continue
            members.append(Member(shown, data))
    except ArchiveError:
        raise
    except Exception as e:  # corrupted archive, extraction tool failure
        raise ArchiveError(f"Arxivi açmaq mümkün olmadı: {type(e).__name__}")
    return members, skipped
