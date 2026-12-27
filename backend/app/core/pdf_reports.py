from io import BytesIO
from xml.sax.saxutils import escape

from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, LongTable, TableStyle

NAVY = colors.HexColor("#172d4a")
PAPER = colors.HexColor("#edf3f8")
CAMPUS_NAME = "NMAM Institute of Technology, Nitte"


def pdf_report(filename, title, details, headers, rows, footer=None):
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, title=title, author=CAMPUS_NAME,
                                 leftMargin=38, rightMargin=38, topMargin=155, bottomMargin=102)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Cell", fontSize=9, leading=12, alignment=TA_LEFT))
    styles.add(ParagraphStyle(name="Header", parent=styles["Cell"], textColor=colors.white,
                              fontName="Helvetica-Bold"))
    story = [Paragraph(escape(title),styles["Heading2"])]
    story.extend(Paragraph(escape(str(detail)), styles["BodyText"]) for detail in details)
    story.append(Spacer(1, 15))
    layouts = {
        "fee-receipt.pdf": [65, 35],
        "marksheet.pdf": [17, 34, 21, 13, 15],
        "student-attendance.pdf": [16, 30, 13, 10, 17, 14],
        "class-attendance.pdf": [19, 27, 13, 10, 17, 14],
    }
    proportions = layouts.get(filename, [100 / len(headers)] * len(headers))
    numeric = {"Amount (INR)", "Score", "Maximum", "Attended", "Total", "Attendance"}
    def cells_for(row, style):
        return [Paragraph(escape(str(val)), ParagraphStyle(
            name="ReportCell", parent=styles[style], alignment=TA_RIGHT if label in numeric else TA_LEFT
        )) for label, val in zip(headers, row)]
    cells = [cells_for(headers, "Header")]
    cells.extend(cells_for(row, "Cell") for row in rows)
    table = LongTable(cells, colWidths=[(document.width-12)*n/100 for n in proportions],
                      repeatRows=1, splitByRow=1, splitInRow=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(table)
    if footer:
        story.extend([Spacer(1, 18), Paragraph(escape(footer), styles["BodyText"])])

    def page(canvas,doc):
        letterhead(canvas)
        canvas.setFont("Helvetica",8)
        canvas.drawRightString(A4[0]-38,94,f"Page {doc.page}")

    document.build(story, onFirstPage=page, onLaterPages=page)
    return Response(buffer.getvalue(), media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })


def letterhead(canvas):
    from pathlib import Path
    art=Path(__file__).resolve().parents[2]/"data"/"letterhead.png"
    canvas.saveState()
    if art.is_file():
        canvas.drawImage(str(art), 0, 0, width=A4[0], height=A4[1], preserveAspectRatio=True)
    else:
        from fastapi import HTTPException
        raise HTTPException(503, "The official letterhead is missing. Contact administration.")
    canvas.restoreState()
