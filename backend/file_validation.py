"""Server-side content validation for helpdesk ticket attachments.

These checks validate file format and basic structure; they are not an
antivirus scanner and do not establish that a document is safe to open.
"""

from io import BytesIO
import re
import unicodedata
import zipfile
import zlib


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
OLE_COMPOUND_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
PDF_HEADER = re.compile(rb"%PDF-[12]\.\d")


def _valid_png(data: bytes) -> bool:
    """Check the PNG signature, chunk bounds, chunk CRCs and required chunks."""
    if not data.startswith(PNG_SIGNATURE):
        return False

    offset = len(PNG_SIGNATURE)
    saw_ihdr = False
    saw_idat = False

    while offset < len(data):
        if len(data) - offset < 12:
            return False

        length = int.from_bytes(data[offset:offset + 4], "big")
        chunk_type = data[offset + 4:offset + 8]
        data_start = offset + 8
        data_end = data_start + length
        chunk_end = data_end + 4

        if chunk_end > len(data):
            return False

        chunk_data = data[data_start:data_end]
        supplied_crc = int.from_bytes(data[data_end:chunk_end], "big")
        calculated_crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF

        if supplied_crc != calculated_crc:
            return False

        if not saw_ihdr:
            if chunk_type != b"IHDR" or length != 13:
                return False

            width = int.from_bytes(chunk_data[0:4], "big")
            height = int.from_bytes(chunk_data[4:8], "big")
            bit_depth = chunk_data[8]
            color_type = chunk_data[9]
            compression_method, filter_method, interlace_method = chunk_data[10:13]

            valid_depths = {
                0: {1, 2, 4, 8, 16},
                2: {8, 16},
                3: {1, 2, 4, 8},
                4: {8, 16},
                6: {8, 16},
            }

            if (
                not 0 < width < 2**31
                or not 0 < height < 2**31
                or color_type not in valid_depths
                or bit_depth not in valid_depths[color_type]
                or compression_method != 0
                or filter_method != 0
                or interlace_method not in {0, 1}
            ):
                return False

            saw_ihdr = True

        elif chunk_type == b"IHDR":
            return False

        if chunk_type == b"IDAT" and length > 0:
            saw_idat = True

        if chunk_type == b"IEND":
            # PNG files must finish with a zero-length IEND chunk.
            return length == 0 and saw_idat and chunk_end == len(data)

        offset = chunk_end

    return False


def _valid_jpeg(data: bytes) -> bool:
    # JPEG SOI + marker and EOI markers. Requiring the terminal EOI prevents
    # a filename and MIME type alone from being treated as an image.
    return (
        len(data) >= 4
        and data.startswith(b"\xff\xd8\xff")
        and data.endswith(b"\xff\xd9")
    )


def _valid_pdf(data: bytes) -> bool:
    return (
        bool(PDF_HEADER.match(data[:8]))
        and b"%%EOF" in data[-1024:]
    )


def _valid_legacy_word(data: bytes) -> bool:
    # Compound File Binary (OLE) header used by legacy .doc documents.
    # Check the byte order and supported sector-size fields as well.
    return (
        len(data) >= 512
        and data.startswith(OLE_COMPOUND_SIGNATURE)
        and data[28:30] == b"\xfe\xff"
        and data[30:32] in {b"\x09\x00", b"\x0c\x00"}
    )


def _valid_docx(data: bytes) -> bool:
    if not data.startswith(b"PK\x03\x04"):
        return False

    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()

            # Avoid excessive central-directory processing and decompression.
            if not entries or len(entries) > 4096:
                return False

            names = [entry.filename for entry in entries]
            if len(names) != len(set(names)):
                return False

            # We do not extract files. Still reject unsafe paths and encrypted
            # entries, and cap the declared uncompressed size of the package.
            total_uncompressed = 0
            for entry in entries:
                parts = entry.filename.replace("\\", "/").split("/")
                if (
                    entry.filename.startswith("/")
                    or ".." in parts
                    or entry.flag_bits & 0x1
                ):
                    return False

                total_uncompressed += entry.file_size

            if total_uncompressed > 50 * 1024 * 1024:
                return False

            required_parts = {
                "[Content_Types].xml",
                "_rels/.rels",
                "word/document.xml",
            }
            if not required_parts.issubset(set(names)):
                return False

            content_types_info = archive.getinfo("[Content_Types].xml")
            document_info = archive.getinfo("word/document.xml")

            if (
                content_types_info.file_size <= 0
                or content_types_info.file_size > 1024 * 1024
                or document_info.file_size <= 0
                or document_info.file_size > 20 * 1024 * 1024
            ):
                return False

            # Bound decompression even if a crafted archive lies about sizes.
            with archive.open("[Content_Types].xml") as content_types_file:
                content_types = content_types_file.read(1024 * 1024 + 1)

            if (
                len(content_types) > 1024 * 1024
                or b"wordprocessingml.document.main+xml" not in content_types
            ):
                return False

            # Read only a bounded prefix; never extract the archive to disk.
            with archive.open("word/document.xml") as document:
                document_prefix = document.read(64 * 1024)

            if not re.search(
                rb"<(?:[A-Za-z_][A-Za-z0-9_.-]*:)?document(?=[\s>])",
                document_prefix
            ):
                return False

            return True

    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        KeyError,
        OSError,
        RuntimeError,
        ValueError,
        EOFError,
        zlib.error,
    ):
        return False


def _valid_text(data: bytes) -> bool:
    """Accept common Windows text encodings while rejecting binary contents."""
    try:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            # Windows applications may save plain-text files as UTF-16.
            content = data.decode("utf-16")
        else:
            try:
                content = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                # Older Windows applications may still produce Windows-1252.
                content = data.decode("cp1252")
    except UnicodeDecodeError:
        return False

    if not content:
        return False

    for character in content:
        if (
            unicodedata.category(character) == "Cc"
            and character not in {"\t", "\n", "\r", "\f"}
        ):
            return False

    return True


def has_valid_file_signature(extension: str, file_data: bytes) -> bool:
    """Return whether non-empty bytes match the claimed supported file format."""
    if not file_data:
        return False

    extension = (extension or "").lower().lstrip(".")

    validators = {
        "png": _valid_png,
        "jpg": _valid_jpeg,
        "jpeg": _valid_jpeg,
        "pdf": _valid_pdf,
        "txt": _valid_text,
        "doc": _valid_legacy_word,
        "docx": _valid_docx,
    }

    validator = validators.get(extension)
    return bool(validator and validator(file_data))
