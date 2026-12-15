#!/usr/bin/env python3
"""
Builds 07_Conference_Paper/Smart_Footwear_Fall_Detection_IEEE.docx directly from
the IEEE A4 conference template (conference-template-a4.docx), normalizing strict
OOXML namespaces in memory while preserving all native IEEE styles, margins, and
two-column page geometry.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import List, Sequence, Tuple

import docx
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent
RAW_TEMPLATE_PATH = Path(r"C:\Users\lagis\Downloads\conference-template-a4.docx")
OUT_PATH = BASE_DIR / "Smart_Footwear_Fall_Detection_IEEE.docx"
FIG1_PATH = BASE_DIR / "figures" / "fig1_system_architecture.png"
FIG2_PATH = BASE_DIR / "figures" / "fig2_rtl_pipeline.png"
FIG3_PATH = BASE_DIR / "figures" / "fig3_sisfall_benchmark.png"
FIG4_PATH = BASE_DIR / "figures" / "fig4_hardware_prototype.png"

AUTHORS = [
    ("Dr. N. Gireesh", "Professor,", "gireesh.n@mbu.asia"),
    ("Lagisetty Vidya Charan", "UG Scholar,", "lagisettyvidyacharan141205@gmail.com"),
    ("Kummara Nandakishor", "UG Scholar,", "nandakishor@gmail.com"),
    ("Tajuddin Mahammad Ashraf", "UG Scholar,", "ashraf@gmail.com"),
    ("Shaik Sufiyan", "UG Scholar,", "sufiyanshaik@gmail.com"),
]


def load_ieee_template() -> docx.Document:
    """Convert Word Strict OOXML template to transitional OOXML in memory for python-docx."""
    buf = io.BytesIO()
    replacements = [
        (b'http://purl.oclc.org/ooxml/wordprocessingml/main', b'http://schemas.openxmlformats.org/wordprocessingml/2006/main'),
        (b'http://purl.oclc.org/ooxml/officeDocument/relationships', b'http://schemas.openxmlformats.org/officeDocument/2006/relationships'),
        (b'http://purl.oclc.org/ooxml/drawingml/main', b'http://schemas.openxmlformats.org/drawingml/2006/main'),
        (b'http://purl.oclc.org/ooxml/drawingml/wordprocessingDrawing', b'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'),
        (b'http://purl.oclc.org/ooxml/drawingml/picture', b'http://schemas.openxmlformats.org/drawingml/2006/picture'),
        (b'http://purl.oclc.org/ooxml/officeDocument/extendedProperties', b'http://schemas.openxmlformats.org/officeDocument/2006/extended-properties'),
        (b'http://purl.oclc.org/ooxml/officeDocument/customProperties', b'http://schemas.openxmlformats.org/officeDocument/2006/custom-properties'),
        (b'http://purl.oclc.org/ooxml/officeDocument/docPropsVTypes', b'http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes'),
        (b' w:conformance="strict"', b''),
    ]
    with zipfile.ZipFile(RAW_TEMPLATE_PATH, "r") as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith((".xml", ".rels")):
                for old, new in replacements:
                    data = data.replace(old, new)
            zout.writestr(item, data)
    buf.seek(0)
    return docx.Document(buf)


def set_run_font(run, name: str = "Times New Roman", size_pt: float | None = None,
                 bold: bool | None = None, italic: bool | None = None,
                 superscript: bool = False, subscript: bool = False):
    run.font.name = name
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if superscript:
        run.font.superscript = True
    if subscript:
        run.font.subscript = True


def clear_paragraph(p):
    p_el = p._p
    for child in list(p_el):
        if not child.tag.endswith("pPr"):
            p_el.remove(child)


def add_author_block(p, name: str, role: str, email: str, is_col_break_before: bool = False):
    """Populate an Author-styled paragraph verbatim per user-specified credentials."""
    if not is_col_break_before:
        clear_paragraph(p)
    else:
        br_run = p.add_run()
        br = OxmlElement("w:br")
        br.set(qn("w:type"), "column")
        br_run._r.append(br)

    lines = [
        (f"{name}\n", False, 8.8),
        (f"{role}\n", True, 8.5),
        ("Department of ECE,\n", True, 8.5),
        ("Mohan Babu University,\n", True, 8.5),
        ("Tirupati, Andhra Pradesh, India\n", False, 8.2),
        (email, False, 7.6 if len(email) > 26 else 8.2),
    ]
    for text, ital, sz in lines:
        r = p.add_run(text)
        set_run_font(r, size_pt=sz, italic=ital)


def add_body_p(doc: docx.Document, text: str) -> docx.text.paragraph.Paragraph:
    p = doc.add_paragraph(style="Body Text")
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_h1(doc: docx.Document, text: str):
    p = doc.add_paragraph(style="Heading 1")
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_h2(doc: docx.Document, text: str):
    p = doc.add_paragraph(style="Heading 2")
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_h5(doc: docx.Document, text: str):
    p = doc.add_paragraph(style="Heading 5")
    r = p.add_run(text)
    set_run_font(r)
    return p


def add_ref(doc: docx.Document, text: str):
    p = doc.add_paragraph(style="references")
    r = p.add_run(text)
    set_run_font(r, size_pt=7.8)
    return p


def add_equation(doc: docx.Document, parts: Sequence[Tuple[str, bool, str]], eq_num: str):
    """Add a centered, flush-right-numbered equation using the template's 'equation' style."""
    p = doc.add_paragraph(style="equation")
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    r_tab1 = p.add_run("\t")
    set_run_font(r_tab1, size_pt=8.8)
    for txt, ital, scr in parts:
        r = p.add_run(txt)
        set_run_font(
            r, size_pt=8.8, italic=ital,
            superscript=(scr == "sup"), subscript=(scr == "sub"),
        )
    r_tab2 = p.add_run("\t")
    set_run_font(r_tab2, size_pt=8.8)
    r_num = p.add_run(f"({eq_num})")
    set_run_font(r_num, size_pt=8.8, italic=False)
    return p


def add_ieee_table(doc: docx.Document, caption: str, headers: List[str],
                   rows: List[List[str]], col_widths_in: List[float],
                   footnote: str | None = None):
    """Add an IEEE top/bottom/header-ruled compact table with 'table head' above."""
    cap = doc.add_paragraph(style="table head")
    cap.paragraph_format.space_before = Pt(6)
    cap.paragraph_format.space_after = Pt(2)
    cap.paragraph_format.keep_with_next = True
    r_cap = cap.add_run(caption)
    set_run_font(r_cap, size_pt=7.8)

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = docx.enum.table.WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    tblPr = tbl._tbl.tblPr
    borders = parse_xml(f"""
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="6" w:space="0" w:color="000000"/>
            <w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/>
            <w:insideH w:val="single" w:sz="2" w:space="0" w:color="CCCCCC"/>
            <w:left w:val="none"/>
            <w:right w:val="none"/>
            <w:insideV w:val="none"/>
        </w:tblBorders>
    """)
    tblPr.append(borders)

    hdr_cells = tbl.rows[0].cells
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    for ci, htxt in enumerate(headers):
        cell = hdr_cells[ci]
        cell.width = Inches(col_widths_in[ci])
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:tcBorders>'))
        tcPr.append(parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="24" w:type="dxa"/><w:bottom w:w="24" w:type="dxa"/><w:left w:w="45" w:type="dxa"/><w:right w:w="45" w:type="dxa"/></w:tcMar>'))
        cp = cell.paragraphs[0]
        cp.style = doc.styles["table col head"]
        cp.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(1)
        cp.paragraph_format.space_after = Pt(1)
        cp.paragraph_format.keep_with_next = True
        cr = cp.add_run(htxt)
        set_run_font(cr, size_pt=7.6, bold=True)

    for ri, row_vals in enumerate(rows):
        row_cells = tbl.rows[ri + 1].cells
        r_trPr = tbl.rows[ri + 1]._tr.get_or_add_trPr()
        r_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        keep_next = ri < (len(rows) - 1) or bool(footnote)
        for ci, val in enumerate(row_vals):
            cell = row_cells[ci]
            cell.width = Inches(col_widths_in[ci])
            tcPr = cell._tc.get_or_add_tcPr()
            tcPr.append(parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="18" w:type="dxa"/><w:bottom w:w="18" w:type="dxa"/><w:left w:w="45" w:type="dxa"/><w:right w:w="45" w:type="dxa"/></w:tcMar>'))
            cp = cell.paragraphs[0]
            cp.style = doc.styles["table copy"]
            cp.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_before = Pt(0.5)
            cp.paragraph_format.space_after = Pt(0.5)
            if keep_next:
                cp.paragraph_format.keep_with_next = True
            cr = cp.add_run(val)
            set_run_font(cr, size_pt=7.4)

    if footnote:
        fn = doc.add_paragraph(style="table footnote")
        fn.paragraph_format.space_before = Pt(1.5)
        fn.paragraph_format.space_after = Pt(4)
        r_fn = fn.add_run(footnote)
        set_run_font(r_fn, size_pt=7.0, italic=True)
    else:
        sp = doc.add_paragraph(style="Normal")
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(3)
        r_sp = sp.add_run("")
        set_run_font(r_sp, size_pt=1.5)


def insert_span_figure(doc: docx.Document, img_path: Path, caption_text: str, width_in: float = 6.75):
    """Switch to 1-col continuous section, place centered full-width figure + caption, then resume 2-col."""
    p_brk1 = doc.add_paragraph(style="Normal")
    p_brk1.paragraph_format.space_before = Pt(0)
    p_brk1.paragraph_format.space_after = Pt(0)
    pPr1 = p_brk1._p.get_or_add_pPr()
    pPr1.append(parse_xml(f"""
        <w:sectPr {nsdecls("w")}>
            <w:type w:val="continuous"/>
            <w:pgSz w:w="595.30pt" w:h="841.90pt" w:code="9"/>
            <w:pgMar w:top="54pt" w:right="45.35pt" w:bottom="72pt" w:left="45.35pt" w:header="36pt" w:footer="36pt" w:gutter="0pt"/>
            <w:cols w:num="2" w:space="18pt"/>
            <w:docGrid w:linePitch="360"/>
        </w:sectPr>
    """))

    p_img = doc.add_paragraph(style="Normal")
    p_img.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(3)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph(style="figure caption")
    p_cap.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(5)
    r_cap = p_cap.add_run(caption_text)
    set_run_font(r_cap, size_pt=7.8)

    pPr_cap = p_cap._p.get_or_add_pPr()
    pPr_cap.append(parse_xml(f"""
        <w:sectPr {nsdecls("w")}>
            <w:type w:val="continuous"/>
            <w:pgSz w:w="595.30pt" w:h="841.90pt" w:code="9"/>
            <w:pgMar w:top="54pt" w:right="45.35pt" w:bottom="72pt" w:left="45.35pt" w:header="36pt" w:footer="36pt" w:gutter="0pt"/>
            <w:cols w:num="1" w:space="18pt"/>
            <w:docGrid w:linePitch="360"/>
        </w:sectPr>
    """))


def insert_col_figure(doc: docx.Document, img_path: Path, caption_text: str, width_in: float = 3.22):
    """Place a single-column centered figure with its 'figure caption' below."""
    p_img = doc.add_paragraph(style="Normal")
    p_img.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph(style="figure caption")
    p_cap.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(5)
    r_cap = p_cap.add_run(caption_text)
    set_run_font(r_cap, size_pt=7.8)


def build():
    doc = load_ieee_template()

    # 1. Strip instructional paragraphs & sample table
    body = doc._body._body
    for tbl in list(doc.tables):
        tbl._tbl.getparent().remove(tbl._tbl)
    for p in list(doc.paragraphs[12:]):
        p._p.getparent().remove(p._p)

    trailing_sect = body.xpath("./w:sectPr")[0]
    for cols in trailing_sect.xpath("./w:cols"):
        cols.set(qn("w:num"), "2")
        cols.set(qn("w:space"), "18pt")
    for pgMar in trailing_sect.xpath("./w:pgMar"):
        pgMar.set(qn("w:top"), "54pt")
        pgMar.set(qn("w:left"), "45.35pt")
        pgMar.set(qn("w:right"), "45.35pt")

    # 2. Title (P00) & remove subtitle note (P01)
    p_title = doc.paragraphs[0]
    clear_paragraph(p_title)
    r_title = p_title.add_run(
        "Design and Development of a Low-Power Hardware-Accelerated Smart Footwear System for Multimodal Emergency Detection"
    )
    set_run_font(r_title, size_pt=24.0)

    p1 = doc.paragraphs[1]
    p1._p.getparent().remove(p1._p)
    p_sp1 = doc.paragraphs[1]
    clear_paragraph(p_sp1)

    # 3. Exact 5 Authors (unchanged details) in horizontal 3 + 2 columns
    p_a1 = doc.paragraphs[3]
    p_a2 = doc.paragraphs[4]
    p_a3 = doc.paragraphs[5]
    p_a4_old = doc.paragraphs[6]
    p_sec2_end = doc.paragraphs[8]

    clear_paragraph(p_a1)
    add_author_block(p_a1, *AUTHORS[0], is_col_break_before=False)
    clear_paragraph(p_a2)
    add_author_block(p_a2, *AUTHORS[1], is_col_break_before=True)
    clear_paragraph(p_a3)
    add_author_block(p_a3, *AUTHORS[2], is_col_break_before=True)

    p_a4_old._p.getparent().remove(p_a4_old._p)

    for cols in p_sec2_end._p.xpath(".//w:cols"):
        cols.set(qn("w:num"), "2")
        cols.set(qn("w:space"), "36pt")
    clear_paragraph(p_sec2_end)
    p_sec2_end.style = doc.styles["Author"]
    add_author_block(p_sec2_end, *AUTHORS[3], is_col_break_before=False)
    add_author_block(p_sec2_end, *AUTHORS[4], is_col_break_before=True)

    # 4. Concise Abstract (~195 words, zero symbols/math/footnotes/acronyms) & Keywords
    p_abs = doc.paragraphs[-2]
    clear_paragraph(p_abs)
    r_al = p_abs.add_run("Abstract")
    set_run_font(r_al, size_pt=9.0, bold=True, italic=True)
    r_ad = p_abs.add_run("—")
    set_run_font(r_ad, size_pt=9.0, bold=True)
    r_at = p_abs.add_run(
        "Older adults living alone need fall monitors that do not fail when a sensor rotates in a shoe or flood caregivers with false alarms during housework. "
        "This paper builds an insole-to-cloud emergency detector combining four plantar Force-Sensitive Resistors and a six-axis Inertial Measurement Unit "
        "sampled at fifty hertz on an ESP32-C3 Super Mini, alongside a six-stage hardware engine synthesized in Xilinx Vivado 2025.2. "
        "At boot, unloaded insole pressure offsets are tared and converted with three-dimensional vector magnitudes into ten rotation-invariant features over one-second sliding windows. "
        "A depth-five decision tree feeds a two-of-three causal temporal filter, dual hard and soft impact gates, and a one-point-five-second stillness and unloading check before sounding an active-low local buzzer and sending Blynk alerts carrying NEO-6M satellite coordinates. "
        "Tested on 110,949 CAPPIMU windows, causal filtering cut false alarms by up to 77.0 percent; on 4,505 unseen SisFall trials across thirty-eight subjects, the detector reached 98.07 percent accuracy, 96.61 percent sensitivity, and a 0.96 percent false-positive rate. "
        "Implemented on an Artix-7 device in Q12 fixed-point arithmetic, the hardware pipeline matched 7,753 tree vectors with zero errors, ran in 181 clock cycles at 101.04 megahertz, and drew 127 milliwatts."
    )
    set_run_font(r_at, size_pt=9.0, bold=True)

    p_kw = doc.paragraphs[-1]
    clear_paragraph(p_kw)
    r_kl = p_kw.add_run("Keywords—")
    set_run_font(r_kl, size_pt=9.0, bold=True, italic=True)
    r_kt = p_kw.add_run(
        "smart footwear, multimodal sensor fusion, decision tree classification, orientation-invariant features, Q12 fixed-point RTL, Vivado, Blynk IoT."
    )
    set_run_font(r_kt, size_pt=9.0, bold=True, italic=True)

    # =========================================================================
    # SECTION I: INTRODUCTION
    # =========================================================================
    add_h1(doc, "Introduction")
    add_body_p(
        doc,
        "Unplanned falls often leave older adults injured and reluctant to live independently [7]. Camera-based room monitors raise privacy complaints and miss "
        "incidents outside rooms, while pendant alarms and waist belts are frequently left on nightstands or rejected due to visible stigma. Wrist sensors also false-trigger "
        "whenever a wearer claps, chops food, or swings an arm abruptly. Building sensing inside everyday footwear avoids forgetfulness because shoes are already put on "
        "before walking and directly measure ground reaction force alongside lower-limb kinematics [1], [3]."
    )
    add_body_p(
        doc,
        "Putting electronics inside a shoe introduces three stubborn signal-processing problems. First, raw heel-strike shocks during jogging, stair descent, or hard "
        "stomping regularly exceed 20 m/s² and closely resemble impact spikes from real falls. Second, cheap Force-Sensitive Resistors (FSRs) inside a tight shoe carry "
        "resting mechanical pre-load and scale linearly with wearer weight. Third, deep Convolutional Neural Networks (CNNs) and recurrent nets [5] require heavy matrix "
        "arithmetic that burns microcontroller battery and flash budget, whereas simple axis-aligned thresholds break whenever a six-degree-of-freedom Inertial Measurement "
        "Unit (IMU) sits at a slightly tilted angle across different shoe pairs [6]."
    )
    add_body_p(
        doc,
        "Auditing our initial baseline tree trained on the Composite Activities with Plantar Pressure and IMU (CAPPIMU) dataset [12] exposed these failures clearly. "
        "CAPPIMU straps its IMU to the right knee where gravity rests along negative Y (Ay ≈ −9.6 m/s²), whereas inside a shoe sole gravity splits unevenly across X, Y, "
        "and Z; raw axis splits immediately misclassify normal standing. Bench polling at 19 Hz also aliased impact shocks shorter than 100 ms. To resolve those gaps "
        "end-to-end, we contribute:"
    )
    add_body_p(
        doc,
        "1) An Orientation-Invariant Normalized 10-feature set (OIN-10) combining Signal Vector Magnitude (SVM), Gyroscope Magnitude (GM), vector jerk, power-on zero-tare "
        "subtraction, and weight-normalized pressure ratios evaluated on CAPPIMU [12] and 4,505 clinical trials from SisFall [13]."
    )
    add_body_p(
        doc,
        "2) Unified ESP32-C3 Super Mini firmware featuring a non-blocking 50 Hz loop, depth-5 OIN-10 tree evaluation, causal 2-of-3 temporal filtering, dual hard/soft fall gates, "
        "1.5 s post-impact immobility and unloading confirmation, an active-low buzzer on GPIO 4, and Wi-Fi Internet of Things (IoT) alerting with NEO-6M Global Positioning System (GPS) links on Blynk."
    )
    add_body_p(
        doc,
        "3) A six-stage Very-Large-Scale Integration (VLSI) Register-Transfer Level (RTL) accelerator in Verilog-2001 using signed Q12 fixed-point math and Block Random-Access "
        "Memory (BRAM) buffering, synthesized and timing-closed in Xilinx Vivado 2025.2 with 1.810 µs window latency."
    )

    # =========================================================================
    # SECTION II: RELATED WORK
    # =========================================================================
    add_h1(doc, "Related Work")
    add_body_p(
        doc,
        "Lin et al. [1] built one of the earliest smart-insole platforms combining multi-point plantar pressure arrays with inertial sensing for continuous daily gait tracking, "
        "confirming long-term wearer acceptance outside gait labs. Extending insoles toward clinical tracking, Ordieres-Meré, Grijalvo, Martín-Ávila, and Aladro [2] streamed "
        "insole gait telemetry to assess multiple sclerosis progression, while Wang et al. [3] fused footwear pressure and IMU data to measure altered foot-loading patterns "
        "in diabetic peripheral neuropathy. Rios, García, Yuan, and Huang [4] likewise showed that tree ensembles on insole pressure and 6-DOF IMU signals distinguish walking, "
        "sitting, and unstable gait with high cross-subject macro-F1. Because those systems target continuous gait logging or activity labels, they omit multi-stage fall verification."
    )
    add_body_p(
        doc,
        "Dedicated fall-detection studies span deep cloud hierarchies, microcontrollers, and IoT alerting. Qian et al. [5] distributed multi-level deep networks across body "
        "nodes to classify fall impacts accurately, at the cost of network compute overhead. On resource-tight microcontrollers, Rafee, Zishan, and Noor [6] demonstrated that shallow "
        "decision trees classify daily motion and falls fast with small memory footprints, though axis-locked training remains fragile if sensor orientation changes. Maruf, Haque, "
        "Hasan, Farhan, and Islam [7] reviewed edge fall predictors and noted persistent false alarms during energetic Activities of Daily Living (ADLs) among older adults. On the "
        "IoT hardware side, Jadav et al. [8] paired an ESP32 with an MPU6050 for connected emergency fall alerts, relying primarily on threshold impacts rather than multimodal shoe unloading."
    )
    add_body_p(
        doc,
        "Hardware designers have pushed inference efficiency further using custom fixed-point logic. Tian, Mercier, and Paolini [9] accelerated shallow-learning fall detection "
        "on ultra-low-power custom logic, cutting processor wakeup energy. Lo and Aziz [10] implemented a Verilog threshold fall detector on Field-Programmable Gate Array (FPGA) "
        "fabric, and Tahir, Morison, Skelton, and Gibson [11] partitioned fractal feature extraction into a hardware/software co-design on FPGA. Public benchmarks such as "
        "CAPPIMU [12] and SisFall [13] enable reproducible comparison across subjects, yet prior work rarely bridges foot-rotation invariance, causal confirmation, live ESP32-C3 "
        "Blynk/GPS telemetry, and a timing-closed six-stage Q12 Verilog pipeline in one design."
    )

    # =========================================================================
    # SECTION III: SYSTEM ARCHITECTURE
    # =========================================================================
    add_h1(doc, "System Architecture")
    add_h2(doc, "Wearable Hardware and Blynk IoT Prototype")
    add_body_p(
        doc,
        "Fig. 1 shows the complete edge-to-cloud layout. Four plantar FSRs sit under the heel, midfoot, forefoot, and toe, wired to Wi-Fi-safe ADC1 channels on an ESP32-C3 "
        "Super Mini: heel on General-Purpose Input/Output (GPIO) 0, midfoot on GPIO 1, toe on GPIO 2, and forefoot on GPIO 3 (Table I). Analog conversion uses 12-bit resolution "
        "(0–4095 counts), scaling the standing pressure baseline proportionally to 4000.0 counts so normalized ratios match offline training. Motion is read from an MPU6050/MPU6500 "
        "IMU (WHO_AM_I 0x68 or 0x70 verified at startup) over 100 kHz Inter-Integrated Circuit (I2C) on SDA GPIO 6 and SCL GPIO 7 at address 0x68, configured for ±16 g (2048 LSB/g), "
        "±2000 °/s (16.4 LSB/°/s), and a 42 Hz Digital Low-Pass Filter (DLPF)."
    )

    insert_span_figure(
        doc, FIG1_PATH,
        "Proposed smart footwear system showing ESP32-C3 Super Mini 50 Hz acquisition, OIN-10 classification, active-low GPIO 4 local alarm, NEO-6M GPS parsing, and Blynk IoT cloud dispatch.",
        width_in=6.75,
    )

    add_body_p(
        doc,
        "Instead of polling with blocking delays, loop() schedules sampling every 20,000 µs (50 Hz) using unsigned micros() subtraction. At boot with the shoe off the floor, "
        "calibrateZeroTare() averages 100 samples per FSR to cancel static insole pinch before entering monitoring. Subsequent frames fill 50-sample circular buffers (25-sample step, "
        "500 ms hop). Confirmed falls sound three non-blocking 300 ms beeps on an active-low buzzer (GPIO 4, LOW = ON, HIGH = OFF) driven by millis(), keeping 50 Hz sampling "
        "uninterrupted even if Wi-Fi drops."
    )
    add_body_p(
        doc,
        "A NEO-6M GPS module feeds NMEA sentences over Universal Asynchronous Receiver-Transmitter (UART) 1 (9600 baud, RX GPIO 20, TX GPIO 21) into TinyGPSPlus in loop() (capped "
        "at 64 bytes per pass). Over 2.4 GHz Wi-Fi station mode capped at 8.5 dBm (WIFI_POWER_8_5dBm), non-blocking Blynk.config() and a 1,000 ms timer push raw 12-bit FSRs to "
        "V0–V3 (Heel, Mid, Toe, Fore), G-force to V4, state text to V5 (Normal, High Foot Pressure above 3200 counts, Impact - Verifying, or FALL DETECTED!), and the Google Maps "
        "URL to V6. Confirmed falls call Blynk.logEvent(\"fall_alert\", ...) with peak G-force and GPS location under a 15 s cooldown. On connect/reconnect, BLYNK_CONNECTED() syncs V7 "
        "for manual buzzer control and alarm reset, while a buzzerMuted flag keeps V7 OFF silent and recovery pressure (> 50% baseline after 15 s) auto-rearms monitoring."
    )

    add_ieee_table(
        doc,
        "ESP32-C3 Super Mini Pinout and Blynk Virtual Pin Map",
        ["Subsystem / Signal", "Physical Pin / Bus", "Configuration & Blynk Mapping"],
        [
            ["Plantar FSRs (×4)", "ADC1: 0, 1, 2, 3 (12-bit)", "V0 Heel, V1 Mid, V2 Toe, V3 Fore"],
            ["MPU6050 / MPU6500", "I2C: SDA 6, SCL 7 (100 kHz)", "0x68/0x70 ID; ±16 g, ±2000°/s → V4"],
            ["NEO-6M GNSS", "UART1: RX 20, TX 21", "9600 baud NMEA → Maps Link (V6)"],
            ["Active-Low Buzzer", "GPIO 4 (Digital Out)", "LOW = ON, 3 × 300 ms beeps; V7 sync"],
            ["Wi-Fi / Blynk Cloud", "STA (8.5 dBm cap)", "1 Hz V5 status; fall_alert (15 s)"],
        ],
        [1.14, 1.05, 1.18],
    )

    add_h2(doc, "Six-Stage Q12 VLSI/RTL Hardware Architecture")
    add_body_p(
        doc,
        "To measure dedicated silicon performance, the signal chain was coded in synthesizable Verilog-2001 (smart_insole_rtl_top.v) targeting Xilinx Artix-7 (xc7a35tcpg236-1) "
        "in Vivado 2025.2 using signed 32-bit Q12 fixed-point math (12 fractional bits, scale 4096) with active-low synchronous reset, valid_in/valid_out handshaking, and "
        "clock-enable gating between 50 Hz ticks (Fig. 2):"
    )
    add_body_p(
        doc,
        "1) moving_avg_filter.v: Smooths all ten channels with power-of-2 4-tap shift-divide arithmetic (>>> 2), using zero Digital Signal Processing (DSP) slices (1,161 Look-Up Tables [LUTs], "
        "1,955 Flip-Flops [FFs], 1-cycle latency) and pre-loading the first sample to avoid startup attenuation."
    )
    add_body_p(
        doc,
        "2) fixed_window_processor.v: Buffers 50 packed 320-bit frames in dual-port BRAM (four RAMB36E1 + one RAMB18E1 tiles, 178 LUTs, 34 FFs), saving ~16,000 registers "
        "and emitting 50% overlapping bursts in 52 cycles."
    )
    add_body_p(
        doc,
        "3) feature_extractor.v: Squares IMU axes in pipelined 25×25 multipliers (17 DSP48E1 blocks), feeds two 26-stage restoring integer square-root units (pipelined_isqrt, II = 1) "
        "for SVM and GM plus a 13-stage heel divider, computes ×50 shift-add jerk and shifted-mean variance, and shares four 64-cycle normalizers (4,575 LUTs, 6,885 FFs, 125 cycles)."
    )
    add_body_p(
        doc,
        "4–6) Fusion, Decision Tree & Temporal Verifier: Stage 4 (multimodal_feature_fusion.v, 356 LUTs, 288 FFs) packs the OIN-10 bus and unloading flags in 1 cycle. "
        "Stage 5 (decision_tree_engine.v) executes signed <= threshold checks in 1 cycle using just 2 LUTs and 2 FFs. Stage 6 (temporal_verifier.v, 82 LUTs, 14 FFs) enforces the "
        "2-of-3 shift register, dual-path trigger, and five-state stillness finite state machine in 1 cycle."
    )

    insert_span_figure(
        doc, FIG2_PATH,
        "Six-stage Q12 fixed-point RTL pipeline (smart_insole_rtl_top) showing module hierarchy, Artix-7 resource footprint, cycle latency, and switching-activity power.",
        width_in=6.75,
    )

    # =========================================================================
    # SECTION IV: METHODOLOGY AND DATASET
    # =========================================================================
    add_h1(doc, "Methodology and Dataset")
    add_h2(doc, "Benchmark Datasets and Split Hygiene")
    add_body_p(
        doc,
        "We developed and cross-checked the detector across two complementary public benchmarks. The CAPPIMU dataset [12] holds 110,949 overlapping windows (50 samples at 50 Hz) "
        "from 30 participants across 21 activities—normal walking, running, cycling, sweeping, mopping, and ironing alongside forward, backward, lateral, and loss-of-balance falls. "
        "To eliminate window leakage across splits, subjects were grouped strictly: 21 subjects (77,851 windows) for training, 4 subjects (14,681 windows) for validation, and "
        "5 subjects (18,417 windows) for testing, with tree hyperparameters tuned by 5-fold StratifiedGroupKFold on subject_id. CAPPIMU supplies four regional insole proxies "
        "(heel: P6–P8 mean; midfoot: P4–P5 mean; forefoot: P2–P3 mean; toe: P1) with a right-knee IMU rather than a shoe IMU and binary window labels rather than onset timestamps."
    )
    add_body_p(
        doc,
        "To test cross-subject generalization on older adults, we ran the orientation-invariant confirmation cascade on all 4,505 raw trials of SisFall [13], spanning 38 "
        "subjects—23 young adults (SA01–SA23, 19–30 yr, 3,532 trials) and 15 elderly adults (SE01–SE15, 60–75 yr, 973 trials)—across 15 fall categories (F01–F15) and 19 ADLs "
        "(D01–D19). Because SisFall logs waist kinematics at 200 Hz (ADXL345 ±16 g, ITG3200 ±2000 °/s) without foot pressure, traces were scaled to SI units (m/s², rad/s) and "
        "downsampled 4:1 to 50 Hz."
    )

    add_h2(doc, "Orientation-Invariant Features, Verification & Q12 Quantization")
    add_body_p(
        doc,
        "Our first Balanced-12 tree (depth 6, 81 nodes, 41 leaves, threshold 0.8733) mixed four pressure proxies with eight axis-specific IMU statistics (Ax, Ay, Az, Gx, Gz). "
        "Expanding max_depth to 8 doubled node count (163 vs. 81) while raising validation false-positive rate (FPR) from 2.45% to 3.05% for negligible F2 gain (0.6315 vs. 0.6317), "
        "and knee-aligned axis splits broke completely on rotated foot sensors. The deployed OIN-10 pipeline therefore computes rotation-invariant norms per sample k across each "
        "50-sample window (dt = 0.02 s):"
    )
    add_equation(
        doc,
        [
            ("SVM", False, ""), ("k", True, "sub"), (" = √(", False, ""),
            ("A", True, ""), ("x,k", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("A", True, ""), ("y,k", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("A", True, ""), ("z,k", True, "sub"), ("2", False, "sup"),
            ("),   GM", False, ""), ("k", True, "sub"), (" = √(", False, ""),
            ("G", True, ""), ("x,k", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("G", True, ""), ("y,k", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("G", True, ""), ("z,k", True, "sub"), ("2", False, "sup"),
            (")", False, ""),
        ],
        "1",
    )
    add_equation(
        doc,
        [
            ("J", True, ""), ("max", False, "sub"), (" = max", False, ""), ("1≤k<W", True, "sub"),
            (" |SVM", False, ""), ("k", True, "sub"), (" − SVM", False, ""), ("k−1", True, "sub"), ("| / Δ", False, ""), ("t", True, ""),
            (" = 50·max|ΔSVM|", False, ""),
        ],
        "2",
    )
    add_equation(
        doc,
        [
            ("P", True, ""), ("tot", True, "sub"), (" = Σ", False, ""), ("i", True, "sub"), ("FSR", False, ""), ("i", True, "sub"),
            (",  P", False, ""), ("norm", True, "sub"), (" = P", True, ""), ("tot", True, "sub"), ("/P", False, ""), ("base", True, "sub"),
            (",  R", False, ""), ("heel", True, "sub"), (" = FSR", False, ""), ("h", True, "sub"), ("/P", False, ""), ("tot", True, "sub"),
        ],
        "3",
    )
    add_body_p(
        doc,
        "Seven motion features (SVM_max, SVM_min, SVM_range, SVM_std, GM_max, GM_range, Jerk_max) combine with three zero-tared pressure ratios (P_total_min_ratio, P_drop_range, "
        "Heel_ratio_mean) into the depth-5 OIN-10 tree. For one-pass RTL variance around gravity without subtraction cancellation, each sample is offset by SVM_0 (d_k = SVM_k − SVM_0):"
    )
    add_equation(
        doc,
        [
            ("σ", True, ""), ("SVM", False, "sub"), ("2", False, "sup"),
            (" = [ ", False, ""), ("W", True, ""), (" · Σ ", False, ""), ("d", True, ""), ("k", True, "sub"), ("2", False, "sup"),
            (" − (Σ ", False, ""), ("d", True, ""), ("k", True, "sub"), (")", False, ""), ("2", False, "sup"),
            (" ] / ", False, ""), ("W", True, ""), ("2", False, "sup"),
        ],
        "4",
    )
    add_body_p(
        doc,
        "Tree outputs y[n] ∈ {0, 1} feed a causal 2-of-3 window filter T_2/3[n] and dual hard/soft fall trigger every 500 ms step:"
    )
    add_equation(
        doc,
        [
            ("T", True, ""), ("2/3", False, "sub"), ("[", False, ""), ("n", True, ""), ("] = I(", False, ""),
            ("y", True, ""), ("[", False, ""), ("n", True, ""), ("]+", False, ""),
            ("y", True, ""), ("[", False, ""), ("n", True, ""), ("−1]+", False, ""),
            ("y", True, ""), ("[", False, ""), ("n", True, ""), ("−2]≥2),  Trig=(", False, ""),
            ("T", True, ""), ("2/3", False, "sub"), ("∧S)∨F", False, ""),
        ],
        "5",
    )
    add_body_p(
        doc,
        "In (5), hard-impact path S triggers on SVM_max > 20.0 m/s² or Jerk_max > 200 m/s³, while soft-fall path F triggers on SVM_max > 14.0 m/s² paired with plantar "
        "unloading (P_total_min_ratio < 0.20 and P_drop_range > 0.40). After a 1.0 s settle delay, the firmware checks 1.5 s of low dispersion (SVM_std < 1.2 m/s²), low spin (GM_max < 1.0 rad/s), and collapsed load (P_tot < 0.35 P_base) before dispatching alerts. Sweeping integer scaling "
        "from Q4 to Q16 across 110,949 CAPPIMU windows (Table II) showed Q12 (scale 4096) keeps errors at 2 / 110,949 (0.0018%, zero val/test errors) while staying within 31 signed bits of int32."
    )

    add_ieee_table(
        doc,
        "Fixed-Point Precision Sweep Across 110,949 CAPPIMU Windows",
        ["Format", "Scale", "Train Err", "Val / Test Err", "All-Split Rate (%)"],
        [
            ["Q4", "16", "292 / 77,851", "34 / 49", "375 (0.3380%)"],
            ["Q6", "64", "46 / 77,851", "4 / 6", "56 (0.0505%)"],
            ["Q8", "256", "16 / 77,851", "3 / 0", "19 (0.0171%)"],
            ["Q10", "1,024", "3 / 77,851", "0 / 0", "3 (0.0027%)"],
            ["Q12 (Sel.)", "4,096", "2 / 77,851", "0 / 0", "2 (0.0018%)"],
            ["Q14", "16,384", "1 / 77,851", "0 / 0", "1 (0.0009%)"],
            ["Q16", "65,536", "0 / 77,851", "0 / 0", "0 (0.0000%)"],
        ],
        [0.62, 0.50, 0.76, 0.68, 0.81],
        footnote="Q12 selected for hardware/firmware because 31 signed bits fit inside uniform int32.",
    )

    # =========================================================================
    # SECTION V: RESULTS AND DISCUSSION
    # =========================================================================
    add_h1(doc, "Results and Discussion")
    add_h2(doc, "Classification Performance on CAPPIMU and SisFall")
    add_body_p(
        doc,
        "Single-window CAPPIMU classification struggled with household chores: sweeping, mopping, and ironing produced repetitive sharp impacts that pushed raw Balanced-12 "
        "validation FPR to 2.45% at 55.21% precision [12]. Adding causal 2-of-3 confirmation weeded out isolated chore spikes and raised validation precision to 82.13% at 0.60% FPR "
        "(a 75.6% false-alarm drop, Table III), while ironing-weighted tuning tightened validation FPR further to 0.56% (-77.0%) at the expense of lowering validation recall from 65.53% "
        "to 58.89%. On raw 7,753 windows from Subject 8 spanning all 21 activities (370 fall, 7,383 ADL), retraining with orientation-invariant OIN-10 features under 5-fold cross-validation "
        "improved recall from 83.51% (raw) to 89.19% with 2-of-3 filtering and cut raw false window triggers by 7.6%."
    )

    add_ieee_table(
        doc,
        "CAPPIMU Validation & Subject-8 OIN-10 Progression",
        ["Model / Pipeline Stage", "Dataset Split", "Recall (%)", "Prec. (%)", "FPR (%)"],
        [
            ["Balanced-12 Raw (Depth 6)", "CAPPIMU Val (14,681)", "65.53", "55.21", "2.45"],
            ["Balanced-12 + 2-of-3 Filter", "CAPPIMU Val (14,681)", "59.66", "82.13", "0.60"],
            ["Ironing-Weighted + 2-of-3", "CAPPIMU Val (14,681)", "58.89", "82.83", "0.56"],
            ["OIN-10 Tree Raw (Depth 5)", "Subject 8 Raw (7,753)", "83.51", "19.88", "16.86"],
            ["OIN-10 + 2-of-3 Filter", "Subject 8 Raw (7,753)", "89.19", "22.30", "15.58"],
        ],
        [1.40, 0.92, 0.35, 0.35, 0.35],
    )

    add_body_p(
        doc,
        "Table III also clarifies why raw precision differs across datasets: Subject 8's 7,753 raw windows include only 370 fall windows versus 7,383 ADLs without a post-impact stillness filter, so raw single-stage precision sits at 22.30% (15.58% FPR). Cascading that Stage 5 OIN-10 tree with the Stage 6 dual-path trigger, 1.5 s stillness verification, and plantar unloading eliminates sustained locomotion spikes, explaining why SisFall trial-level FPR drops below 1%."
    )

    add_body_p(
        doc,
        "When evaluated externally across all 4,505 raw trials of SisFall [13] (SVM_max > 22.0 m/s², SVM_min < 6.8 m/s², GM_max > 1.20 rad/s, 1.5 s stillness, tilt > 40°), the pipeline "
        "reached 98.07% overall accuracy, 96.61% fall sensitivity (1,737 / 1,798 falls caught), 99.04% ADL specificity (2,681 / 2,707 daily trials cleared), 98.53% precision, and 0.96% FPR "
        "(only 26 false alarms across 2,707 ADL recordings, Table IV). Elderly subjects (SE01–SE15, ages 60–75) held 97.12% accuracy (945 / 973), close to young adults at 98.33% (3,473 / 3,532)."
    )

    insert_col_figure(
        doc, FIG3_PATH,
        "SisFall benchmark results across 4,505 trials [13]: (a) sensitivity across F01–F15 fall classes highlighting softer collapses (F11, F13); (b) cohort accuracy across young and elderly adults.",
        width_in=3.20,
    )

    add_body_p(
        doc,
        "Breakdowns by activity category in Fig. 3 explain where the remaining errors sit. Fast walking (D01–D02), jogging (D03–D04), stair climbing (D05–D06), and jumping (D19)—13 "
        "of 19 ADL classes total—scored 100.0% specificity because movement continued past the 1.5 s stillness window (SVM_std > 2.0 m/s²). Brief chair-drop or stumble transitions (D14 at "
        "93.16% and D13 at 96.67%) caused 17 of the 26 false alarms. Among the 61 missed falls, abrupt forward and lateral falls (F04, F05, F08) exceeded 99.17% recall (119 / 120), whereas "
        "low-acceleration slumps ending seated against furniture—F13 (90.00%, 108 / 120), F11 (92.50%), F07 (95.83%), and F10 (95.80%)—lacked sharp impact peaks; adding plantar unloading in "
        "our physical shoe target directly addresses those damped collapses."
    )

    add_ieee_table(
        doc,
        "SisFall Clinical Benchmark Summary (4,505 Trials, 38 Subjects)",
        ["Cohort / Metric", "Trials", "Score / Accuracy", "Counts / Breakdown"],
        [
            ["All Trials (15 Falls + 19 ADLs)", "4,505", "98.07% (F1: 97.56%)", "TP 1,737 / FP 26 / FN 61 / TN 2,681"],
            ["Elderly Adults (SE01–SE15)", "973", "97.12% (945 / 973)", "Ages 60–75 yr Subgroup"],
            ["Young Adults (SA01–SA23)", "3,532", "98.33% (3,473 / 3,532)", "Ages 19–30 yr Subgroup"],
            ["Sensitivity / Specificity", "1,798 / 2,707", "96.61% / 99.04%", "FPR 0.96% | Prec 98.53%"],
        ],
        [1.38, 0.48, 0.74, 0.77],
    )

    add_h2(doc, "Vivado 2025.2 RTL Verification and Hardware Metrics")
    add_body_p(
        doc,
        "In Vivado 2025.2 simulation, the Q12 decision tree matched all 7,753 golden feature vectors with zero mismatches, and the full six-stage RTL top processed 875 real CAPPIMU samples "
        "(walk, fast run, fall, and post-fall stillness across 34 overlapping windows) in 155.97 µs simulation time with zero mismatches, rejecting running spikes and asserting all 6 expected alarms. "
        "Initially, combinational multiplier chains in feature_extractor.v consumed 37 DSP48E1 slices and missed 100 MHz timing by −8.294 ns. Registering multiplier products and time-sharing "
        "the four window normalizers cut DSP usage to 17 slices (18.89%) and closed routed Artix-7 timing at +0.103 ns Worst Negative Slack (WNS), 0.000 ns Total Negative Slack (TNS), +0.046 ns "
        "Worst Hold Slack (WHS), and Fmax = 101.04 MHz with zero failing endpoints out of 29,056."
    )
    add_body_p(
        doc,
        "Out-of-context synthesis (Table V, Table VI) uses 6,353 LUTs (30.54%), 9,277 FFs (22.30%), and 4.5 BRAM tiles, finishing each 50-sample window in 181 cycles (1.810 µs at 100 MHz, "
        "0.0091% of the 20 ms sampling period; 3.620 µs at 50 MHz). Annotated with simulation switching activity (SAIF covering 5,845 of 24,262 nets, 24%), total on-chip power is 127 mW at "
        "25.6 °C junction temperature—69 mW device static and 58 mW dynamic (Clocks 18 mW, DSPs 15 mW, Slice Logic 9 mW, Signals 8 mW, BRAM 7 mW, and 0 mW I/O due to Bonded IOB = 0)."
    )

    add_ieee_table(
        doc,
        "Vivado 2025.2 Routed Hardware Evaluation (Artix-7 xc7a35tcpg236-1)",
        ["Hardware Metric", "Observed Value", "Available / Margin", "Report / Notes"],
        [
            ["Slice LUTs / FFs", "6,353 / 9,277", "30.54% / 22.30%", "0 Latches; Top + 6 Stages"],
            ["DSP48E1 / BRAM", "17 / 4.5 tiles", "18.89% / 9.00%", "Stage 3 DSP; Stage 2 BRAM"],
            ["Decision Tree Core", "2 LUT / 2 FF", "0 DSPs (1 cycle)", "Stage 5 Q12 comparators"],
            ["Timing (100 MHz)", "WNS +0.103 ns", "Fmax = 101.04 MHz", "TNS 0.000 ns; WHS +0.046 ns"],
            ["Window Latency", "181 cycles", "1.810 µs @ 100 MHz", "3.620 µs @ 50 MHz (0.0181%)"],
            ["On-Chip Power (SAIF)", "127 mW total", "58 mW Dyn / 69 mW Stat", "OOC (IOB = 0); 25.6 °C"],
        ],
        [1.00, 0.68, 0.84, 0.85],
        footnote="Zero failing paths across 29,056 setup/hold endpoints. Physical FPGA board testing is excluded.",
    )

    add_ieee_table(
        doc,
        "Hierarchical Artix-7 Resource Distribution Across RTL Stages",
        ["RTL Module Hierarchy", "LUTs", "Flip-Flops", "BRAM / DSP"],
        [
            ["Stage 1: moving_avg_filter (10 ch)", "1,161", "1,955", "0 / 0"],
            ["Stage 2: fixed_window_processor", "178", "34", "4.5 / 0"],
            ["Stage 3: feature_extractor (Core)", "1,695", "2,959", "0 / 17"],
            ["  — pipelined_isqrt (SVM + GM)", "2,146", "3,282", "0 / 0"],
            ["  — pipelined_heel_div (13-stage)", "738", "644", "0 / 0"],
            ["Stage 4: multimodal_feature_fusion", "356", "288", "0 / 0"],
            ["Stage 5: decision_tree_engine", "2", "2", "0 / 0"],
            ["Stage 6: temporal_verifier + Top Glue", "82", "113", "0 / 0"],
        ],
        [1.64, 0.46, 0.56, 0.71],
        footnote="Sub-module LUTs sum slightly above 6,353 before Vivado cross-hierarchy LUT combining.",
    )

    add_h2(doc, "Embedded Prototype Bench Verification & Design Trade-Offs")
    add_body_p(
        doc,
        "On embedded microcontrollers, single-window decision tree evaluation runs well under 50 µs on single-core ESP32-C3 hardware (and under 15 µs in dual-core ESP32 profiling), leaving "
        "ample headroom inside the 20 ms acquisition loop for 1 Hz Blynk telemetry and NMEA GPS decoding. Bench functional checks on the assembled 3D-printed smart footwear prototype (Fig. 4) "
        "verified stable 50 Hz micros() circular buffering without Wi-Fi starvation, clean V5 state transitions, 3 × 300 ms active-low GPIO 4 beeps, V7 mute/reset sync, and Google Maps alert links."
    )

    insert_col_figure(
        doc, FIG4_PATH,
        "Assembled physical smart footwear hardware prototype showing the 3D-printed shoe footbed with heel FSR (left) and exposed sole cavity housing the toe, midfoot, and forefoot FSRs, voltage-divider wiring, NEO-6M GPS antenna, power switch, USB-C LiPo charger, and ESP32-C3/IMU/buzzer bay (right).",
        width_in=2.62,
    )
    add_body_p(
        doc,
        "Comparing our architecture against existing embedded and hardware studies clarifies its design trade-offs. Microcontroller decision trees such as Rafee, Zishan, and Noor [6] run fast in software but drop accuracy when knee-trained splits meet shoe-mounted gravity offsets or rapid heel shocks. Pure threshold-based Verilog implementations like Lo and Aziz [10] consume very small LUT footprints yet remain vulnerable to hard heel strikes and rhythmic household chores without multimodal unloading checks. By keeping only the six-stage arithmetic pipeline and compacted 2-LUT Q12 tree on custom logic—backed by BRAM ring buffering and causal verification—our engine balances low hardware area with false-alarm suppression."
    )
    add_body_p(
        doc,
        "Two architectural limits bound these results. First, 69 mW static power on Artix-7 stems from general-purpose SRAM FPGA fabric; moving the verified Q12 netlist to a standard-cell "
        "Application-Specific Integrated Circuit (ASIC) with inter-tick clock gating would lower idle power sharply for multi-week battery wear, complementing shallow-learning hardware designs such as Tian, Mercier, and Paolini [9]. Second, Table VII separates completed bench "
        "verification from supervised mat trials needed to measure real clinical sensitivity on elderly wearers."
    )

    add_ieee_table(
        doc,
        "ESP32-C3 Prototype Bench Verification & Clinical Trial Status",
        ["Subsystem / Protocol", "Implemented Configuration", "Observed Status / Target"],
        [
            ["50 Hz Sampling & Zero-Tare", "Non-blocking micros() loop; 100-sample tare; MPU6050/6500 (100 kHz I2C)", "Verified continuous 50-sample overlap with zero Wi-Fi starvation"],
            ["V5 State & Stillness Gate", "12-bit FSR (>3200 flag); 1.0 s settle + 1.5 s stillness & <35% baseline", "Verified clean V5 transitions across all 4 dashboard states"],
            ["Buzzer, GPS & Blynk Sync", "GPIO 4 (3×300 ms), NEO-6M UART1, 8.5 dBm STA, V7 sync & auto-rearm", "Verified V0–V7 telemetry, Maps URL, & 15 s fall_alert dispatch"],
            ["Supervised Mat Falls & ADLs", "Wearable FSR + IMU shoe sensitivity/specificity trials on elderly cohort", "[TO BE FILLED AFTER CLINICAL TRIALS]"],
        ],
        [1.06, 1.15, 1.16],
    )

    # =========================================================================
    # SECTION VI: CONCLUSION AND FUTURE WORK
    # =========================================================================
    add_h1(doc, "Conclusion and Future Work")
    add_body_p(
        doc,
        "This paper demonstrated a multimodal smart footwear emergency detector bridging orientation-invariant learning, ESP32-C3 IoT firmware, and a six-stage Q12 Verilog accelerator. "
        "Moving from knee-aligned CAPPIMU features to OIN-10 norms, zero-tare plantar normalization, causal 2-of-3 confirmation, and 1.5 s stillness gating cut CAPPIMU false alarms by up to "
        "77.0% and achieved 98.07% accuracy, 96.61% sensitivity, and 0.96% FPR across 4,505 unseen SisFall trials (97.12% elderly accuracy). Hardware synthesis on Artix-7 closed 100 MHz timing "
        "(+0.103 ns slack, 181 cycles / 1.810 µs latency, 127 mW SAIF power) with zero verification mismatches, while ESP32-C3 bench tests verified live 50 Hz sampling, GPIO 4 alarming, and GPS-linked Blynk alerts."
    )
    add_body_p(
        doc,
        "Next steps focus on three areas: (1) collecting ethics-approved fall and vigorous ADL mat trials directly from the shoe-mounted FSR and MPU6500 sensors under Table VII; "
        "(2) extending out-of-context synthesis to pin-constrained FPGA board validation and ASIC prototyping paired with SIM800L cellular fallback and a 30 s wearer cancellation timer; and "
        "(3) adding light-sleep duty cycling plus online FSR drift recalibration for multi-day battery life."
    )

    # =========================================================================
    # ACKNOWLEDGMENT & REFERENCES (13 Ordered Verified IEEE References)
    # =========================================================================
    add_h5(doc, "Acknowledgment")
    add_body_p(
        doc,
        "The authors thank the Department of Electronics and Communication Engineering, Mohan Babu University, Tirupati, for laboratory resources and guidance throughout prototype testing and RTL verification."
    )

    add_h5(doc, "References")
    refs = [
        'F. Lin, C. Song, Z. Jin, W. Xu, K. Ren, and C. Li, "Smart Insole: A Wearable Sensor Device for Unobtrusive Gait Monitoring in Daily Life," IEEE Trans. Ind. Informat., vol. 12, no. 6, pp. 2281–2291, Dec. 2016, doi: 10.1109/TII.2016.2585643.',
        'J. Ordieres-Meré, M. Grijalvo, G. Martín-Ávila, and Y. Aladro, "Remote gait monitoring system to facilitate assessment of people with multiple sclerosis," IEEE Internet Things J., vol. 12, no. 24, pp. 54348–54367, Dec. 2025, doi: 10.1109/JIOT.2025.3620236.',
        'X. Wang, A. Xie, J. Zhang, J. Huang, X. Geng, W. Zhao, J. Yin, X. Ma, and W.-M. Chen, "Multi-modal sensor fusion in smart footwear to capture altered gait dynamics in patients with diabetic peripheral neuropathy: System validation and clinical applications," Gait Posture, vol. 128, Art. no. 110196, 2026, doi: 10.1016/j.gaitpost.2026.110196.',
        'E. Rios, A. García, F. Yuan, and X. Huang, "Smart Insole Human Activity Recognition for Continuous Monitoring in Elderly Care," Sep. 2026, arXiv:2609.19359, doi: 10.48550/arXiv.2609.19359.',
        'X. Qian, H. Chen, H. Jiang, J. Green, H. Cheng, and M.-C. Huang, "Wearable Computing With Distributed Deep Learning Hierarchy: A Study of Fall Detection," IEEE Sensors J., vol. 20, no. 16, pp. 9408–9416, Aug. 2020, doi: 10.1109/JSEN.2020.2988667.',
        'A. N. M. Rafee, M. A. O. Zishan, and J. Noor, "Decision tree-based real-time personalized human activity recognition and fall detection utilizing cost effective highly resource-constrained microcontrollers," J. Syst. Archit., vol. 176, Art. no. 103796, 2026, doi: 10.1016/j.sysarc.2026.103796.',
        'M. Maruf, M. M. Haque, M. M. Hasan, M. Farhan, and A. Islam, "State-of-the-art review on fall prediction among older adults: Exploring edge devices as a promising approach for the future," Meas.: Sensors, vol. 39, Art. no. 101878, 2025, doi: 10.1016/j.measen.2025.101878.',
        'R. Jadav, K. Shah, B. Kundaliya, M. Desai, U. Patel, and T. Patel, "ESP32 and MPU6050 Enabled IoT Solution for Human Fall Detection," in Proc. IEEE Int. Symp. Smart Electron. Syst. (iSES), 2025, pp. 357–360, doi: 10.1109/iSES67504.2025.00075.',
        'J. Tian, P. Mercier, and C. Paolini, "Ultra low-power, wearable, accelerated shallow-learning fall detection for elderly at-risk persons," Smart Health, vol. 33, Art. no. 100498, 2024, doi: 10.1016/j.smhl.2024.100498.',
        'P. M. Lo and A. A. Aziz, "A FPGA threshold-based fall detection algorithm for elderly fall monitoring with verilog," Bull. Electr. Eng. Informat., vol. 10, no. 5, pp. 2477–2487, Oct. 2021, doi: 10.11591/eei.v10i5.3152.',
        'A. Tahir, G. Morison, D. A. Skelton, and R. M. Gibson, "Hardware/Software Co-Design of Fractal Features Based Fall Detection System," Sensors, vol. 20, no. 8, Art. no. 2322, Apr. 2020, doi: 10.3390/s20082322.',
        'B. Luo, Q. Qiu, T. Zhu, and Z. Liu, "CAPPIMU: A Composite Activities Dataset for Human Activity Recognition Utilizing Plantar Pressure and IMU Sensors," in Intelligent Information Processing XII, Cham, Switzerland: Springer, 2024, pp. 87–100, doi: 10.1007/978-3-031-57919-6_7.',
        'A. Sucerquia, J. D. López, and J. F. Vargas-Bonilla, "SisFall: A Fall and Movement Dataset," Sensors, vol. 17, no. 1, Art. no. 198, Jan. 2017, doi: 10.3390/s17010198.',
    ]
    for ref in refs:
        add_ref(doc, ref)

    doc.save(str(OUT_PATH))
    print(f"Saved -> {OUT_PATH}")


if __name__ == "__main__":
    build()
