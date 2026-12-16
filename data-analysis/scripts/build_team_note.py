"""Render the one-page English evidence note and bundle the supporting files."""
import csv
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "teams"
INK, MUTED, TEAL = "#16323E", "#445963", "#08756B"


def paragraph(pdf, x, top, width, content, size=10.5, leading=14.7, color=INK):
    style = ParagraphStyle("body", fontName="Helvetica", fontSize=size, leading=leading,
                           textColor=colors.HexColor(color))
    text = Paragraph(content, style)
    _, height = text.wrap(width, 800)
    text.drawOn(pdf, x, top - height)
    return top - height


def note():
    with (ROOT / "data/published_label_check.csv").open() as stream:
        labels = list(csv.DictReader(stream))
    if (len(labels) != 91 or sum(int(r["published_tx_count"]) for r in labels) != 32
            or any(r["qualifying_tx_sets_agree"] != "1" or r["block_labels_agree"] != "1"
                   for r in labels)
            or [int(r["height"]) for r in labels if r["torres_published_block"] == "1"]
            != list(range(6191898, 6191909))):
        raise ValueError("Review evidence note against the latest published-label comparison.")
    pdf = canvas.Canvas(str(OUTPUT / "Fomo3D-evidence-note.pdf"), pagesize=A4)
    pdf.setTitle("How long did the Fomo3D congestion last?")
    width, page_height = A4
    x, w = 36, width - 72
    def heading(text, y, size):
        pdf.setFillColor(colors.HexColor(INK))
        pdf.setFont("Helvetica-Bold", size)
        pdf.drawString(x, y, text)

    paragraph(pdf, x, page_height - 28, w, "COMP0163  /  CODER 3 EVIDENCE NOTE", 9, 11, TEAL)
    heading("How long did the Fomo3D congestion last?", 767, 24)
    paragraph(pdf, x, 751, w,
              "In round one on 22 August 2018, calls to the same contract accounted for over 80% "
              "of block capacity in <b>11 consecutive Ethereum blocks</b>, from <b>6,191,898 "
              "through 6,191,908</b>. The adjacent blocks registered 0% and 3.77%.", 12, 16.3)

    # Embed the plot panel from the standalone figure. Its event annotations are typeset below.
    chart = ROOT / "figures/congestion_evidence.png"
    panel_w = w / .984
    panel_h = panel_w * 7 / 11.7
    panel_top = 691
    panel_bottom = panel_top - panel_h * (.783 - .239)
    pdf.saveState()
    path = pdf.beginPath()
    path.rect(x, panel_bottom, w, panel_top - panel_bottom)
    pdf.clipPath(path, stroke=0)
    pdf.drawImage(str(chart), x - panel_w * .008, panel_top - panel_h * .783,
                  width=panel_w, height=panel_h)
    pdf.restoreState()
    paragraph(pdf, x, panel_bottom - 4, w,
              "<b>Figure 1.</b> Each bar sums gas used by all transactions sent directly to the identified "
              "contract and divides by that block's gas limit. Source data cover 91 blocks and 9,617 receipts.",
              9, 12, MUTED)
    heading("What 13 and 66 measure", 459, 15)
    pdf.setFillColor(colors.HexColor("#F0F5F4"))
    pdf.rect(x, 369, w, 80, fill=1, stroke=0)
    for i, (label, height, utc, delta) in enumerate([
        ("Event", "Block height", "UTC", "Gap from last purchase"),
        ("Last key purchase", "6,191,896", "06:48:22", "Reference event"),
        ("Round settlement", "6,191,909", "06:51:17", "13 heights / 175 seconds"),
        ("Prize withdrawal", "6,191,962", "07:04:12", "66 heights / 950 seconds"),
    ]):
        y = 435 - 18 * i
        pdf.setFillColor(colors.HexColor(TEAL if i == 0 else INK))
        pdf.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 9.5)
        for col, value in zip([x + 10, x + 149, x + 247, x + 326], [label, height, utc, delta]):
            pdf.drawString(col, y, value)

    heading("How we checked the result", 341, 15)
    y = paragraph(pdf, x, 329, w,
                  "<b>1. Receipt-level calculation.</b> We applied Qin et al.'s rule of more than 80% in "
                  "at least five successive blocks, grouping transactions by their direct recipient. The "
                  "11 blocks included 32 calls from 13 sender addresses. Grouping by sender yielded zero "
                  "qualifying runs. Every block's receipt count and total gas matched its block record.")
    y = paragraph(pdf, x, y - 10, w,
                  "<b>2. Independent published labels.</b> We reapplied the transaction and neighboring-block "
                  "filters from Torres et al. to the identified recipient. They selected the same 11 blocks. "
                  "The authors' published detector output also matched all 32 transaction hashes and gas "
                  "amounts. We used their published output for the execution-trace classification.")
    y = paragraph(pdf, x, y - 10, w,
                  "<b>Interpretation.</b> Eleven counts blocks that meet the on-chain rule. Thirteen and "
                  "66 measure elapsed block heights between specific transactions. Individual players' "
                  "waiting times would require separate evidence about transactions awaiting inclusion.")
    sources = [('Qin et al., Appendix A-B','https://arxiv.org/pdf/2101.05511'),
               ('Torres et al., §4.4','https://www.usenix.org/system/files/sec21-torres.pdf'),
               ('Torres dataset','https://github.com/christoftorres/Frontrunner-Jones/blob/84e98dae4ab37fad7629433fe3ad41967152431f/data/suppression_results.tar.xz'),
               ('Solmaz case study','https://solmaz.io/2018/10/18/anatomy-block-stuffing/')]
    heading("Sources and supporting data", y - 29, 12)
    source_text = " &nbsp;·&nbsp; ".join(f'<link href="{url}" color="{TEAL}"><u>{name}</u></link>'
                                       for name, url in sources)
    y = paragraph(pdf, x, y - 40, w, source_text, 9, 13)
    paragraph(pdf, x, y - 5, w, "The accompanying archive contains Blockscout records, PublicNode receipts, "
              "per-block results, transaction IDs, the figure and reproducible analysis scripts.", 9, 12, MUTED)
    pdf.save()


def bundle():
    with ZipFile(OUTPUT / "Fomo3D-evidence-data.zip", "w", ZIP_DEFLATED) as archive:
        archive.write(ROOT / "README.md", "README.md")
        for folder, pattern in [("data", "*.csv"), ("figures", "*.png"), ("scripts", "*.py"), ("raw", "*")]:
            for path in sorted((ROOT / folder).rglob(pattern)):
                if path.name == "contract_history.json":
                    # Supply precisely the fields needed for the §4.4 gas-limit check.
                    history = json.loads(path.read_text(encoding="utf-8"))
                    keys = ("blockHash", "blockNumber", "hash", "to", "gas", "gasUsed")
                    history["result"] = [{key: tx[key] for key in keys} for tx in history["result"]]
                    archive.writestr(str(path.relative_to(ROOT)).replace("\\", "/"), json.dumps(history))
                elif path.is_file() and path.name != "build_team_note.py" and path.parent.name != "published":
                    archive.write(path, path.relative_to(ROOT))


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True)
    note()
    bundle()
