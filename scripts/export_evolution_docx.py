"""Exporta docs/EVOLUCAO_LAPINTEL.md para Microsoft Word (.docx) sem dependências externas."""

from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "docs" / "EVOLUCAO_LAPINTEL.md"
DEFAULT_OUTPUT = ROOT / "docs" / "Evolucao_Rastreador_Portateis.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""

DOC_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>
"""

STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
        <w:sz w:val="22"/>
        <w:szCs w:val="22"/>
        <w:color w:val="1F2937"/>
      </w:rPr>
    </w:rPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:pPr><w:spacing w:before="280" w:after="140"/></w:pPr>
    <w:rPr><w:b/><w:color w:val="0F172A"/><w:sz w:val="36"/><w:szCs w:val="36"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:pPr><w:spacing w:before="240" w:after="100"/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="4" w:color="CBD5E1"/></w:pBdr></w:pPr>
    <w:rPr><w:b/><w:color w:val="1E3A8A"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/>
    <w:basedOn w:val="Normal"/>
    <w:pPr><w:spacing w:before="180" w:after="80"/></w:pPr>
    <w:rPr><w:b/><w:color w:val="334155"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>
  </w:style>
</w:styles>
"""

_INLINE_TOKEN = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


def _inline_runs(text: str, *, default_italic: bool = False) -> str:
    parts: list[str] = []
    pos = 0
    for match in _INLINE_TOKEN.finditer(text):
        if match.start() > pos:
            plain = escape(text[pos : match.start()])
            rpr = "<w:rPr><w:i/></w:rPr>" if default_italic else ""
            parts.append(f'<w:r>{rpr}<w:t xml:space="preserve">{plain}</w:t></w:r>')
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            inner = escape(token[2:-2])
            italic_tag = "<w:i/>" if default_italic else ""
            parts.append(
                f'<w:r><w:rPr><w:b/>{italic_tag}</w:rPr><w:t xml:space="preserve">{inner}</w:t></w:r>'
            )
        elif token.startswith("*") and token.endswith("*"):
            inner = escape(token[1:-1])
            parts.append(
                f'<w:r><w:rPr><w:i/></w:rPr><w:t xml:space="preserve">{inner}</w:t></w:r>'
            )
        elif token.startswith("`") and token.endswith("`"):
            inner = escape(token[1:-1])
            parts.append(
                '<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
                f'<w:color w:val="0F172A"/><w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/></w:rPr>'
                f'<w:t xml:space="preserve">{inner}</w:t></w:r>'
            )
        pos = match.end()
    if pos < len(text):
        plain = escape(text[pos:])
        rpr = "<w:rPr><w:i/></w:rPr>" if default_italic else ""
        parts.append(f'<w:r>{rpr}<w:t xml:space="preserve">{plain}</w:t></w:r>')
    return "".join(parts) or '<w:r><w:t xml:space="preserve"></w:t></w:r>'


def _paragraph(text: str, *, style: str | None = None, left_indent: int = 0, italic: bool = False) -> str:
    ppr_items: list[str] = []
    if style:
        ppr_items.append(f'<w:pStyle w:val="{style}"/>')
    if left_indent > 0:
        ppr_items.append(f'<w:ind w:left="{left_indent}"/>')
    ppr = f"<w:pPr>{''.join(ppr_items)}</w:pPr>" if ppr_items else ""
    return f"<w:p>{ppr}{_inline_runs(text, default_italic=italic)}</w:p>"


def _code_block(lines: list[str]) -> str:
    paragraphs: list[str] = []
    for raw in lines:
        safe = escape(raw)
        paragraphs.append(
            "<w:p>"
            "<w:pPr>"
            '<w:shd w:val="clear" w:color="auto" w:fill="F8FAFC"/>'
            '<w:spacing w:before="0" w:after="20" w:line="240" w:lineRule="auto"/>'
            '<w:ind w:left="240" w:right="240"/>'
            "</w:pPr>"
            "<w:r><w:rPr>"
            '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
            '<w:sz w:val="19"/><w:szCs w:val="19"/><w:color w:val="0F172A"/>'
            f'</w:rPr><w:t xml:space="preserve">{safe}</w:t></w:r>'
            "</w:p>"
        )
    return "".join(paragraphs)


def _rule_paragraph() -> str:
    return (
        "<w:p><w:pPr>"
        '<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="1" w:color="E2E8F0"/></w:pBdr>'
        '<w:spacing w:before="80" w:after="120"/>'
        "</w:pPr></w:p>"
    )


def markdown_to_document_xml(markdown_text: str) -> str:
    body: list[str] = []
    lines = markdown_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            block_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block_lines.append(lines[i])
                i += 1
            body.append(_code_block(block_lines))
            i += 1
            continue

        if not stripped:
            i += 1
            continue
        if stripped == "---":
            body.append(_rule_paragraph())
            i += 1
            continue
        if stripped.startswith("# "):
            body.append(_paragraph(stripped[2:].strip(), style="Heading1"))
        elif stripped.startswith("## "):
            body.append(_paragraph(stripped[3:].strip(), style="Heading2"))
        elif stripped.startswith("### "):
            body.append(_paragraph(stripped[4:].strip(), style="Heading3"))
        elif stripped.startswith("> "):
            body.append(_paragraph(stripped[2:].strip(), left_indent=360, italic=True))
        elif stripped.startswith("- ") or stripped.startswith("* "):
            indent = 720 if line.startswith("  ") else 360
            body.append(_paragraph(f"• {stripped[2:].strip()}", left_indent=indent))
        elif re.match(r"^\d+\.\s+", stripped):
            body.append(_paragraph(stripped, left_indent=360))
        else:
            body.append(_paragraph(stripped))
        i += 1

    sect = (
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/></w:sectPr>'
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>{"".join(body)}{sect}</w:body></w:document>'
    )


def export_docx(input_path: Path = DEFAULT_INPUT, output_path: Path = DEFAULT_OUTPUT) -> Path:
    text = input_path.read_text(encoding="utf-8")
    doc_xml = markdown_to_document_xml(text)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("word/_rels/document.xml.rels", DOC_RELS_XML)
        zf.writestr("word/styles.xml", STYLES_XML)
        zf.writestr("word/document.xml", doc_xml)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Exporta o registo de evolução do LapIntel para .docx")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    out = export_docx(args.input, args.output)
    print(f"DOCX exportado com sucesso: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
