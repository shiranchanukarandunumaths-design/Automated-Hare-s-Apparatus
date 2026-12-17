from pathlib import Path
import sys

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent
DOCS_DIR = BASE_DIR / "docs"
FIG_DIR = DOCS_DIR / "figures"
sys.path.insert(0, str(BASE_DIR))
import hare_excel


NAVY = RGBColor(15, 23, 42)      # #0F172A
BLUE = RGBColor(30, 58, 138)     # #1E3A8A
SKY = RGBColor(2, 132, 199)      # #0284C7
SLATE = RGBColor(71, 85, 105)    # #475569
BODY = RGBColor(30, 41, 59)      # #1E293B
GREEN = RGBColor(21, 128, 61)
AMBER = RGBColor(180, 83, 9)


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=120, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for name, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_page_number(run):
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "separate")
    fldChar3 = OxmlElement("w:fldChar")
    fldChar3.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def init_doc(header_text):
    doc = docx.Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.75)
        sec.bottom_margin = Inches(0.75)
        sec.left_margin = Inches(0.8)
        sec.right_margin = Inches(0.8)

        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hdr.add_run(header_text)
        r.font.name = "Calibri"
        r.font.size = Pt(8.5)
        r.font.color.rgb = SLATE

        ftr = sec.footer.paragraphs[0]
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = ftr.add_run("Automated Hare's Apparatus DAQ Practical  |  Page ")
        r1.font.name = "Calibri"
        r1.font.size = Pt(8.5)
        r1.font.color.rgb = SLATE
        r_pg = ftr.add_run()
        r_pg.font.name = "Calibri"
        r_pg.font.size = Pt(8.5)
        r_pg.font.color.rgb = SLATE
        add_page_number(r_pg)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = BODY
    return doc


def add_banner(doc, title, subtitle):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Inches(6.9)
    set_cell_shading(cell, "0F172A")
    set_cell_margins(cell, top=180, bottom=180, left=220, right=220)

    p1 = cell.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_after = Pt(4)
    r1 = p1.add_run(title)
    r1.font.name = "Calibri"
    r1.font.size = Pt(15)
    r1.font.bold = True
    r1.font.color.rgb = RGBColor(255, 255, 255)

    p2 = cell.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(0)
    r2 = p2.add_run(subtitle)
    r2.font.name = "Calibri"
    r2.font.size = Pt(10)
    r2.font.color.rgb = RGBColor(186, 230, 253)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = BLUE

    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "1E3A8A")
    pBdr.append(bottom)
    pPr.append(pBdr)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11.2)
    r.font.bold = True
    r.font.color.rgb = NAVY
    return p


def add_p(doc, text, bold_prefix=None, space_after=5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.color.rgb = NAVY
    r = p.add_run(text)
    r.font.color.rgb = BODY
    return p


def add_bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.12
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.color.rgb = NAVY
    p.add_run(text)
    return p


def add_callout(doc, title, lines, fill_hex="EFF6FF", accent_hex="1D4ED8"):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Inches(6.9)
    set_cell_shading(cell, fill_hex)
    set_cell_margins(cell, top=100, bottom=100, left=160, right=140)

    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "24")
    left.set(qn("w:color"), accent_hex)
    tcBorders.append(left)
    tcPr.append(tcBorders)

    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_after = Pt(3)
    rt = p0.add_run(title)
    rt.bold = True
    rt.font.size = Pt(10.5)
    rt.font.color.rgb = BLUE

    for ln in lines:
        pl = cell.add_paragraph()
        pl.paragraph_format.space_after = Pt(2)
        rl = pl.add_run(ln)
        rl.font.size = Pt(10)
        rl.font.color.rgb = NAVY

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(3)


def add_styled_table(doc, headers, rows, col_widths=None, center_cols=None):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    center_cols = set(center_cols or [])

    for ci, h in enumerate(headers):
        cell = tbl.cell(0, ci)
        if col_widths:
            cell.width = Inches(col_widths[ci])
        set_cell_shading(cell, "1E3A8A")
        set_cell_margins(cell, top=70, bottom=70, left=80, right=80)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(9.2)
        r.font.color.rgb = RGBColor(255, 255, 255)

    for ri, row in enumerate(rows, start=1):
        bg = "F8FAFC" if ri % 2 == 0 else "FFFFFF"
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            if col_widths:
                cell.width = Inches(col_widths[ci])
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(val))
            r.font.size = Pt(9.0)
            r.font.color.rgb = BODY

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure(doc, img_path, caption, width_in=6.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(img_path), width=Inches(width_in))

    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.paragraph_format.space_after = Pt(6)
    rc = pc.add_run(caption)
    rc.italic = True
    rc.font.size = Pt(9)
    rc.font.color.rgb = SLATE


def build_scientific_report(d):
    doc = init_doc("PH 3039 Data Acquisition Lab — Scientific Report")
    add_banner(
        doc,
        "AUTOMATED HARE'S APPARATUS FOR RELATIVE DENSITY MEASUREMENT",
        "Non-Contact RC Capacitive Sensing & Arduino Uno Comparator DAQ  |  PH 3039 Data Acquisition Lab",
    )

    add_styled_table(
        doc,
        ["Field", "Details"],
        [
            ["Experiment Title", "Automated Hare's Apparatus (Water vs. CuSO4 Aqueous Solution)"],
            ["DAQ Hardware", "Arduino Uno (ATmega328P @ 16 MHz), External Copper-Strip Capacitive Sensors, Rc = 220 kOhm"],
            ["Software Stack", "AVR Timer1 Input Capture / PCINT0 Firmware + Python 3.15 Localhost DAQ + Excel Analysis"],
            ["Report Date", "December 16, 2026"],
        ],
        col_widths=[1.8, 5.1],
    )

    add_h1(doc, "Abstract")
    add_p(
        doc,
        "This report presents the design, electronic interfacing, firmware implementation, calibration methodology, "
        "and experimental validation of an automated Hare's apparatus for measuring the relative density and absolute "
        "density of copper(II) sulfate (CuSO4) aqueous solution against water. Traditional manual Hare's apparatus "
        "measurements suffer from parallax error and lack synchronized tracking of beaker surface drops during suction. "
        "Here, non-contact capacitive sensors are built from opposing copper foil strips affixed along two 80 cm x 5 mm "
        "vertical glass/plastic tubes and side-by-side copper strips on two identical supply beakers. Liquid rise increases "
        "the effective permittivity (epsilon_air ~ 1 to epsilon_water ~ 80), increasing RC charge time measured by the "
        "ATmega328P hardware comparator and 16 MHz Timer1 (62.5 ns/tick). Averaging across a 100 ms window rejects both "
        "50 Hz and 60 Hz mains pickup. Live hardware bench testing on COM4/COM7 with Rc = 220 kOhm verified a stable "
        "dry-to-wet swing from 605.8 ticks (37.86 us, ~248.3 pF) to 5,768.4 ticks (360.52 us, ~2,364 pF). A full 4-sensor "
        "reference validation dataset achieves R^2 = 0.999984 linearity between beaker-corrected column heights H_w and H_l, "
        "yielding relative density m = 1.1848 +/- 0.0016 and rho_CuSO4 = 1.1824 +/- 0.0016 g/cm^3."
    )

    add_h1(doc, "1. Introduction & Physical Theory")
    add_h2(doc, "1.1 Hydrostatic Equilibrium With Beaker-Level Correction")
    add_p(
        doc,
        "Hare's apparatus balances two vertical liquid columns—water (known density rho_w) and CuSO4 solution (unknown "
        "density rho_l)—against a common reduced air pressure P_top < P_atm inside an inverted T-tube connected to a syringe. "
        "At equilibrium, atmospheric pressure acts equally on both beaker free surfaces:"
    )
    add_callout(
        doc,
        "Governing Hydrostatic & Geometric Equations",
        [
            "Pressure Balance:   P_atm - P_top = rho_w * g * H_w = rho_l * g * H_l",
            "True Water Column Height:   H_w = (y_0 + h_w(t)) - h_w(b)",
            "True CuSO4 Column Height:   H_l = (y_0 + h_l(t)) - h_l(b)",
            "Linear Regression Form:   H_w = (rho_l / rho_w) * H_l   =>   Slope m = rho_l / rho_w,   rho_l = m * rho_w",
        ],
    )
    add_p(
        doc,
        "Here y_0 is the fixed vertical distance from the beaker inner bottom (0 cm beaker datum) up to the horizontal "
        "tube zero-height calibration mark, h_w(t) and h_l(t) are the heights inside the tubes above the tube zero mark, "
        "and h_w(b) and h_l(b) are the current liquid heights inside each beaker. Measuring h_w(b) and h_l(b) explicitly "
        "compensates for unequal beaker level drops when H_w > H_l."
    )

    add_h2(doc, "1.2 Non-Contact Capacitive RC Comparator Physics")
    add_p(
        doc,
        "Because the copper electrodes remain outside the insulating tube and beaker walls, liquid height h increases "
        "capacitance linearly: C(h) = C_0 + k*h. Because CuSO4 solution is ionic, it acts as a conductive inner core in "
        "series with the wall dielectric, creating a slightly steeper slope k_l than tap water k_w. Independent calibration "
        "of each tube and beaker sensor removes this bias completely."
    )
    add_p(
        doc,
        "Charging C through resistor R_c from 0 V toward Vcc until crossing threshold V_ref = alpha * Vcc gives a "
        "ratiometric time t_cross independent of USB supply voltage fluctuations:"
    )
    add_callout(
        doc,
        "RC Charging Equations (16 MHz Timer1, 1 tick = 0.0625 us)",
        [
            "General Crossing Time:   t = R_c * C * ln(1 / (1 - alpha))",
            "Internal Comparator (alpha = 0.50, V_ref = 2.50 V):   t = R_c * C * ln(2) = 0.69315 * R_c * C",
            "External LM339 (alpha = 2/3, V_ref = 3.33 V):          t = R_c * C * ln(3) = 1.09861 * R_c * C",
        ],
        fill_hex="FEFCE8",
        accent_hex="B45309",
    )

    add_figure(
        doc,
        FIG_DIR / "fig3_circuit_and_apparatus.png",
        "Figure 1: (A) Physical geometry of Hare's apparatus showing y_0, h_w(t), h_l(t), h_w(b), and h_l(b); "
        "(B) Dual-tube internal comparator and 4-sensor external comparator DAQ architectures.",
        width_in=6.7,
    )

    add_h1(doc, "2. Apparatus & Electronic DAQ Architecture")
    add_bullet(doc, "Two 80.0 cm x 5.0 mm OD vertical insulating tubes with opposing copper strips sealed under clear tape.", "Vertical Tubes: ")
    add_bullet(doc, "Two identical 10.0 cm tall beakers (3.8 cm ID) filled equally to h_b0 = 6.50 cm with water and CuSO4, each with side-by-side copper strips referenced to the beaker bottom (0 cm).", "Supply Beakers: ")
    add_bullet(doc, "Inverted T-tube connected to a manual syringe for controlled vacuum steps.", "Vacuum Manifold: ")
    add_bullet(doc, "Option 1 (Dual-Tube, fw 2.0.0) uses ATmega328P Analog Comparator + ACME (D6 = 2.50 V, A0 = Tube 1, A1 = Tube 2, Timer1 ICP1) with active guard grounding. Option 2 (4-Sensor, fw 4.0.0) uses 4x LM339 comparators (D3 switched 2/3 Vcc, D4-D7 sequential drive, D8-D11 PCINT0 interrupts) for 0.00 us collision jitter.", "Electronic Interfacing: ")
    add_bullet(doc, "Every reported packet averages uniformly spaced charge cycles across exactly 100 ms (5 cycles of 50 Hz and 6 cycles of 60 Hz) to cancel AC mains hum.", "50/60 Hz Rejection: ")

    add_h1(doc, "3. Experimental & Calibration Procedure")
    add_bullet(doc, "Calibrate each sensor channel separately against known ruler heights (0-70 cm tubes; 0-8 cm beakers), averaging 15 bursts (1,500 cycles) per point, and persist constants to EEPROM.", "1. Sensor Calibration: ")
    add_bullet(doc, "Align tube 0-mark at y_0 = 8.00 cm above the beaker bottom; fill both beakers equally to h_b0 = 6.50 cm; apply slight priming suction to capture Trial 0.", "2. Baseline (Trial 0): ")
    add_bullet(doc, "Pull syringe plunger in 10 increments (~6-7 cm water rise per step), wait 3-5 s for meniscus stabilization, and record all sensors simultaneously.", "3. Suction DAQ (Trials 1-10): ")

    add_h1(doc, "4. Results & Data Analysis")
    add_h2(doc, "4.1 Observed Arduino Uno Hardware Bench Measurements")
    add_p(
        doc,
        "Direct hardware tests on COM4/COM7 with Rc = 220 kOhm and 0.5*Vcc reference verified clean ratiometric comparator "
        "capture and pin-level fault diagnostics:"
    )
    add_bullet(doc, "605.8 ticks (37.864 us, n = 100/100, timeouts = 0) -> C_dry = 248.3 pF.", "Dry Tube Baseline: ")
    add_bullet(doc, "5,768.4 ticks (360.522 us, n = 100/100, timeouts = 0) -> C_wet = 2,364 pF (9.5x swing).", "Elevated Water Reading: ")
    add_bullet(doc, "Diagnostics cleanly isolated unseated reference dividers (ERR_VREF_OR_HIGH), wet strip leakage paths (50 Hz 20.45 ms stalling), and floating ADC inputs (1,158-1,177 mV).", "Hardware Diagnostics: ")

    add_h2(doc, "4.2 Four-Sensor Calibration Summary (Reference Validation Dataset)")
    add_styled_table(
        doc,
        ["Channel", "Range (cm)", "Slope (cm/tick)", "Intercept (cm)", "Sensitivity (pF/cm)", "R^2"],
        [
            ["S1: Water Tube h_w(t)", "0 - 70", "0.015649", "-9.468", "26.19", "1.00000"],
            ["S2: CuSO4 Tube h_l(t)", "0 - 60", "0.014815", "-9.113", "27.66", "1.00000"],
            ["S3: Water Beaker h_w(b)", "0 - 8", "0.020833", "-6.104", "19.67", "1.00000"],
            ["S4: CuSO4 Beaker h_l(b)", "0 - 8", "0.019231", "-5.808", "21.31", "1.00000"],
        ],
        col_widths=[1.8, 0.9, 1.1, 1.0, 1.2, 0.9],
        center_cols=[1, 2, 3, 4, 5],
    )
    add_figure(
        doc,
        FIG_DIR / "fig1_calibration_curves.png",
        "Figure 2: Linear calibration curves (Height vs. Capacitance) for all four capacitive channels (Rc = 220 kOhm).",
        width_in=6.6,
    )

    add_h2(doc, "4.3 Hare's Apparatus Trial Data & Regression (y_0 = 8.00 cm, h_b0 = 6.50 cm, rho_w = 0.9980 g/cm^3)")
    trial_rows = []
    for t in d["trials"]:
        Hw = d["y0_cm"] + t["hw_t_direct"] - t["hw_b_direct"]
        Hl = d["y0_cm"] + t["hl_t_direct"] - t["hl_b_direct"]
        ratio = f"{Hw/Hl:.4f}" if t["trial"] > 0 else "--"
        rho_l = f"{(Hw/Hl)*d['rho_w']:.4f}" if t["trial"] > 0 else "--"
        trial_rows.append([
            t["trial"],
            f"{t['hw_t_direct']:.2f}",
            f"{t['hl_t_direct']:.2f}",
            f"{t['hw_b_direct']:.2f}",
            f"{t['hl_b_direct']:.2f}",
            f"{Hw:.2f}",
            f"{Hl:.2f}",
            ratio,
            rho_l,
        ])
    add_styled_table(
        doc,
        ["Trial", "h_w(t)", "h_l(t)", "h_w(b)", "h_l(b)", "H_w (cm)", "H_l (cm)", "H_w/H_l", "rho_l (g/cm^3)"],
        trial_rows,
        col_widths=[0.55, 0.72, 0.72, 0.72, 0.72, 0.82, 0.82, 0.85, 0.98],
        center_cols=list(range(9)),
    )

    add_callout(
        doc,
        "Final Linear Regression & Density Determination (H_w vs. H_l)",
        [
            "OLS Equation:   H_w = 1.1848 * H_l - 0.096 cm",
            "Slope m (= rho_l / rho_w):   1.1848 +/- 0.0016     |     R^2 = 0.999984     |     STEYX = 0.092 cm",
            "Experimental CuSO4 Density:   rho_CuSO4 = 1.1824 +/- 0.0016 g/cm^3  (1,182.4 +/- 1.6 kg/m^3)",
        ],
        fill_hex="ECFDF5",
        accent_hex="15803D",
    )

    add_figure(
        doc,
        FIG_DIR / "fig2_hare_hw_vs_hl.png",
        "Figure 3: (Left) Hydrostatic regression plot H_w vs. H_l; (Right) Beaker level drop correction and fit residuals.",
        width_in=6.7,
    )

    add_h1(doc, "5. Error & Uncertainty Analysis")
    add_bullet(doc, "External moisture or adhesive residue bridging opposite strips creates a leakage divider with Rc (220 kOhm). Clear insulating tape prevents surface conduction.", "Surface Leakage: ")
    add_bullet(doc, "Adjacent tubes/beakers couple stray electric fields; grounding all idle channels to 0 V during active measurement eliminates crosstalk.", "Inter-Sensor Crosstalk: ")
    add_bullet(doc, "Ionic CuSO4 slightly increases wall coupling (27.66 vs. 26.19 pF/cm); individual channel calibration removes this systematic offset.", "Ionic Conductivity Bias: ")
    add_bullet(doc, "Waiting 3-5 s after each suction pull allows viscous menisci to stabilize; OLS slope regression cancels constant zero-height offset error in y_0.", "Meniscus & Zero Offset: ")

    add_h1(doc, "6. Conclusion")
    add_p(
        doc,
        "The automated Hare's apparatus successfully eliminates visual parallax and synchronizes all tube and beaker height "
        "measurements using 16 MHz Arduino Uno hardware timing and 100 ms mains-hum averaging. Accounting for beaker level "
        "drops yields H_w = (y_0 + h_w(t)) - h_w(b) and H_l = (y_0 + h_l(t)) - h_l(b), enabling precise CuSO4 density "
        "determination directly from the linear regression slope of H_w versus H_l."
    )

    out = DOCS_DIR / "Hare_Apparatus_Scientific_Report.docx"
    doc.save(str(out))
    return out


def build_lab_sheet():
    doc = init_doc("PH 3039 Lab Sheet — Automated Hare's Apparatus Rebuild & Practical Guide")
    add_banner(
        doc,
        "LABORATORY SHEET & COMPLETE REBUILD MANUAL",
        "Automated Hare's Apparatus Using Capacitive RC Sensors & Arduino Uno  |  PH 3039 DAQ Lab",
    )

    add_styled_table(
        doc,
        ["Student Name", "Registration No.", "Date", "Lab Bench / Group"],
        [["", "", "", ""]],
        col_widths=[2.2, 1.7, 1.4, 1.6],
    )

    add_h1(doc, "1. Objectives & Pre-Lab Equations")
    add_bullet(doc, "Construct non-contact copper-strip capacitive sensors on two 80 cm x 5 mm tubes and two identical supply beakers.")
    add_bullet(doc, "Interface the sensors to an Arduino Uno using an RC charging circuit and hardware comparator timing.")
    add_bullet(doc, "Calibrate all channels via the localhost DAQ GUI (http://127.0.0.1:8765) and export Excel graphs to determine CuSO4 density.")
    add_callout(
        doc,
        "Key Equations",
        [
            "True Column Heights:   H_w = (y_0 + h_w(t)) - h_w(b),     H_l = (y_0 + h_l(t)) - h_l(b)",
            "Hydrostatic Balance:   H_w = (rho_l / rho_w) * H_l   =>   Slope m = rho_l / rho_w,   rho_l = m * rho_w",
            "Capacitance (0.5 Vcc):   C(pF) = (Ticks * 0.0625) / (R_c[MOhm] * 0.69315)",
            "Capacitance (2/3 Vcc):   C(pF) = (Ticks * 0.0625) / (R_c[MOhm] * 1.09861)",
        ],
    )

    add_figure(
        doc,
        FIG_DIR / "fig3_circuit_and_apparatus.png",
        "Figure 1: Mechanical coordinate references (y_0, h_w(t), h_l(t), h_w(b), h_l(b)) and DAQ wiring architectures.",
        width_in=6.7,
    )

    add_h1(doc, "2. Bill of Materials (BOM)")
    add_styled_table(
        doc,
        ["Qty", "Component", "Specification / Practical Notes"],
        [
            ["1", "Arduino Uno + USB Cable", "ATmega328P (5 V, 16 MHz)"],
            ["2", "Transparent Tubes", "80 cm long, 5 mm outer diameter (glass or rigid plastic)"],
            ["2", "Identical Beakers", "Same diameter & height (e.g., 50 mL narrow beaker, 10 cm tall)"],
            ["1 roll", "Copper Foil Tape + Clear Tape", "3-5 mm copper strips; clear tape seals strips from water spills"],
            ["1", "T-Tube + Tubing + Syringe", "20-60 mL syringe connected to tops of both tubes via airtight T-tube"],
            ["1", "Supporter Stand + 80 cm Scale", "Rigid vertical board with marked 0-cm horizontal reference line"],
            ["2 or 4", "Charging Resistors (R_c)", "220 kOhm (0.22 MOhm); use 2 for Option A or 4 for Option B"],
            ["2", "V_ref Divider Resistors", "Option A: 10 kOhm + 10 kOhm (2.50 V); Option B: 10 kOhm + 20 kOhm (3.33 V)"],
            ["1 (Opt B)", "LM339 Quad Comparator + 4x 10k", "Required only for 4-sensor simultaneous mode (with 4x 10k pull-ups)"],
            ["200 mL ea", "Test Liquids", "Water (Left Beaker) and CuSO4 aqueous solution (Right Beaker)"],
        ],
        col_widths=[0.7, 2.2, 4.0],
        center_cols=[0],
    )

    add_h1(doc, "3. Step-by-Step Build & Wiring")
    add_h2(doc, "3.1 Mechanical & Sensor Assembly")
    add_bullet(doc, "Stick two copper strips lengthwise on exact opposite sides of each 80 cm tube (under tube & on the tube), leaving gaps on both sides so they never touch. Seal completely with clear tape.", "Tube Strips: ")
    add_bullet(doc, "Stick two vertical copper strips side-by-side (2-3 mm gap) on the outside of each identical beaker, flush with the beaker bottom (0.0 cm). Seal with clear tape.", "Beaker Strips: ")
    add_bullet(doc, "Mount tubes vertically on the supporter board dipping ~2 cm above beaker bottoms. Draw one horizontal '0 height' line across both tubes above the beaker rims and measure y_0 from beaker inner bottom to this line.", "Zero Reference (y_0): ")
    add_bullet(doc, "Pour Water (left) and CuSO4 (right) to the exact same initial height h_b0 (e.g., 6.50 cm). Connect T-tube and syringe at top and verify airtight suction.", "Equal Fill & Vacuum: ")

    add_h2(doc, "3.2 Electronics Wiring (Choose Option A or Option B)")
    add_styled_table(
        doc,
        ["Mode", "Arduino Pin", "Exact Breadboard Connection"],
        [
            ["Option A (2-Tube)", "D6 (AIN0 +)", "5V -> 10 kOhm -> D6 -> 10 kOhm -> GND (V_ref = 2.50 V; optional 100 nF to GND)"],
            ["Option A (2-Tube)", "A0 (Tube 1)", "5V -> 220 kOhm -> A0 -> Water Tube Strip A  (Strip B -> GND)"],
            ["Option A (2-Tube)", "A1 (Tube 2)", "5V -> 220 kOhm -> A1 -> CuSO4 Tube Strip A  (Strip B -> GND)"],
            ["Option B (4-Sensor)", "D3 (V_ref)", "D3 -> 10 kOhm -> V_ref -> 20 kOhm -> GND  (to IN- of all 4 LM339 comparators)"],
            ["Option B (4-Sensor)", "D4 - D7", "Each pin -> 220 kOhm -> Sensor 1..4 Strip A & CMP1..4 IN+  (Strip B -> GND)"],
            ["Option B (4-Sensor)", "D8 - D11", "CMP1..4 OUT (+ 10 kOhm pull-up to 5V) -> D8, D9, D10, D11  (LM339 Pin3=+5V, Pin12=GND)"],
        ],
        col_widths=[1.35, 1.15, 4.4],
    )

    add_h1(doc, "4. Software, Calibration & DAQ Procedure")
    add_bullet(doc, "Upload water_level_rc_comparator.ino to Arduino Uno via Arduino IDE (or click Upload Firmware in GUI).", "1. Firmware Upload: ")
    add_bullet(doc, "Run: python server.py, then open http://127.0.0.1:8765 and click Connect. Verify all active channels turn green (OK).", "2. Start DAQ GUI: ")
    add_bullet(doc, "In Calibration Studio, set Tube Length = 80 cm and R_c = 0.22 MOhm. Calibrate Water and CuSO4 channels separately (0, 10, 20... 70 cm for tubes; 0, 2, 4, 6, 8 cm for beakers) by waiting 3 s per mark and clicking Capture Point. Click Save to EEPROM.", "3. Calibrate Channels: ")
    add_bullet(doc, "Open the Hare's Apparatus Practical tab, enter y_0, h_b0, and rho_w, and click Update Parameters. Capture Trial 0 (baseline). Pull the syringe plunger in 10 steps (~6-7 cm rise per step), wait 3-5 s at each equilibrium step, and click Capture Syringe Step.", "4. Run Practical: ")
    add_bullet(doc, "Click Export Practical Excel (.xlsx) (or fill Blank_Live_Template in Hare_Apparatus_DAQ_Practical.xlsx) to generate the H_w vs. H_l graph and CuSO4 density.", "5. Export Graph: ")

    add_h1(doc, "5. Printable Blank Data Sheets")
    add_h2(doc, "Table A: 4-Sensor Calibration Record (R_c = ________ MOhm)")
    add_styled_table(
        doc,
        ["Tube h (cm)", "Water Tube Ticks", "CuSO4 Tube Ticks", "Beaker h (cm)", "Water Beaker Ticks", "CuSO4 Beaker Ticks"],
        [
            ["0.0", "", "", "0.0", "", ""],
            ["10.0", "", "", "2.0", "", ""],
            ["20.0", "", "", "4.0", "", ""],
            ["30.0", "", "", "6.0", "", ""],
            ["40.0", "", "", "8.0", "", ""],
            ["50.0", "", "", "Slope (cm/tick)", "", ""],
            ["60.0", "", "", "Intercept (cm)", "", ""],
            ["70.0", "", "", "R^2", "", ""],
        ],
        col_widths=[1.0, 1.25, 1.25, 1.15, 1.12, 1.13],
        center_cols=[0, 3],
    )

    add_h2(doc, "Table B: Hare's Apparatus DAQ Record (y_0 = ______ cm, h_b0 = ______ cm, rho_w = ______ g/cm^3)")
    blank_rows = [[str(i), "Baseline" if i == 0 else f"Step {i}", "", "", "", "", "", "", "—" if i == 0 else ""] for i in range(11)]
    add_styled_table(
        doc,
        ["Trial", "Syringe Step", "h_w(t)", "h_l(t)", "h_w(b)", "h_l(b)", "H_w (cm)", "H_l (cm)", "H_w / H_l"],
        blank_rows,
        col_widths=[0.5, 1.0, 0.75, 0.75, 0.75, 0.75, 0.8, 0.8, 0.8],
        center_cols=[0],
    )

    add_h1(doc, "6. Calculation & Graphing Worksheet")
    add_callout(
        doc,
        "Fill In After Plotting H_w (Y-axis) vs. H_l (X-axis) in Excel",
        [
            "1. Linear Fit Equation:   H_w = ________________ * H_l + (________________ cm)",
            "2. Linearity R^2 = ________________     |     Standard Error STEYX = ________________ cm",
            "3. Relative Density (Slope m = rho_l / rho_w) = ________________ +/- ________________",
            "4. Experimental CuSO4 Density:   rho_CuSO4 = m * rho_w = ________________ +/- ________________ g/cm^3",
        ],
        fill_hex="F8FAFC",
        accent_hex="0F172A",
    )

    add_h1(doc, "7. Troubleshooting & Pre-Submission Checklist")
    add_styled_table(
        doc,
        ["Error / Symptom", "Root Cause", "Quick Fix"],
        [
            ["ERR_TIMEOUT (ax_mv ~ 1.16 V)", "5V not reaching A0/A1 via 220 kOhm or split + rail", "Check breadboard + rail continuity; re-seat 220 kOhm"],
            ["ERR_TIMEOUT (20.45 ms drift)", "Water drop / moisture bridging Strip A & Strip B", "Dry outside of tube & seal strips with clear tape"],
            ["ERR_VREF_OR_HIGH", "V_ref divider on D6/D7 floating or near 0 V", "Re-seat 10 kOhm + 10 kOhm divider to 5V and GND"],
            ["ERR_ALREADY_HIGH (LM339)", "IN+/IN- swapped, unpowered IC, or missing D3 V_ref", "Check LM339 Pin3=+5V, Pin12=GND; Sensor->IN+, V_ref->IN-"],
            ["COM Port Access Denied", "Arduino IDE Serial Monitor holds port open", "Close Serial Monitor, then click Connect in browser"],
        ],
        col_widths=[1.8, 2.5, 2.6],
    )
    add_bullet(doc, "[  ] All 4 sensors dry-tested, sealed, and calibrated separately (R^2 >= 0.995).")
    add_bullet(doc, "[  ] Constants y_0, h_b0, rho_w recorded; Trial 0 + 10 suction steps captured at equilibrium.")
    add_bullet(doc, "[  ] Excel sheet (Hare_Apparatus_DAQ_Practical.xlsx) plotted with H_w vs. H_l trendline and density result.")

    out = DOCS_DIR / "Hare_Apparatus_Lab_Sheet.docx"
    doc.save(str(out))
    return out


if __name__ == "__main__":
    data = hare_excel.default_practical_data()
    p1 = build_scientific_report(data)
    p2 = build_lab_sheet()
    print("Generated:", p1)
    print("Generated:", p2)
