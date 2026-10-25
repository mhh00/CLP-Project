"""Focused unit tests for server-side ticket attachment content validation.

Run from the repository root:
    python backend/test_file_signature_validation.py
"""

from io import BytesIO
import struct
import unittest
import zipfile
import zlib

from file_validation import has_valid_file_signature


def _png_chunk(chunk_type, payload):
    checksum = zlib.crc32(chunk_type + payload) & 0xFFFFFFFF
    return (
        struct.pack(">I", len(payload))
        + chunk_type
        + payload
        + struct.pack(">I", checksum)
    )


def _valid_png_fixture():
    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    image_data = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", image_data)
        + _png_chunk(b"IEND", b"")
    )


def _valid_docx_fixture():
    content_types = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<Types><Override PartName="/word/document.xml" '
        b'ContentType="application/vnd.openxmlformats-officedocument.'
        b'wordprocessingml.document.main+xml"/></Types>'
    )
    document = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<w:document xmlns:w="http://schemas.openxmlformats.org/'
        b'wordprocessingml/2006/main"><w:body/></w:document>'
    )

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", b'<Relationships/>')
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


class FileSignatureValidationTests(unittest.TestCase):
    def test_valid_png_structure_is_accepted(self):
        self.assertTrue(has_valid_file_signature("png", _valid_png_fixture()))

    def test_html_disguised_as_png_is_rejected(self):
        self.assertFalse(
            has_valid_file_signature("png", b"<!doctype html><html>not an image</html>")
        )

    def test_png_with_corrupt_chunk_crc_is_rejected(self):
        data = bytearray(_valid_png_fixture())
        data[20] ^= 0x01
        self.assertFalse(has_valid_file_signature("png", bytes(data)))

    def test_jpeg_markers_are_checked(self):
        self.assertTrue(has_valid_file_signature("jpg", b"\xff\xd8\xff\xe0JFIFdata\xff\xd9"))
        self.assertFalse(has_valid_file_signature("jpeg", b"not a jpeg"))

    def test_pdf_header_and_eof_are_checked(self):
        valid_pdf = b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
        self.assertTrue(has_valid_file_signature("pdf", valid_pdf))
        self.assertFalse(has_valid_file_signature("pdf", b"<html>%%EOF</html>"))

    def test_txt_accepts_common_encodings_and_rejects_binary(self):
        self.assertTrue(has_valid_file_signature("txt", b"Outlook cannot open my mailbox.\n"))
        self.assertTrue(has_valid_file_signature("txt", "Windows text".encode("utf-16")))
        self.assertTrue(has_valid_file_signature("txt", "Legacy caf\xe9".encode("cp1252")))
        self.assertFalse(has_valid_file_signature("txt", b"hello\x00world"))
        self.assertFalse(has_valid_file_signature("txt", b"\xff\xfe\xfa"))

    def test_legacy_doc_requires_compound_file_header(self):
        doc_header = bytearray(512)
        doc_header[:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        doc_header[26:28] = b"\x03\x00"
        doc_header[28:30] = b"\xfe\xff"
        doc_header[30:32] = b"\x09\x00"
        self.assertTrue(has_valid_file_signature("doc", bytes(doc_header)))
        self.assertFalse(has_valid_file_signature("doc", b"fake document"))

    def test_docx_requires_a_wordprocessingml_zip_package(self):
        self.assertTrue(has_valid_file_signature("docx", _valid_docx_fixture()))
        self.assertFalse(has_valid_file_signature("docx", b"PK\x03\x04not a valid zip package"))

    def test_empty_and_unknown_formats_are_rejected(self):
        self.assertFalse(has_valid_file_signature("png", b""))
        self.assertFalse(has_valid_file_signature("html", b"<html>not allowed</html>"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
