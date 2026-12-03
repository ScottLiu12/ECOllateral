"""Build the A3 PDF and submission ZIP with the materials dependencies installed.

Supports either project Python with .[materials] or the bundled document runtime.
"""

import hashlib
import json
import math
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pypdfium2 as pdfium
from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/a3"
OUTPUT = ROOT / "output/pdf"


def semantic_map():
    drawing = Drawing(516, 560)

    def box(x, y, width, title, lines):
        drawing.add(Rect(x, y, width, 86, fillColor=colors.HexColor("#edf3f5")))
        drawing.add(String(x + 9, y + 68, title, fontName="Helvetica-Bold", fontSize=10))
        for offset, line in enumerate(lines):
            drawing.add(String(x + 9, y + 49 - 13 * offset, line, fontSize=8))

    def arrow(x1, y1, x2, y2):
        color = colors.HexColor("#176779")
        drawing.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=2))
        distance = math.hypot(x2 - x1, y2 - y1)
        dx, dy = (x2 - x1) / distance, (y2 - y1) / distance
        drawing.add(
            Polygon(
                [
                    x2,
                    y2,
                    x2 - 8 * dx - 4 * dy,
                    y2 - 8 * dy + 4 * dx,
                    x2 - 8 * dx + 4 * dy,
                    y2 - 8 * dy - 4 * dx,
                ],
                fillColor=color,
                strokeColor=color,
            )
        )

    box(
        0,
        465,
        245,
        "Public observations -> monthly medians",
        [
            "USGS flow (MGD), GSOD weather (C)",
            "Estimated wet-bulb; nClimDiv PDSI",
            "HUC strings, station IDs, dates, quality flags",
        ],
    )
    box(
        270,
        465,
        245,
        "Synthetic training -> trusted model",
        [
            "Numeric features + invented consumption labels",
            "60/15/10/15 chronological date partitions",
            "Train / select / calibrate / final test",
        ],
    )
    box(
        0,
        330,
        245,
        "Request and environmental resolution",
        [
            "IT MW, cooling enum, HUC8 or coordinates",
            "Calendar month; median imputation if optional",
            "422 invalid/unavailable; 503 unconfigured",
        ],
    )
    box(
        270,
        330,
        245,
        "Tree prediction + physical rules",
        [
            "RandomForest/XGBoost per technology",
            "Energy balance clips to [0, maximum MGD]",
            "Raw + adjusted estimate; residual interval",
        ],
    )
    box(
        0,
        190,
        245,
        "Permit evidence retrieval",
        [
            "Exact text + offsets + location metadata",
            "TF-IDF ranking; HUC/radius eligibility",
            "Example permit in demo; observed corpus empty",
        ],
    )
    box(
        270,
        190,
        245,
        "FastAPI response -> TypeScript client",
        [
            "MGD + physical assumptions + raw prediction",
            "Intervals, dates, provenance, exact quotations",
            "Warnings: missingness, extrapolation, examples",
        ],
    )
    box(
        0,
        35,
        515,
        "Human oversight - no autonomous operational action",
        [
            "Check units, station/HUC/division, dates, warnings and provenance.",
            "Domain reviewer verifies measurements and current permits before consequential use.",
            "Course demo only. No ecosystem stress, municipal balance or compliance decision.",
        ],
    )
    arrow(120, 465, 120, 416)
    arrow(390, 465, 390, 416)
    arrow(245, 370, 270, 370)
    arrow(390, 330, 390, 276)
    arrow(245, 230, 270, 230)
    arrow(390, 190, 390, 121)
    arrow(120, 330, 120, 276)
    renderSVG.drawToFile(drawing, str(HERE / "semantic-system-map.svg"))
    # Export the same graphic to SVG and vector PDF, then embed a high-resolution
    # PNG so the report displays the map consistently in different PDF viewers.
    renderPDF.drawToFile(drawing, str(HERE / "semantic-system-map.pdf"))
    map_pdf = pdfium.PdfDocument(HERE / "semantic-system-map.pdf")
    map_pdf[0].render(scale=3).to_pil().save(HERE / "semantic-system-map.png")
    return Image(str(HERE / "semantic-system-map.png"), width=516, height=560)


def markdown_story(source, styles):
    """Render prose and genuine Markdown tables with repeated PDF headers."""
    story = []
    lines = source.read_text(encoding="utf-8").splitlines()
    position = 0
    while position < len(lines):
        line = lines[position].strip()
        position += 1
        if not line:
            continue
        if line.startswith("|"):
            rows = [line]
            while position < len(lines) and lines[position].strip().startswith("|"):
                rows.append(lines[position].strip())
                position += 1
            cells = [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]
            cells = [row for row in cells if not all(re.fullmatch(r"[-: ]+", c) for c in row)]
            count = len(cells[0])
            if any(len(row) != count for row in cells):
                raise ValueError(f"Inconsistent table columns in {source}")
            widths = {
                5: [92, 87, 98, 120, 119],
                6: [76, 70, 86, 47, 153, 84],
                7: [104, 43, 61, 83, 65, 65, 95],
            }.get(count, [516 / count] * count)
            table_rows = [
                [
                    Paragraph(escape(cell), styles["TableHeader" if i == 0 else "TableCell"])
                    for cell in row
                ]
                for i, row in enumerate(cells)
            ]
            table = Table(table_rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173f4a")),
                        (
                            "ROWBACKGROUNDS",
                            (0, 1),
                            (-1, -1),
                            [colors.HexColor("#edf3f5"), colors.white],
                        ),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bdcdd2")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            story.extend([table, Spacer(1, 10)])
            continue
        level = len(line) - len(line.lstrip("#"))
        style = styles[
            "Title"
            if level == 1
            else "Heading2"
            if level
            else "BulletA3"
            if line.startswith("- ")
            else "Normal"
        ]
        value = line[level:].strip() if level else line
        value = re.sub(r"`([^`]+)`", r"\1", value)
        story.append(Paragraph(escape(value), style))
    return story


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles["Normal"].fontSize = 9.5
    styles["Normal"].leading = 13.5
    styles["Normal"].spaceAfter = 7
    styles["Normal"].allowWidows = 0
    styles["Normal"].allowOrphans = 0
    styles["Title"].fontSize = 23
    styles["Title"].leading = 28
    styles["Title"].spaceAfter = 18
    styles["Heading2"].fontSize = 13
    styles["Heading2"].leading = 17
    styles.add(
        ParagraphStyle("BulletA3", parent=styles["Normal"], leftIndent=12, firstLineIndent=-8)
    )
    styles.add(
        ParagraphStyle(
            "TableCell", parent=styles["Normal"], fontSize=8.2, leading=10.8, spaceAfter=0
        )
    )
    styles.add(
        ParagraphStyle(
            "TableHeader",
            parent=styles["TableCell"],
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )
    )
    story = []
    sources = [
        "dossier.md",
        "risk-boundaries.md",
        "red-team-log.md",
        "system-card.md",
        "team-contributions.md",
    ]
    for name in sources:
        if story:
            story.append(PageBreak())
        story.extend(markdown_story(HERE / name, styles))
        if name == "dossier.md":
            story.extend(
                [
                    PageBreak(),
                    Paragraph("Updated system and semantic map", styles["Title"]),
                    semantic_map(),
                    Spacer(1, 8),
                    Paragraph(
                        "Arrows connect observations, models, permit retrieval and the API "
                        "response. The graphic is supplied as SVG, PDF and PNG. "
                        "A domain reviewer checks the result before consequential use.",
                        styles["Normal"],
                    ),
                ]
            )

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor("#cad5da"))
        canvas.line(48, 35, 564, 35)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            48, 23, "ECOllateral | A3 | November 29, 2026 | Course demonstration only"
        )
        canvas.drawRightString(564, 23, str(doc.page))

    target = OUTPUT / "ecollateral-a3-review.pdf"
    SimpleDocTemplate(
        str(target),
        pagesize=(612, 792),
        leftMargin=48,
        rightMargin=48,
        topMargin=45,
        bottomMargin=48,
        title="ECOllateral A3 Readiness Review",
        author="ECOllateral team",
    ).build(story, onFirstPage=footer, onLaterPages=footer)
    evidence = HERE / "evidence"
    hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in evidence.iterdir()
        if p.is_file() and p.name != "evidence-sha256.json"
    }
    (evidence / "evidence-sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")
    render_dir = ROOT / "tmp/pdfs/a3-review"
    render_dir.mkdir(parents=True, exist_ok=True)
    pdf = pdfium.PdfDocument(target)
    for number, page in enumerate(pdf):
        page.render(scale=1.3).to_pil().save(render_dir / f"page-{number + 1:02}.png")
    print(f"Rendered {len(pdf)} pages to {render_dir}")
    paths = [
        target,
        ROOT / "README.md",
        ROOT / "pyproject.toml",
        ROOT / "package.json",
        ROOT / "package-lock.json",
        ROOT / "tsconfig.json",
        ROOT / "scripts/evaluate_a3.py",
        Path(__file__),
        *HERE.rglob("*"),
        ROOT / "docs/evaluation/friday-plan.md",
        ROOT / "docs/evaluation/cases.csv",
        *(ROOT / "src").rglob("*.py"),
        *(ROOT / "src").rglob("*.ts"),
        *(ROOT / "tests").glob("*.py"),
    ]
    with zipfile.ZipFile(
        OUTPUT.parent / "ecollateral-a3-submission.zip", "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for path in paths:
            if path.is_file():
                archive.write(path, path.relative_to(ROOT))
    required = [
        "output/pdf/ecollateral-a3-review.pdf",
        "docs/a3/results.csv",
        *[
            f"docs/a3/evidence/{name}.json"
            for name in ("benchmark", "manifest", "observed-forecast")
        ],
        *[f"docs/a3/evidence/F{number:02}.json" for number in range(1, 21)],
        *[f"docs/a3/evidence/R{number:02}.json" for number in range(1, 5)],
    ]
    with zipfile.ZipFile(OUTPUT.parent / "ecollateral-a3-submission.zip") as archive:
        if archive.testzip() is not None:
            raise ValueError("Submission archive CRC check failed")
        for name in required:
            if archive.read(name) != (ROOT / name).read_bytes():
                raise ValueError(f"Submission file is missing or stale: {name}")
    print(f"Verified {len(required)} required PDF/results/evidence files in the submission ZIP")
    print(target)


if __name__ == "__main__":
    main()
