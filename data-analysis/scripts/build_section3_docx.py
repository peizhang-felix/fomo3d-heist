"""Build the Coder 3 report section as a Word file: Section 3, Figure 2, the Section 7 algorithms
and the references to add.

Formatting copies Non-coder A's Final v3 file so the parts merge cleanly: A4, Calibri 11 pt body,
navy headings, grey italic subtitle, italic 9 pt captions, 10 pt references, right-aligned footer.
"""
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "report" / (sys.argv[1] if len(sys.argv) > 1 else "Coder3_Section3_Evidence.docx")
NAVY, SLATE = RGBColor(0x17, 0x36, 0x4B), RGBColor(0x52, 0x65, 0x75)

SECTION = [
    "The group analysed all 91 Ethereum mainnet blocks from 6,191,880 "
    "to 6,191,970 and their 9,617 transaction receipts (PublicNode, 2026; Blockscout, 2026). The clogging test "
    "of Qin et al. (2022, Appendix A-B) flags an address that accounts for more than 80% of a block’s gas limit "
    "in at least five consecutive blocks. Grouped by transaction recipient, one contract met the test, in a "
    "single run of eleven stuffed blocks, 6,191,898–6,191,908 (Figure 2). Grouped by sender, no run qualified, "
    "because the stuffing transactions came from thirteen accounts. Two independent checks agreed: Torres et "
    "al.’s (2021, §4.4) transaction-cluster and adjacent-block filters, re-implemented locally, selected the "
    "same blocks, and the authors’ published labels (Torres, 2021) matched all 32 stuffing transactions by "
    "hash and gas.",

    "Figure 2 also shows that the run ended in the last block before the round deadline. Every stuffing "
    "transaction failed but consumed its whole gas limit, so it filled the block and still paid its fee "
    "(Daian et al., 2019, §V-A). Stuffed blocks held 3–46 transactions, against a median of 114 in the other "
    "80 blocks. Gas prices rose as the deadline approached, from 11–14 gwei to 21, 190 and finally 501 gwei, "
    "until the stuffing transactions sat near the top of each block. Seven different miner addresses produced "
    "the eleven blocks, so no colluding miner was needed. After the deadline the same calls succeeded with "
    "only 37,633 gas, suggesting the contract burned gas only while the attack was live.",

    "The winning address had deployed three stuffing contracts on 15–18 August; the last executed "
    "this run (Blockscout, 2026). Torres et al.’s labels attribute a further 77 FoMo3D blocks and 66 blocks on "
    "two clone games to the same contracts. The decisive run cost 19.43 ETH in fees (about US$5,540; Coinbase, "
    "2026), about 1/539 of the 10,469 ETH prize; the whole labelled campaign cost 72.63 ETH.",

    "After the deadline, 146 purchase transactions reached the game within the window, 60 of them "
    "within 60 seconds and at gas prices up to 5,562 gwei; 144 bought no keys, leaving 125.23 ETH in player "
    "vaults. Some may have targeted round two, so this is an upper bound on delayed buyers. Receipts record "
    "inclusion, not submission, so waiting times would require historical mempool data, "
    "which the group did not have. SECBIT Labs (2018) and Torres et al. (2021) had already recorded this episode; the group’s "
    "contribution is an independent receipt-level reconstruction that reconciles the published accounts "
    "(Section 2) and supplies the block data replayed in Section 4.",
]

CAPTION = (
    "Figure 2. Share of each block’s gas limit used by transactions to the stuffing contract (0x18e1…7801), "
    "blocks 6,191,894–6,191,911, 22 August 2018. Dark bars: the eleven consecutive blocks above the 80% "
    "threshold of Qin et al.’s (2022) clogging test. Dotted line: round deadline, decoded from the settlement "
    "event. Lower panel: the three round-ending transactions and their distance from the last purchase. "
    "Source: group analysis of PublicNode and Blockscout data; contract identified by Solmaz (2018)."
)

CODE_INTRO = (
    "This section is excluded from the word limit. Algorithms 1 and 2 produced the results in Sections 3 "
    "and 4; the text below each one states its purpose and defines its variables."
)

ALGO_1 = [
    "Input   blocks b = 6,191,880 … 6,191,970, each with gas limit L_b",
    "        and receipts r = (to, from, gasUsed)",
    "Params  γ = 0.8; m = 5; key ∈ {recipient, sender}",
    "",
    "for each block b:",
    "    for each address a:  G_b(a) ← Σ gasUsed(r) over receipts with key(r) = a",
    "    Q_b ← { a : 5·G_b(a) > 4·L_b }          # integer form of G_b(a)/L_b > γ",
    "for each address a:",
    "    report every maximal run of consecutive blocks with a ∈ Q_b",
    "    whose length is at least m",
    "",
    "Result  key = recipient → one run: 0x18e1…7801, blocks 6,191,898–6,191,908",
    "        key = sender    → no run",
]

ALGO_1_TEXT = (
    "Purpose: find runs of blocks dominated by one address. L_b is the gas limit of block b; G_b(a) is the gas "
    "used by receipts whose key is address a; Q_b is the set of addresses above the share γ in block b; m is "
    "the minimum run length. The comparison uses integers, so rounding cannot change the result. Running it "
    "once per key gives the two results reported in Section 3."
)

CHECKS = [
    "Block integrity: 91 consecutive heights and 90 parent-hash links; each block’s receipt count and summed "
    "gas equal its header.",
    "Torres et al. (2021, §4.4) filters, re-implemented on the 51 direct calls to the contract in the window "
    "with each call’s original gas limit, select the same eleven blocks.",
    "Published labels (Torres, 2021; archive SHA-256 verified): all 32 hashes and gas values in the run match "
    "the receipts.",
]

ALGO_2 = [
    "for each block b:",
    "    sort its transactions by gas price, highest first",
    "    p_b ← highest price p such that transactions paying ≥ p",
    "          fill at least γ·L_b of the block",
    "    congested_b ← (p_b > θ)",
    "",
    "Params  γ = 0.8; θ = 10 gwei",
    "Result  congested: the eleven stuffed blocks + 6,191,909; no other block",
]

ALGO_2_TEXT = (
    "Purpose: label each block congested or calm for the sliding-window replay in Section 4. p_b is the 80% "
    "clearing price of block b; θ is twice the highest p_b (5.0 gwei) in the 17 blocks before the last "
    "purchase. “Congested” therefore covers twelve blocks, not the eleven “stuffed” ones: settlement block "
    "6,191,909 contains no stuffing, but the post-deadline rush lifted its clearing price to 20 gwei."
)

REPRODUCE_TEXT = (
    "Python 3.12 with requests and matplotlib. Scripts and cached chain data are in the group archive "
    "Coder3-code-and-data.zip; run from its top folder:"
)

REPRODUCE = [
    "python scripts/fetch_timeline.py",
    "python scripts/verify_timeline.py",
    "python scripts/check_congestion.py",
    "python scripts/check_receiver_clusters.py",
    "python scripts/check_published_labels.py --download",
    "python scripts/fetch_handoff_inputs.py",
    "python scripts/analyse_handoff.py",
    "python scripts/plot_congestion.py",
]

NEW_REFERENCES = [
    "Blockscout (2026) Ethereum mainnet explorer and API: blocks, transactions, event logs and "
    "contract-creation records. https://eth.blockscout.com (accessed 1–2 December 2026).",
    "Coinbase (2026) Coinbase Exchange API, ETH-USD hourly candles for 22 August 2018. "
    "https://api.exchange.coinbase.com/products/ETH-USD/candles (accessed 2 December 2026).",
    "PublicNode (2026) Ethereum mainnet JSON-RPC endpoint: transaction receipts and block headers. "
    "https://ethereum-rpc.publicnode.com (accessed 2 December 2026).",
    "Torres, C.F. (2021) Frontrunner-Jones: suppression_results.tar.xz [dataset], commit 84e98da. GitHub. "
    "https://github.com/christoftorres/Frontrunner-Jones/blob/84e98dae4ab37fad7629433fe3ad41967152431f/"
    "data/suppression_results.tar.xz (accessed 2 December 2026).",
]

EXISTING_REFERENCES = ("Also cited here and already in Non-coder A’s list: Daian et al. (2019); Lotem et al. "
                       "(2022); Qin et al. (2022); SECBIT Labs (2018); Solmaz (2018); Torres et al. (2021).")

NOTES = [
    "Overlap. Section 2 already explains 11 vs 13 vs 66, the 32 failed calls from thirteen senders and the "
    "out-of-gas purchase. Section 3 does not repeat them, so keep that part of Section 2.",
    "Self-citation. In Section 2 and the Figure 1 caption, replace “COMP0163 Group 010, Coder 3 (2026)” with "
    "“Section 3” and drop that entry from the references. The group’s own analysis is not an external source.",
    "Terms. Section 2 calls the eleven blocks “congested blocks” and the calls “congestion calls”. Section 3 "
    "uses “stuffed blocks” and “stuffing transactions”, and Section 4 uses “congested” for the twelve blocks "
    "of Algorithm 2. Use one set of words throughout.",
    "Figure 1 caption. The coursework asks for self-contained captions. Add one sentence saying what panels A "
    "and B show.",
    "Section 7. The coursework names it “Algorithm or Code” and asks for the attack and its defences, with "
    "text explaining each part and its variables. Coders 1–2 should add the attack demonstration and the "
    "sliding-window code as 7.5 onwards, in the same form.",
    "Structure. The coursework’s suggested structure ends with a Conclusion before Algorithm or Code. A short "
    "Section 6 Conclusion keeps this section numbered 7.",
    "Numbering assumes Table 1 and Figure 1 are in Section 2. Renumber if the master file differs.",
]


def shade(paragraph, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    paragraph._p.get_or_add_pPr().append(shd)


def set_fonts(style, name):
    style.font.name = name
    rfonts = style.element.rPr.find(qn("w:rFonts"))
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def style_document(doc):
    normal = doc.styles["Normal"]
    set_fonts(normal, "Calibri")
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1
    for name, size in (("Title", 23), ("Heading 1", 16), ("Heading 2", 12)):
        style = doc.styles[name]
        set_fonts(style, "Calibri")
        style.font.size = Pt(size)
        style.font.bold = name != "Title"
        style.font.color.rgb = NAVY
        style.paragraph_format.space_before = Pt(9)
        style.paragraph_format.space_after = Pt(5)
        style.paragraph_format.keep_with_next = True
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21.0), Cm(29.7)
    section.left_margin = section.right_margin = Cm(1.98)
    section.top_margin, section.bottom_margin = Cm(1.73), Cm(1.65)
    run = section.header.paragraphs[0].add_run("COMP0163  /  BLOCKCHAIN TECHNOLOGIES  /  GROUP 010")
    run.font.size, run.font.color.rgb = Pt(8), SLATE
    footer = section.footer.paragraphs[0]
    footer.style = doc.styles["Footer"]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("Coder 3  •  ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)


def caption(doc, text):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.italic, run.font.size = True, Pt(9)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.03
    return p


def code_block(doc, lines):
    for i, line in enumerate(lines):
        p = doc.add_paragraph()
        fmt = p.paragraph_format
        fmt.space_before = Pt(4) if i == 0 else Pt(0)
        fmt.space_after = Pt(4) if i == len(lines) - 1 else Pt(0)
        fmt.line_spacing = 1.0
        fmt.keep_with_next = i < len(lines) - 1
        shade(p, "F5F7F7")
        run = p.add_run(line if line else " ")
        run.font.name = "Consolas"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        run.font.size = Pt(9)


def numbered(doc, items):
    for n, text in enumerate(items, 1):
        p = doc.add_paragraph(f"{n}. {text}")
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.first_line_indent = Cm(-0.6)


def reference(doc, text, italic=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size, run.italic = Pt(10), italic
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.02


def main():
    doc = Document()
    style_document(doc)
    doc.core_properties.author = "Coder 3"
    doc.core_properties.title = "Section 3: Evidence from the blockchain"

    doc.add_paragraph("The Fomo3D Heist", style="Title")
    sub = doc.add_paragraph().add_run("Evidence from the blockchain")
    sub.italic, sub.font.color.rgb = True, SLATE

    doc.add_paragraph("3. Evidence from the blockchain", style="Heading 1")
    doc.add_paragraph(SECTION[0])
    doc.add_picture(str(ROOT / "figures" / "congestion_evidence.png"), width=Cm(17.0))
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    caption(doc, CAPTION)
    for text in SECTION[1:]:
        doc.add_paragraph(text)

    doc.add_paragraph("7. Algorithm or Code", style="Heading 1")
    doc.add_paragraph(CODE_INTRO)
    doc.add_paragraph("7.1 Algorithm 1: stuffing detection, after Qin et al. (2022, Appendix A-B)",
                      style="Heading 2")
    code_block(doc, ALGO_1)
    doc.add_paragraph(ALGO_1_TEXT)
    doc.add_paragraph("7.2 Verification checks", style="Heading 2")
    numbered(doc, CHECKS)
    doc.add_paragraph("7.3 Algorithm 2: per-block congestion label, after Lotem et al. (2022, Definition 1)",
                      style="Heading 2")
    code_block(doc, ALGO_2)
    doc.add_paragraph(ALGO_2_TEXT)
    doc.add_paragraph("7.4 Reproduction", style="Heading 2")
    doc.add_paragraph(REPRODUCE_TEXT)
    code_block(doc, REPRODUCE)

    doc.add_paragraph("References to add to the group list", style="Heading 1")
    for ref in NEW_REFERENCES:
        reference(doc, ref)
    reference(doc, EXISTING_REFERENCES, italic=True)

    doc.add_section(WD_SECTION.NEW_PAGE)
    doc.add_paragraph("Integration notes for the final edit (delete before merging)", style="Heading 1")
    numbered(doc, NOTES)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"saved {OUT}")
    print(f"section 3 body words: {sum(len(t.split()) for t in SECTION)}; caption words: {len(CAPTION.split())}")


if __name__ == "__main__":
    main()
