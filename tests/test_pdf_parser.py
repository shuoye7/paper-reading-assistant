import os
import tempfile
import unittest

from backend.errors import E_PARSE_FAILED
from backend.ingest.pdf_parser import parse_pdf


def _build_pdf(text: str) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
    ]
    stream = ("BT /F1 12 Tf 72 720 Td (" + text + ") Tj ET").encode("latin-1", "replace")
    objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_pos = len(out)
    n = len(objects) + 1
    out += f"xref\n0 {n}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {n} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    return bytes(out)


class PdfParserTest(unittest.TestCase):
    def test_missing_file(self):
        result = parse_pdf("definitely-not-exist.pdf")
        self.assertFalse(result.ok)
        self.assertIsNotNone(result.error)
        self.assertEqual(result.error.code, E_PARSE_FAILED)

    def test_real_pdf(self):
        try:
            import pypdf  # noqa: F401
        except ImportError:
            self.skipTest("pypdf 未安装，跳过真实 PDF 解析用例")
        data = _build_pdf("Hello RAG retrieval passage about datasets.")
        fd, path = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            with open(path, "wb") as fh:
                fh.write(data)
            result = parse_pdf(path)
            self.assertTrue(result.ok, msg=str(result.error))
            self.assertGreaterEqual(len(result.pages), 1)
            self.assertTrue(any(p.text.strip() for p in result.pages))
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()