#!/usr/bin/env python3
"""
Builds 07_Conference_Paper/Smart_Footwear_Fall_Detection_IEEE.docx from the
IEEE A4 conference template (via template_working.docx), preserving all native
IEEE styles, numbering, margins, and two-column page geometry.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import List, Sequence, Tuple

import docx
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_PATH = BASE_DIR / "template_working.docx"
OUT_PATH = BASE_DIR / "Smart_Footwear_Fall_Detection_IEEE.docx"
FIG1_PATH = BASE_DIR / "figures" / "fig1_system_architecture.png"
FIG2_PATH = BASE_DIR / "figures" / "fig2_rtl_pipeline.png"
FIG3_PATH = BASE_DIR / "figures" / "fig3_sisfall_benchmark.png"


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


def add_author_block(p, name: str, is_col_break_before: bool = False):
    """Populate an Author-styled paragraph cleanly."""
    if not is_col_break_before:
        clear_paragraph(p)
    else:
        br_run = p.add_run()
        br = OxmlElement("w:br")
        br.set(qn("w:type"), "column")
        br_run._r.append(br)

    lines = [
        (f"{name}\n", False),
        ("Dept. of Electronics and Communication Engineering\n", True),
        ("Mohan Babu University\n", True),
        ("Tirupati, India\n", False),
        ("[email or ORCID]", False),
    ]
    for text, ital in lines:
        r = p.add_run(text)
        set_run_font(r, size_pt=9.0, italic=ital)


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
    set_run_font(r, size_pt=8.0)
    return p


def add_equation(doc: docx.Document, parts: Sequence[Tuple[str, bool, str]], eq_num: str):
    """
    Add a centered, flush-right-numbered equation using the template's 'equation' style.
    parts: list of (text, italic, script) where script in ('', 'sub', 'sup').
    """
    p = doc.add_paragraph(style="equation")
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(5)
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
    cap.paragraph_format.space_before = Pt(8)
    cap.paragraph_format.space_after = Pt(3)
    cap.paragraph_format.keep_with_next = True
    r_cap = cap.add_run(caption)
    set_run_font(r_cap, size_pt=8.0)

    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = docx.enum.table.WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Apply crisp IEEE horizontal borders (top, header-bottom, table-bottom; no outer side clutter)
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

    # Header row
    hdr_cells = tbl.rows[0].cells
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    for ci, htxt in enumerate(headers):
        cell = hdr_cells[ci]
        cell.width = Inches(col_widths_in[ci])
        tcPr = cell._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:tcBorders>'))
        tcPr.append(parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="30" w:type="dxa"/><w:bottom w:w="30" w:type="dxa"/><w:left w:w="50" w:type="dxa"/><w:right w:w="50" w:type="dxa"/></w:tcMar>'))
        cp = cell.paragraphs[0]
        cp.style = doc.styles["table col head"]
        cp.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_before = Pt(1)
        cp.paragraph_format.space_after = Pt(1)
        cp.paragraph_format.keep_with_next = True
        cr = cp.add_run(htxt)
        set_run_font(cr, size_pt=7.8, bold=True)

    # Body rows
    for ri, row_vals in enumerate(rows):
        row_cells = tbl.rows[ri + 1].cells
        r_trPr = tbl.rows[ri + 1]._tr.get_or_add_trPr()
        r_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        keep_next = ri < (len(rows) - 1) or bool(footnote)
        for ci, val in enumerate(row_vals):
            cell = row_cells[ci]
            cell.width = Inches(col_widths_in[ci])
            tcPr = cell._tc.get_or_add_tcPr()
            tcPr.append(parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="22" w:type="dxa"/><w:bottom w:w="22" w:type="dxa"/><w:left w:w="50" w:type="dxa"/><w:right w:w="50" w:type="dxa"/></w:tcMar>'))
            cp = cell.paragraphs[0]
            cp.style = doc.styles["table copy"]
            cp.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_before = Pt(0.5)
            cp.paragraph_format.space_after = Pt(0.5)
            if keep_next:
                cp.paragraph_format.keep_with_next = True
            cr = cp.add_run(val)
            set_run_font(cr, size_pt=7.6)

    if footnote:
        fn = doc.add_paragraph(style="table footnote")
        fn.paragraph_format.space_before = Pt(2)
        fn.paragraph_format.space_after = Pt(6)
        r_fn = fn.add_run(footnote)
        set_run_font(r_fn, size_pt=7.2, italic=True)
    else:
        sp = doc.add_paragraph(style="Normal")
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(4)
        r_sp = sp.add_run("")
        set_run_font(r_sp, size_pt=2.0)


def insert_span_figure(doc: docx.Document, img_path: Path, caption_text: str, width_in: float = 6.90):
    """Switch to 1-col continuous section, place centered full-width figure + caption, then resume 2-col."""
    # Close current 2-col section via continuous break on a small spacer paragraph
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
    p_img.paragraph_format.space_before = Pt(4)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph(style="figure caption")
    p_cap.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(6)
    r_cap = p_cap.add_run(caption_text)
    set_run_font(r_cap, size_pt=8.0)

    # Close 1-col section so following text resumes 2-col layout cleanly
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


def insert_col_figure(doc: docx.Document, img_path: Path, caption_text: str, width_in: float = 3.30):
    """Place a single-column centered figure with its 'figure caption' below."""
    p_img = doc.add_paragraph(style="Normal")
    p_img.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(5)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph(style="figure caption")
    p_cap.alignment = docx.enum.text.WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(2)
    p_cap.paragraph_format.space_after = Pt(6)
    r_cap = p_cap.add_run(caption_text)
    set_run_font(r_cap, size_pt=8.0)


def build():
    doc = docx.Document(str(TEMPLATE_PATH))

    # 1. Remove instructional body (P12..P90) and TABLE 0 cleanly
    body = doc._body._body
    for tbl in list(doc.tables):
        tbl._tbl.getparent().remove(tbl._tbl)
    for p in list(doc.paragraphs[12:]):
        p._p.getparent().remove(p._p)

    # Set trailing body sectPr to standard IEEE A4 2-column geometry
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

    # Clear P01 (subtitle note) and P02 spacer so compact spacing holds
    p1 = doc.paragraphs[1]
    p1._p.getparent().remove(p1._p)
    # Note indices shifted by -1 after removing P01:
    # Old P02->1, P03->2, P04->3, P05->4, P06->5, P07->6, P08->7, P09->8, P10->9, P11->10
    p_sp1 = doc.paragraphs[1]
    clear_paragraph(p_sp1)

    # 3. 5 Authors arranged horizontally: Row 1 (3 cols) + Row 2 (2 cols)
    # Sec 1 (P03..P07): keep P03 (Author 1), P04 (Author 2 after col break), P05 (Author 3 after col break)
    p_a1 = doc.paragraphs[3]
    p_a2 = doc.paragraphs[4]
    p_a3 = doc.paragraphs[5]
    p_a4_old = doc.paragraphs[6]
    p_sec1_end = doc.paragraphs[7]
    p_sec2_end = doc.paragraphs[8]

    clear_paragraph(p_a1)
    add_author_block(p_a1, "Lagisetty Vidya Charan", is_col_break_before=False)

    clear_paragraph(p_a2)
    add_author_block(p_a2, "Kummara Nandakishore", is_col_break_before=True)

    clear_paragraph(p_a3)
    add_author_block(p_a3, "Tajuddin Mohammad Ashraf", is_col_break_before=True)

    # Move P06 (old P07) into Sec 2 (after p_sec1_end) or repurpose p_a4_old?
    # Remove p_a4_old from Sec 1 and insert Row 2 authors right before p_sec2_end
    p_a4_old._p.getparent().remove(p_a4_old._p)

    # Set Sec 2 to 2 columns for balanced Row 2 (Author 4 | Author 5)
    for cols in p_sec2_end._p.xpath(".//w:cols"):
        cols.set(qn("w:num"), "2")
        cols.set(qn("w:space"), "36pt")
    # Put Author 4 & Author 5 inside p_sec2_end (removing its stray column break first)
    clear_paragraph(p_sec2_end)
    p_sec2_end.style = doc.styles["Author"]
    add_author_block(p_sec2_end, "Shaik Sufiyan", is_col_break_before=False)
    add_author_block(p_sec2_end, "Dr. N. Gireesh", is_col_break_before=True)

    # 4. Abstract & Keywords (now indices 8 and 9 after two removals)
    p_abs = doc.paragraphs[-2]
    clear_paragraph(p_abs)
    r_al = p_abs.add_run("Abstract")
    set_run_font(r_al, size_pt=9.0, bold=True, italic=True)
    r_ad = p_abs.add_run("—")
    set_run_font(r_ad, size_pt=9.0, bold=True)
    r_at = p_abs.add_run(
        "Continuous fall monitoring for older adults demands wearable architectures that minimize both false alarms and power consumption. "
        "This work presents an edge-to-cloud smart footwear system combining four plantar Force-Sensitive Resistors and a six-axis Inertial "
        "Measurement Unit sampled at fifty hertz on an ESP32-C3 Super Mini microcontroller, paired with a six-stage hardware processing engine "
        "in Xilinx Vivado 2025.2. To eliminate sensor-mounting sensitivity and body-weight variance, raw measurements undergo power-on zero-tare "
        "subtraction and conversion into ten orientation-invariant and normalized kinematic-pressure features. A depth-five decision tree feeds a "
        "dual-path impact detector, a two-of-three causal temporal filter, and a post-impact immobility check before triggering a thirty-second "
        "offline-safe buzzer countdown and dispatching Blynk cloud alerts carrying NEO-6M satellite coordinates. Across 4,505 trials from the "
        "SisFall benchmark, the pipeline attains 98.07 percent accuracy, 96.61 percent sensitivity, and a 0.96 percent false-positive rate. "
        "Synthesized on an Artix-7 device in Q12 fixed-point arithmetic, the hardware accelerator achieves zero mismatches against 7,753 tree "
        "windows, 181-cycle latency (1.81 microseconds at 100 megahertz), and 127 milliwatts total power."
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
        "Unintentional falls cause severe fractures, loss of independence, and high healthcare costs among aging populations [6]. "
        "Wearable monitors mounted on wrists, chests, or waist belts frequently suffer from user non-compliance because individuals forget "
        "to don them or reject their visible stigma. Wrist-worn accelerometers also trigger excessive false alarms during vigorous arm swings, "
        "eating, or household chores. Integrating sensing directly into everyday footwear offers an unobtrusive alternative because shoes "
        "are worn consistently during upright ambulation and capture direct ground reaction forces alongside lower-limb kinematics [2], [3]."
    )
    add_body_p(
        doc,
        "Combining plantar Force-Sensitive Resistors (FSRs) with a six-degree-of-freedom Inertial Measurement Unit (IMU) resolves single-modality "
        "ambiguities during complex Activities of Daily Living (ADLs) [1], [3]. Pressure channels quantify weight transfer and foot unloading, "
        "while accelerometer and gyroscope axes measure impact shock and rotational tumbling. Deploying real-time multimodal inference on "
        "battery-powered wearable electronics demands compact fixed-point arithmetic, deterministic sampling, and temporal false-alarm suppression [4], [5]."
    )
    add_body_p(
        doc,
        "Auditing our baseline Python pipeline trained on the Composite Activities with Plantar Pressure and IMU (CAPPIMU) dataset [7] revealed "
        "five structural gaps blocking physical shoe deployment: (1) knee-mounted CAPPIMU gravity vectors invert on a foot sole, invalidating "
        "axis-aligned decision splits; (2) uncalibrated 10-bit Analog-to-Digital Converter (ADC) counts suffer from insole pre-load and subject "
        "weight bias; (3) polling at 19 Hz aliases transient impact spikes lasting under 100 ms; (4) single-window classifiers falsely flag high-impact ADLs; and "
        "(5) earlier evaluations lacked cross-subject real-fall benchmarks. Addressing these issues requires co-designing invariance in the feature "
        "space alongside deterministic embedded and hardware datapaths. This paper presents three primary contributions:"
    )
    add_body_p(
        doc,
        "1) An Orientation-Invariant and Normalized 10-feature pipeline (OIN-10) combining 3D Signal Vector Magnitude (SVM), Gyroscope Magnitude "
        "(GM), vector jerk, power-on zero-tare subtraction, and regional plantar load ratios, achieving 98.07% accuracy across all 4,505 SisFall trials [8]."
    )
    add_body_p(
        doc,
        "2) Complete ESP32-C3 Super Mini firmware featuring a 50 Hz hardware timer Interrupt Service Routine (ISR), causal 2-of-3 temporal filtering, "
        "dual-path hard/soft fall triggering, configurable post-impact stillness verification, active-low offline buzzer control, and Internet of Things "
        "(IoT) cloud alerting with NEO-6M Global Positioning System (GPS) links over Blynk."
    )
    add_body_p(
        doc,
        "3) A six-stage Very-Large-Scale Integration (VLSI) Register-Transfer Level (RTL) sensor engine in Verilog-2001 using Q12 fixed-point arithmetic, "
        "Block Random-Access Memory (BRAM) windowing, and clock-enable gating synthesized and verified in Xilinx Vivado 2025.2 with 1.810 µs latency."
    )

    # =========================================================================
    # SECTION II: RELATED WORK
    # =========================================================================
    add_h1(doc, "Related Work")
    add_body_p(
        doc,
        "Recent wearable gait and emergency systems explore multimodal footwear, shallow edge classifiers, and hardware acceleration. "
        "Ordieres-Meré, Grijalvo, Martín-Ávila, and Aladro [1] demonstrated continuous remote gait assessment using IoT-connected insole sensors for "
        "neurological mobility tracking. Rios, Garcia, Yuan, and Huang [2] applied plantar pressure and inertial sensing inside smart insoles for "
        "continuous human activity recognition in elderly care. Wang et al. [3] validated multimodal smart footwear fusion to quantify altered plantar "
        "load dynamics in clinical cohorts. While these studies confirm strong biomechanical sensitivity from foot-mounted sensors, they primarily rely "
        "on offline batch analytics or uninterrupted wireless streaming rather than local emergency inference."
    )
    add_body_p(
        doc,
        "For resource-constrained execution on wearable silicon, Rafee, Zishan, and Noor [4] showed that lightweight decision trees match deeper "
        "models for personalized human activity and fall recognition on low-power microcontrollers while remaining compact in memory. Tian, Mercier, "
        "and Paolini [5] introduced an ultra-low-power hardware-accelerated shallow-learning engine for elderly fall detection, demonstrating substantial "
        "energy reductions from custom fixed-point comparators over general-purpose processor loops. Maruf, Haque, Hasan, Farhan, and Islam [6] surveyed "
        "edge fall-prediction frameworks and highlighted three recurring bottlenecks: high false-positive rates during vigorous daily motion, poor generalization "
        "across older adults, and lack of post-impact verification."
    )
    add_body_p(
        doc,
        "Public multi-subject datasets anchor reproducible benchmarking. Luo, Qiu, Zhu, and Liu [7] released CAPPIMU, pairing regional plantar pressure "
        "proxies with a knee-mounted IMU across 30 participants and 21 activity classes. Sucerquia, López, and Vargas-Bonilla [8] introduced SisFall, "
        "spanning 38 young and elderly subjects across 15 fall categories and 19 ADLs. Prior designs typically evaluate either axis-locked knee classifiers "
        "[7], IMU-only waist detectors [8], or standalone microcontroller trees without hardware synthesis [4]. In contrast, our work unifies invariance-transformed "
        "OIN-10 modeling, closed-loop ESP32-C3 Wi-Fi/Blynk alerting, and a bit-accurate six-stage Vivado 2025.2 RTL accelerator."
    )

    # =========================================================================
    # SECTION III: SYSTEM ARCHITECTURE
    # =========================================================================
    add_h1(doc, "System Architecture")
    add_h2(doc, "Wearable Hardware and Blynk IoT Architecture")
    add_body_p(
        doc,
        "Fig. 1 illustrates the end-to-end wearable-to-cloud system. Four plantar FSRs arranged heel-to-toe connect to Wi-Fi-safe ADC1 channels on the "
        "ESP32-C3 Super Mini: Heel on General-Purpose Input/Output (GPIO) 3, Midfoot 1 on GPIO 0, Midfoot 2 on GPIO 2, and Toe on GPIO 1 (Table I). Sampling "
        "maintains 10-bit resolution (0–1023 counts) so threshold scaling remains identical to the offline training pipeline. A six-axis MPU6050/MPU6500 "
        "IMU interfaces over Fast-Mode Inter-Integrated Circuit (I2C) at 400 kHz on SDA GPIO 6 and SCL GPIO 7 (address 0x68), configured for ±16 g "
        "acceleration, ±2000 °/s angular rate, and a 42 Hz digital low-pass filter. A dedicated hardware timer ISR triggers deterministic acquisition at "
        "50 Hz (20,000 µs interval), supporting both Espressif Arduino Core 2.x and 3.x timer APIs without sample drift."
    )

    insert_span_figure(
        doc, FIG1_PATH,
        "End-to-end smart footwear architecture showing ESP32-C3 Super Mini 50 Hz acquisition, OIN-10 processing, offline-safe active-low buzzer alert, NEO-6M GPS parsing, and Blynk IoT cloud telemetry.",
        width_in=6.85,
    )

    add_body_p(
        doc,
        "At boot with the insole unloaded, the firmware acquires 100 consecutive ADC frames at 50 Hz (2.0 s) to measure static mechanical shoe pre-load "
        "per channel. During operation, these offsets are subtracted and clamped at zero while circular buffers of length 50 (step 25, 0.5 s hop) stream "
        "samples to the classifier. Users can select among three sensitivity profiles: Preset 1 High Sensitivity (1.0 s stillness, 16.0 m/s² shock threshold), "
        "Preset 2 Balanced Default (1.5 s stillness, 20.0 m/s²), and Preset 3 Active User (2.5 s stillness, 25.0 m/s²)."
    )
    add_body_p(
        doc,
        "For wireless telemetry and emergency notification without a cellular modem, the ESP32-C3 operates in 2.4 GHz Wi-Fi station mode with transmit power "
        "capped at 8.5 dBm (WIFI_POWER_8_5dBm) to preserve RF stability on the Super Mini ceramic antenna. Non-blocking Blynk.config() and a 1,000 ms "
        "BlynkTimer update virtual pins V0–V3 (Toe to Heel tare-subtracted FSRs), V4 (G-force), V5 (finite-state status), and V6 (Google Maps link). A NEO-6M "
        "GPS receiver streams National Marine Electronics Association (NMEA) sentences over Universal Asynchronous Receiver-Transmitter (UART) 1 at 9600 baud "
        "(RX GPIO 20, TX GPIO 21) into TinyGPS++ inside loop() without stalling the 50 Hz timer. Confirmed falls trigger Blynk.logEvent(\"fall_alert\", ...) "
        "under a 15 s cooldown, while V7 cancels active alarms or toggles the active-low GPIO 4 buzzer (LOW = ON, HIGH = OFF). Local detection and the "
        "30 s countdown buzzer remain fully operational even when Wi-Fi is unreachable."
    )

    add_ieee_table(
        doc,
        "ESP32-C3 Super Mini Hardware and Blynk IoT Pinout",
        ["Subsystem / Signal", "Pin / Interface", "Configuration & Blynk Role"],
        [
            ["Plantar FSR Array (×4)", "ADC1: 1, 2, 0, 3", "10-bit (0–1023); Toe–Heel → V0–V3"],
            ["MPU6050 / MPU6500 IMU", "I2C: SDA 6, SCL 7", "400 kHz, 0x68, ±16 g / ±2000°/s → V4"],
            ["NEO-6M GNSS Module", "UART1: RX 20, TX 21", "9600 baud NMEA → Maps URL (V6)"],
            ["Active-Low Buzzer", "GPIO 4 (Digital)", "LOW = ON, 30 s countdown; V7 toggle"],
            ["Blynk Wi-Fi Telemetry", "STA (8.5 dBm cap)", "1 Hz V5 status, fall_alert push event"],
        ],
        [1.18, 0.92, 1.27],
    )

    add_h2(doc, "Six-Stage Q12 VLSI/RTL Architecture")
    add_body_p(
        doc,
        "To assess dedicated silicon acceleration, the entire signal-processing chain was designed in synthesizable Verilog-2001 (smart_insole_rtl_top.v) "
        "using signed 32-bit Q12 fixed-point arithmetic (scale 4096, parameterized for Q16) with synchronous active-low reset rst_n, clock-enable gating en, "
        "and valid_in/valid_out handshaking. Between 50 Hz sample ticks, operand isolation and gated registers freeze datapath toggling. Fig. 2 depicts the "
        "six sequential stages mapped to Xilinx Artix-7 (xc7a35tcpg236-1):"
    )
    add_body_p(
        doc,
        "1) moving_avg_filter.v: Ten independent ma_channel instances execute parameterized power-of-2 moving averages (default 4-tap, arithmetic right shift "
        "by 2 bits), consuming 1,161 Look-Up Tables (LUTs) and 1,955 Flip-Flops (FFs) with zero Digital Signal Processing (DSP) blocks and 1-cycle latency. "
        "First-sample preload fills the delay line at startup to prevent initial step attenuation."
    )
    add_body_p(
        doc,
        "2) fixed_window_processor.v: A synchronous dual-port BRAM circular ring buffer (WINDOW_SIZE = 50, STEP_SIZE = 25) packs ten 32-bit channels into "
        "320-bit words across four RAMB36E1 and one RAMB18E1 tiles (178 LUTs, 34 FFs). Storing sample windows in embedded block memory eliminates "
        "approximately 16,000 distributed registers and emits chronological 50-cycle bursts at 50% overlap (52-cycle total stage latency)."
    )
    add_body_p(
        doc,
        "3) feature_extractor.v: Computes squared magnitudes via pipelined 25×25 multipliers (consuming all 17 DSP48E1 slices in the design), followed by "
        "two 26-stage restoring integer square-root units (pipelined_isqrt, initiation interval II = 1, 1,145 LUTs / 1,654 FFs for SVM and 1,001 LUTs / 1,628 FFs "
        "for GM), a 13-stage heel divider (pipelined_heel_div, 738 LUTs / 644 FFs), shift-add jerk scaling (×50), shifted-mean exact variance via 17×17 partial "
        "products, and four time-multiplexed 64-cycle final dividers (4,575 LUTs, 6,885 FFs, 125-cycle stage latency)."
    )
    add_body_p(
        doc,
        "4) multimodal_feature_fusion.v: Synchronizes the seven IMU metrics and three pressure metrics onto a 320-bit OIN-10 feature bus in 1 cycle (356 LUTs, "
        "288 FFs), computing cross-multiplied unloading (P_last × 100 < P_base × 35) and soft-fall collapse flags."
    )
    add_body_p(
        doc,
        "5) decision_tree_engine.v & 6) temporal_verifier.v: Stage 5 executes the quantized OIN-10 decision tree using pure signed <= comparators in 1 cycle "
        "(2 LUTs, 2 FFs, 0 DSPs). Stage 6 implements the 2-of-3 causal shift register, dual-path trigger logic, and five-state post-impact stillness machine "
        "(82 LUTs, 14 FFs, 1 cycle)."
    )

    insert_span_figure(
        doc, FIG2_PATH,
        "Six-stage low-power Q12 VLSI/RTL processing engine (smart_insole_rtl_top) showing module hierarchy, Artix-7 resource footprint, deterministic cycle latencies, and switching-activity-verified power.",
        width_in=6.85,
    )

    # =========================================================================
    # SECTION IV: ALGORITHM AND FIXED-POINT QUANTIZATION
    # =========================================================================
    add_h1(doc, "Algorithm and Fixed-Point Quantization")
    add_h2(doc, "Orientation-Invariant Kinematic and Pressure Features")
    add_body_p(
        doc,
        "Because CAPPIMU places the IMU on the right knee (resting gravity Ay ≈ −9.6 m/s²) while footwear mounts the IMU on the shoe sole (gravity "
        "distributed across all three axes), axis-specific splits misclassify static postures. For each sample k in a 50-sample window (1.0 s at 50 Hz), "
        "3D acceleration (Ax, Ay, Az in m/s²) and angular velocity (Gx, Gy, Gz in rad/s) are collapsed into rotationally invariant vector norms:"
    )
    add_equation(
        doc,
        [
            ("SVM", False, ""), ("k", True, "sub"), (" = √(", False, ""),
            ("A", True, ""), ("x", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("A", True, ""), ("y", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("A", True, ""), ("z", True, "sub"), ("2", False, "sup"),
            ("),   GM", False, ""), ("k", True, "sub"), (" = √(", False, ""),
            ("G", True, ""), ("x", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("G", True, ""), ("y", True, "sub"), ("2", False, "sup"),
            ("+", False, ""), ("G", True, ""), ("z", True, "sub"), ("2", False, "sup"),
            (")", False, ""),
        ],
        "1",
    )
    add_body_p(
        doc,
        "Equation (1) guarantees resting magnitude near 9.81 m/s² regardless of insole tilt. Dynamic shock slope is captured by vector jerk across "
        "Δt = 0.02 s, eliminating division via constant scaling by 50 in RTL:"
    )
    add_equation(
        doc,
        [
            ("J", True, ""), ("k", True, "sub"), (" = |SVM", False, ""), ("k", True, "sub"),
            (" − SVM", False, ""), ("k−1", True, "sub"), ("| / Δ", False, ""), ("t", True, ""),
            (" = 50·|SVM", False, ""), ("k", True, "sub"), (" − SVM", False, ""), ("k−1", True, "sub"), ("|", False, ""),
        ],
        "2",
    )
    add_body_p(
        doc,
        "At power-on while the shoe is unloaded, 100 ADC samples per channel calibrate residual mechanical pre-load offsets FSR_tare,i_0. Subsequent "
        "pressure samples are tare-subtracted (clamped ≥ 0), summed into total load P_total, normalized by quiet-standing baseline P_base (default 1000.0 "
        "counts), and expressed as regional heel fraction R_heel:"
    )
    add_equation(
        doc,
        [
            ("P", True, ""), ("tot", True, "sub"), (" = Σ", False, ""), ("i", True, "sub"), ("FSR", False, ""), ("i", True, "sub"),
            (",  P", False, ""), ("norm", True, "sub"), (" = P", True, ""), ("tot", True, "sub"), ("/P", False, ""), ("base", True, "sub"),
            (",  R", False, ""), ("heel", True, "sub"), (" = FSR", False, ""), ("h", True, "sub"), ("/P", True, ""), ("tot", True, "sub"),
        ],
        "3",
    )
    add_body_p(
        doc,
        "Aggregating (1)–(3) over W = 50 samples yields the OIN-10 vector: SVM_max, SVM_min, SVM_range, SVM_std, GM_max, GM_range, Jerk_max, "
        "P_total_min_ratio, P_drop_range, and Heel_ratio_mean."
    )

    add_h2(doc, "Q12 Fixed-Point Arithmetic and Temporal Verification")
    add_body_p(
        doc,
        "Every feature x and tree split threshold τ is quantized to Q12 (scale S = 2^12 = 4096) as x_q = round(x · S), preserving single 32-bit signed "
        "range even at Jerk_max = 10,784.65 m/s³. To avoid catastrophic cancellation when computing standard deviation σ_SVM around gravity in one "
        "streaming pass, each sample is shifted by the window's initial magnitude d_k = SVM_k − SVM_0, guaranteeing non-negative variance:"
    )
    add_equation(
        doc,
        [
            ("σ", True, ""), ("SVM", False, "sub"), ("2", False, "sup"),
            (" = [ ", False, ""), ("W", True, ""), (" · Σ ", False, ""), ("d", True, ""), ("k", True, "sub"), ("2", False, "sup"),
            (" − (Σ ", False, ""), ("d", True, ""), ("k", True, "sub"), (" )", False, ""), ("2", False, "sup"),
            (" ] / ", False, ""), ("W", True, ""), ("2", False, "sup"),
        ],
        "4",
    )
    add_body_p(
        doc,
        "The OIN-10 decision tree outputs raw_pred[n] ∈ {0, 1} every 0.5 s (25-sample step). Stage 6 filters transient spikes via a causal 2-of-3 window "
        "rule and triggers the state machine through either high-shock impacts (Shock) or soft/damped collapses (SoftDrop):"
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
        "In (5), shock gate S holds when SVM_max > 20.0 m/s² or Jerk_max > 200 m/s³ (Preset 2 Balanced; configurable to 16.0 or 25.0 m/s²), and soft-drop "
        "gate F holds when SVM_max > 14.0 m/s², P_total_min_ratio < 0.20, and P_drop_range > 0.40. After a 1.0 s mechanical settling interval (2 windows), the "
        "five-state stillness finite state machine (MONITORING, IMPACT_WAIT, STILLNESS_CHECK, ALERT_COUNTDOWN, ALARM_DISPATCHED) requires 1.5 s (3 windows) "
        "of low acceleration dispersion (SVM_std < 1.2 m/s²), minimal rotation (GM_max < 1.0 rad/s), and sustained plantar unloading (P_last < 0.35 P_base) "
        "before starting the 30 s countdown buzzer and Blynk cloud alert."
    )
    add_body_p(
        doc,
        "Selecting uniform bit precision involves trading integer bit-width against classification fidelity across extreme sensor excursions. "
        "Table II summarizes our word-length sweep across all 110,949 CAPPIMU windows. Although FSR1_heel_proxy_range reaches 235,653 in block 15 mopping, "
        "Q12 fits inside 31 signed bits (fitting standard int32 datapaths) with only 2 training-set mismatches (0.0018%) and zero validation or test "
        "discrepancies, whereas Q14 and Q16 exceed single-word 32-bit uniform scaling."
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
        footnote="Q12 fits inside 31 signed bits of a uniform int32 word without overflowing.",
    )

    # =========================================================================
    # SECTION V: EXPERIMENTAL RESULTS AND HARDWARE EVALUATION
    # =========================================================================
    add_h1(doc, "Experimental Results and Hardware Evaluation")
    add_h2(doc, "CAPPIMU and SisFall Benchmark Evaluation")
    add_body_p(
        doc,
        "On CAPPIMU (110,949 windows across 30 participant-wise split subjects), the reference Balanced-12 tree (depth 6, 81 nodes, 41 leaves, threshold "
        "0.8733) suffered 2.45% validation False Positive Rate (FPR) during vigorous ADLs such as sweeping and ironing. Adding causal 2-of-3 temporal "
        "confirmation cut validation FPR to 0.60% (75.6% reduction) and 0.56% with ironing weighting (77.0% reduction), as reported in Table III. "
        "Retraining with orientation-invariant OIN-10 features (depth 5) on 7,753 raw windows from Subject 8 (370 fall, 7,383 ADL across 21 classes) "
        "raised 5-fold cross-validated recall from 83.51% (raw) to 89.19% with 2-of-3 filtering while dropping single-window false triggers by 7.6%."
    )

    add_ieee_table(
        doc,
        "CAPPIMU and Subject-8 Orientation-Invariant Model Comparison",
        ["Model / Pipeline Stage", "Dataset Scope", "Recall (%)", "Prec. (%)", "FPR (%)"],
        [
            ["Balanced-12 Raw (Depth 6, Thresh 0.8733)", "CAPPIMU Val (14,681)", "65.53", "55.21", "2.45"],
            ["Balanced-12 + 2-of-3 Temporal Filter", "CAPPIMU Val (14,681)", "59.66", "82.13", "0.60"],
            ["Ironing-Weighted + 2-of-3 Filter", "CAPPIMU Val (14,681)", "58.89", "82.83", "0.56"],
            ["OIN-10 Tree Raw (Depth 5, 5-Fold CV)", "Subject 8 Raw (7,753)", "83.51", "19.88", "16.86"],
            ["OIN-10 Tree + 2-of-3 Filter", "Subject 8 Raw (7,753)", "89.19", "22.30", "15.58"],
        ],
        [1.42, 0.90, 0.35, 0.35, 0.35],
    )

    add_body_p(
        doc,
        "To evaluate cross-subject generalization without pressure proxies, the kinematic confirmation cascade (200 Hz downsampled to 50 Hz, "
        "SVM_max > 22.0 m/s², SVM_min < 6.8 m/s², GM_max > 1.20 rad/s, 1.5 s stillness, and tilt shift > 40°) was tested on all 4,505 raw trials of "
        "SisFall (38 participants: 23 young adults SA01–SA23, 15 elderly SE01–SE15, 15 fall categories F01–F15, and 19 ADLs D01–D19). Table IV and Fig. 3 "
        "present the trial-level results: 98.07% overall accuracy, 96.61% fall recall (1,737 / 1,798), 99.04% ADL specificity (2,681 / 2,707), 98.53% "
        "precision, 97.56% F1-score, and 0.96% FPR (only 26 false alarms across 2,707 dynamic ADL trials)."
    )

    insert_col_figure(
        doc, FIG3_PATH,
        "SisFall trial-level evaluation across 4,505 recordings: (a) sensitivity across F01–F15 fall classes highlighting softer falls (F11, F13); (b) cohort accuracy across young (SA) and elderly (SE) subjects.",
        width_in=3.32,
    )

    add_body_p(
        doc,
        "Examining per-category error modes in Fig. 3(a), high-impact forward and lateral falls (F04, F05, and F08) reached 99.17% recall (119 / 120 trials "
        "each), whereas lower-acceleration collapses ending upright or seated—such as fainting backward while trying to sit (F13, 90.00%, 108 / 120), "
        "attempting to sit (F11, 92.50%), and damped slumps onto furniture (F07 and F10, 95.8%)—constituted most of the 61 missed events. Across ADLs, "
        "13 of 19 classes attained 100.0% specificity, while jumping or brisk chair-drop transitions (D14 at 93.16% and D13 at 96.67%) accounted for 17 of "
        "the 26 false alarms. Elderly trials (SE01–SE15, ages 60–75 years) retained 97.12% accuracy (945 / 973), confirming invariance across gait speeds."
    )

    add_ieee_table(
        doc,
        "Empirical SisFall Benchmark Performance (4,505 Trials, 38 Subjects)",
        ["Evaluation Cohort / Metric", "Trials", "Accuracy / Score", "TP / FP / FN / TN"],
        [
            ["All Trials (15 Falls + 19 ADLs)", "4,505", "98.07% (F1: 97.56%)", "1,737 / 26 / 61 / 2,681"],
            ["Elderly Adults (SE01–SE15, 60–75 yr)", "973", "97.12% (945 / 973)", "Subgroup Exact Match"],
            ["Young Adults (SA01–SA23, 19–30 yr)", "3,532", "98.33% (3,473 / 3,532)", "Subgroup Exact Match"],
            ["Fall Sensitivity / ADL Specificity", "1,798 / 2,707", "96.61% / 99.04%", "FPR: 0.96% | Prec: 98.53%"],
        ],
        [1.45, 0.45, 0.72, 0.75],
    )

    add_h2(doc, "Vivado 2025.2 RTL Verification and Hardware Metrics")
    add_body_p(
        doc,
        "The six-stage RTL engine was simulated in Vivado 2025.2 xsim and synthesized, placed, and routed out-of-context (OOC) on Artix-7 "
        "xc7a35tcpg236-1 at 100.000 MHz (10.000 ns period), with a Switching Activity Interchange Format (SAIF) dump recorded during simulation for "
        "report_power (5,845 of 24,262 routed nets matched). Phase 1 verified all 7,753 Q12 Decision Tree windows against dt_golden_vectors.hex with "
        "0 mismatches; Phase 2 streamed 875 real CAPPIMU samples (walking, high-impact running, a fall, and post-fall stillness) across 34 overlapping "
        "windows with 0 mismatches, rejecting running ADLs, asserting all 6 expected emergency windows, and clearing cleanly via alarm_cancel."
    )
    add_body_p(
        doc,
        "Registering intermediate multiplier products inside feature_extractor.v and time-sharing the four 64-cycle window normalizers reduced DSP48E1 "
        "usage from an unpipelined 37 slices down to 17 slices (18.89%) while eliminating a −8.294 ns setup violation to close timing at Worst Negative Slack "
        "(WNS) +0.103 ns, Total Negative Slack (TNS) 0.000 ns, Worst Hold Slack (WHS) +0.046 ns (0 / 29,056 failing endpoints), and maximum frequency "
        "Fmax = 101.04 MHz. Under SAIF activity at 25.6 °C junction temperature, total on-chip power is 127 mW, split into 69 mW device static power and "
        "58 mW dynamic power (Clocks 18 mW, DSPs 15 mW, Slice Logic 9 mW, Signals 8 mW, BRAM 7 mW, and I/O 0 mW under OOC bounds). Tables V and VI detail "
        "the summary evaluation and hierarchical Artix-7 module utilization."
    )

    add_ieee_table(
        doc,
        "Vivado 2025.2 Routed Hardware Evaluation (Artix-7 xc7a35tcpg236-1)",
        ["Hardware Metric", "Observed Value", "Available / Margin", "Report / Notes"],
        [
            ["Slice LUTs (Logic)", "6,353", "20,800 (30.54%)", "Utilization Report"],
            ["Slice Registers (FFs)", "9,277", "41,600 (22.30%)", "0 Latches; Top + 6 Stages"],
            ["DSP48E1 Blocks", "17", "90 (18.89%)", "Stage 3 extractors only"],
            ["Block RAM Tiles", "4.5", "50 (9.00%)", "4 RAMB36E1 + 1 RAMB18E1"],
            ["Decision Tree Engine", "2 LUT / 2 FF", "0 DSPs (1 cycle)", "Stage 5 Q12 comparators"],
            ["Timing (100 MHz Target)", "WNS +0.103 ns", "Fmax = 101.04 MHz", "TNS 0.000 ns; WHS +0.046 ns"],
            ["Window Latency", "181 cycles", "1.810 µs @ 100 MHz", "3.620 µs @ 50 MHz (0.0181%)"],
            ["Total / Dyn / Stat Power", "127 mW total", "58 mW Dyn / 69 mW Stat", "SAIF OOC (I/O 0 mW); 25.6 °C"],
        ],
        [1.04, 0.64, 0.80, 0.89],
        footnote="Zero failing timing paths across 29,056 endpoints. Physical FPGA board validation is excluded.",
    )

    add_ieee_table(
        doc,
        "Hierarchical Artix-7 Resource Distribution Across RTL Stages",
        ["Hierarchy Stage / Sub-Module", "LUTs", "Flip-Flops", "BRAM / DSP"],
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
        [1.62, 0.48, 0.56, 0.71],
        footnote="Stage 3 sub-blocks sum slightly above total LUTs (6,353) before Vivado cross-hierarchy LUT combining.",
    )

    add_h2(doc, "Physical Smart-Shoe Prototype Validation")
    add_body_p(
        doc,
        "Comparing embedded software and custom hardware execution highlights complementary efficiency across wearable tiers. On dual-core ESP32 "
        "microcontrollers, single-window decision tree inference completes in under 15 µs (0.003% CPU utilization), whereas single-core ESP32-C3 "
        "execution remains below 50 µs while concurrently servicing 2.4 GHz Wi-Fi telemetry and UART NMEA GPS decoding. In contrast, the Artix-7 RTL "
        "accelerator executes the full six-stage chain—10-channel MA filtering, BRAM window framing, pipelined square-root and division extraction, OIN-10 "
        "fusion, classification, and causal confirmation—in 181 clock cycles (1.810 µs at 100 MHz, corresponding to 0.0091% of the 20 ms sampling period)."
    )
    add_body_p(
        doc,
        "Moreover, live insole FSR signals directly compensate for the primary limitation observed in IMU-only SisFall testing: slow or seated "
        "collapses (such as F13 at 90.00% recall). By requiring sustained plantar unloading (P_last < 0.35 P_base) in Stage 6, pressure channels validate "
        "body-weight shift onto furniture or the floor without elevating kinetic false alarms during walking or stair climbing. Keeping the active-low GPIO 4 "
        "countdown buzzer decoupled from Wi-Fi availability preserves immediate audio notification during wireless outages, while capping ESP32-C3 transmit "
        "power at 8.5 dBm and offloading 1 Hz dashboard updates onto V0–V7 prevents radio brownouts on portable battery supplies. Table VII summarizes the "
        "structured bench and volunteer protocol defined to log physical shoe-insole metrics upon completion of supervised mat trials."
    )
    add_body_p(
        doc,
        "From an architectural deployment standpoint, two operational boundaries frame current findings. First, because static Artix-7 power (69 mW) "
        "reflects general-purpose FPGA fabric rather than custom silicon leakage, transitioning the verified Q12 RTL netlist to a standard-cell ASIC "
        "with fine-grained clock gating between 20 ms sensor ticks offers further battery extension for multi-week continuous footwear operation. Second, "
        "threshold presets (16.0, 20.0, and 25.0 m/s²) allow clinicians to tune sensitivity versus false-alarm tolerance across sedentary elderly users and "
        "ambulatory adults without retraining tree leaves."
    )

    add_ieee_table(
        doc,
        "Physical ESP32-C3 + Blynk IoT Prototype Validation Protocol",
        ["Test Protocol Scenario", "Evaluation Target", "Measured Result"],
        [
            ["Power-On Zero-Tare & Standing Baseline", "ADC pre-load removal, 50 Hz jitter", "[TO BE FILLED AFTER LIVE TRIALS]"],
            ["Aggressive ADLs (Walk, Jog, Stairs, Stomp)", "False-alarm suppression via stillness", "[TO BE FILLED AFTER LIVE TRIALS]"],
            ["Controlled Mat Falls (Forward/Side/Soft)", "Sensitivity + active-low GPIO 4 buzzer", "[TO BE FILLED AFTER LIVE TRIALS]"],
            ["Blynk IoT + NEO-6M GPS Alert Dispatch", "V0–V7 update & fall_alert latency", "[TO BE FILLED AFTER LIVE TRIALS]"],
        ],
        [1.35, 1.02, 1.00],
    )

    # =========================================================================
    # SECTION VI: CONCLUSION AND FUTURE WORK
    # =========================================================================
    add_h1(doc, "Conclusion and Future Work")
    add_body_p(
        doc,
        "This paper presented a unified multimodal fall-detection architecture spanning orientation-invariant machine learning, low-power ESP32-C3 "
        "Super Mini IoT firmware, and a six-stage Q12 Verilog RTL accelerator. Replacing knee-aligned CAPPIMU axis splits with OIN-10 vector norms, "
        "power-on zero-tare pressure normalization, dual-path triggering, and post-impact stillness verification achieved 98.07% overall accuracy, "
        "96.61% fall sensitivity, 99.04% ADL specificity, and 0.96% FPR across 4,505 SisFall trials. Hardware synthesis and SAIF-annotated implementation "
        "on Xilinx Artix-7 closed 100 MHz timing with +0.103 ns slack, 181-cycle (1.810 µs) window latency, 127 mW total power, and zero mismatches "
        "against 7,753 golden Decision Tree vectors and 875 end-to-end stream samples."
    )
    add_body_p(
        doc,
        "Future work will record supervised human-insole evaluation trials under Table VII, explore a Serial Peripheral Interface (SPI) coupling bridge "
        "between a custom Application-Specific Integrated Circuit (ASIC) or Field-Programmable Gate Array (FPGA) co-processor and wireless System-on-Chip "
        "(SoC), and add adaptive standing-baseline recalibration across extended daily wear."
    )

    # =========================================================================
    # ACKNOWLEDGMENT & REFERENCES (Heading 5)
    # =========================================================================
    add_h5(doc, "Acknowledgment")
    add_body_p(
        doc,
        "The authors thank the Department of Electronics and Communication Engineering, Mohan Babu University, Tirupati, for laboratory resources "
        "and guidance throughout hardware prototyping and RTL verification."
    )

    add_h5(doc, "References")
    refs = [
        'J. Ordieres-Meré, M. Grijalvo, G. Martín-Ávila, and Y. Aladro, "Remote gait monitoring system to facilitate assessment of people with multiple sclerosis," IEEE Internet Things J., vol. 12, no. 24, pp. 54348–54367, Dec. 2025.',
        'E. Rios, A. Garcia, F. Yuan, and X. Huang, "Smart insole human activity recognition for continuous monitoring in elderly care," arXiv preprint arXiv:2609.19359, 2026.',
        'X. Wang, A. Xie, J. Zhang, J. Huang, X. Geng, W. Zhao, J. Yin, X. Ma, and W.-M. Chen, "Multi-modal sensor fusion in smart footwear to capture altered gait dynamics in patients with diabetic peripheral neuropathy: System validation and clinical applications," Gait Posture, vol. 128, Art. no. 110196, 2026.',
        'A. N. M. Rafee, M. A. O. Zishan, and J. Noor, "Decision tree-based real-time personalized human activity recognition and fall detection utilizing cost effective highly resource-constrained microcontrollers," J. Syst. Archit., vol. 176, Art. no. 103796, 2026.',
        'J. Tian, P. Mercier, and C. Paolini, "Ultra low-power, wearable, accelerated shallow-learning fall detection for elderly at-risk persons," Smart Health, vol. 33, Art. no. 100498, 2024.',
        'M. Maruf, M. M. Haque, M. M. Hasan, M. Farhan, and A. Islam, "State-of-the-art review on fall prediction among older adults: Exploring edge devices as a promising approach for the future," Meas.: Sensors, vol. 39, Art. no. 101878, 2025.',
        'B. Luo, Q. Qiu, T. Zhu, and Z. Liu, "CAPPIMU: A composite activities dataset for human activity recognition utilizing plantar pressure and IMU sensors," in Intelligent Information Processing XII, Cham, Switzerland: Springer, 2024, pp. 87–100.',
        'A. Sucerquia, J. D. López, and J. F. Vargas-Bonilla, "SisFall: A fall and movement dataset," Sensors, vol. 17, no. 1, Art. no. 198, Jan. 2017.',
    ]
    for ref in refs:
        add_ref(doc, ref)

    doc.save(str(OUT_PATH))
    print(f"Saved -> {OUT_PATH}")


if __name__ == "__main__":
    build()
