import math
from pathlib import Path

import openpyxl
from openpyxl.chart import LineChart, Reference, ScatterChart, Series
from openpyxl.chart.trendline import Trendline
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


THIN = Side(border_style="thin", color="CBD5E1")
BORDER_ALL = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

FILL_TITLE = PatternFill("solid", fgColor="0F172A")
FILL_HEADER = PatternFill("solid", fgColor="1E3A8A")
FILL_SUBHDR = PatternFill("solid", fgColor="DBEAFE")
FILL_INPUT = PatternFill("solid", fgColor="FEF9C3")
FILL_FORMULA = PatternFill("solid", fgColor="ECFDF5")
FILL_ACCENT = PatternFill("solid", fgColor="FEF3C7")

FONT_TITLE = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
FONT_HDR = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_SUBHDR = Font(name="Calibri", size=10, bold=True, color="1E3A8A")
FONT_BODY = Font(name="Calibri", size=10, color="0F172A")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")


def _style_range(ws, cell_range, font=None, fill=None, border=BORDER_ALL, align=None, num_format=None):
    for row in ws[cell_range]:
        for cell in row:
            if font:
                cell.font = font
            if fill:
                cell.fill = fill
            if border:
                cell.border = border
            if align:
                cell.alignment = align
            if num_format:
                cell.number_format = num_format


def default_practical_data():
    """Realistic, physically consistent sample dataset matching the user's 4-sensor Hare setup."""
    # Calibration curves (220 kOhm, 0.5*Vcc comparator threshold => t_us = 0.22 * C_pF * ln(2) = 0.15249 * C_pF)
    # 1 tick = 0.0625 us => 1 pF = 2.4399 ticks
    # Water tube (0..70 cm): C0 = 248 pF (605 ticks), sensitivity = 26.2 pF/cm (63.93 ticks/cm)
    cal_wt = [(h, round(605.0 + h * 63.9 + (0.4 * math.sin(h * 0.2)), 1)) for h in range(0, 80, 10)]
    # CuSO4 tube (0..60 cm): ionic liquid gives slightly higher wall coupling: C0 = 252 pF (615 ticks), ~67.5 ticks/cm
    cal_lt = [(h, round(615.0 + h * 67.5 + (0.5 * math.cos(h * 0.2)), 1)) for h in range(0, 70, 10)]
    # Water beaker (0..8 cm, bottom=0): side-by-side strips on beaker wall: C0 = 120 pF (293 ticks), ~48.0 ticks/cm
    cal_wb = [(h, round(293.0 + h * 48.0, 1)) for h in range(0, 10, 2)]
    # CuSO4 beaker (0..8 cm, bottom=0): C0 = 124 pF (302 ticks), ~52.0 ticks/cm
    cal_lb = [(h, round(302.0 + h * 52.0, 1)) for h in range(0, 10, 2)]

    # Geometry:
    # Beaker ID = 3.80 cm (A_b = 11.34 cm^2), Tube ID = 3.60 mm (A_t = 0.1018 cm^2)
    # Note: In a 3.8 cm beaker, rising 65 cm in tube drops beaker by ~0.58 cm (clear to demonstrate correction!)
    y0 = 8.00       # cm from beaker bottom to tube '0' calibration mark
    hb0 = 7.00      # initial equal liquid height in both beakers (cm)
    rho_w = 0.9980  # g/cm^3 at 22 C
    rho_l = 1.1800  # g/cm^3 CuSO4 solution (true relative density = 1.1824)
    area_ratio = 0.0090  # A_tube / A_beaker

    # Syringe suction steps: H_w targets from ~1.0 cm (baseline meniscus at y0 - hb0 = 1.0 cm) up to ~66 cm
    hw_true_targets = [1.0, 7.5, 14.0, 20.5, 27.0, 33.5, 40.0, 46.5, 53.0, 59.5, 66.0]
    trials = []
    for idx, hw_true in enumerate(hw_true_targets):
        # At Trial 0 (no suction), liquid sits at same level inside & outside tube: hw_b = 7.00 -> H_w = 0.0?
        # Wait: if tube '0' mark is at y0 = 8.00 cm and initial beaker level is hb0 = 7.00 cm,
        # without suction the liquid sits 1 cm BELOW the tube '0' mark (or if y0 = 7.00 cm, H_w = 0 at Trial 0).
        # Even cleaner: set y0 = 7.00 cm (tube '0' mark aligned with initial equal liquid level in beakers!)
        pass

    # Let's align tube '0 height' mark at y0 = 7.50 cm and initial beaker height hb0 = 7.00 cm (or y0 = 7.00 cm):
    # Wait: in the user's sketch, the '0 height' mark is right at the bottom of the supporter board above the beaker rim,
    # e.g., y0 = 8.00 cm, initial beaker height hb0 = 6.50 cm, and first suction brings water just to '0' mark (hw_t = 0.0 cm -> H_w = 1.50 cm),
    # OR Trial 0 starts with slight priming suction so both liquids sit at/above the 0 mark!
    y0 = 8.00
    hb0 = 6.50
    hw_true_targets = [1.5, 8.0, 14.5, 21.0, 27.5, 34.0, 40.5, 47.0, 53.5, 60.0, 66.5]
    for idx, hw_true in enumerate(hw_true_targets):
        hl_true = hw_true * (rho_w / rho_l)
        # Small realistic experimental noise (+-0.06 cm)
        noise_w = 0.04 * math.sin(idx * 1.7)
        noise_l = -0.04 * math.cos(idx * 1.3)

        # Volume conservation: hw_b = hb0 - area_ratio * hw_t
        # Since H_w = y0 + hw_t - hw_b = y0 + hw_t*(1 + area_ratio) - hb0:
        hw_t = max(0.0, (hw_true - (y0 - hb0)) / (1.0 + area_ratio) + noise_w)
        hl_t = max(0.0, (hl_true - (y0 - hb0)) / (1.0 + area_ratio) + noise_l)

        hw_b = hb0 - area_ratio * hw_t
        hl_b = hb0 - area_ratio * hl_t

        # Convert heights to realistic ticks using calibration slopes
        tk_wt = round(605.0 + hw_t * 63.9, 1)
        tk_lt = round(615.0 + hl_t * 67.5, 1)
        tk_wb = round(293.0 + hw_b * 48.0, 1)
        tk_lb = round(302.0 + hl_b * 52.0, 1)

        note = "Initial priming (water at 0 mark)" if idx == 0 else f"Syringe suction step {idx}"
        trials.append({
            "trial": idx,
            "note": note,
            "ticks_wt": tk_wt,
            "ticks_lt": tk_lt,
            "ticks_wb": tk_wb,
            "ticks_lb": tk_lb,
            "hw_t_direct": round(hw_t, 2),
            "hl_t_direct": round(hl_t, 2),
            "hw_b_direct": round(hw_b, 2),
            "hl_b_direct": round(hl_b, 2),
        })

    return {
        "y0_cm": y0,
        "hb0_cm": hb0,
        "rho_w": rho_w,
        "r_mohm": 0.22,
        "vref_ln": 0.69314718,  # ln(2) for 0.5*Vcc, or 1.09861229 for 2/3*Vcc
        "cal_wt": cal_wt,
        "cal_lt": cal_lt,
        "cal_wb": cal_wb,
        "cal_lb": cal_lb,
        "trials": trials,
    }


def build_hare_workbook(out_path, data=None):
    if data is None:
        data = default_practical_data()

    wb = openpyxl.Workbook()

    # =========================================================================
    # SHEET 1: Setup_&_Procedure
    # =========================================================================
    ws1 = wb.active
    ws1.title = "Setup_&_Procedure"
    ws1.views.sheetView[0].showGridLines = True

    ws1.merge_cells("A1:F1")
    ws1["A1"] = "PH 3039 DATA ACQUISITION LAB — HARE'S APPARATUS AUTOMATION PRACTICAL"
    _style_range(ws1, "A1:F1", font=FONT_TITLE, fill=FILL_TITLE, align=Alignment(horizontal="center", vertical="center"))
    ws1.row_dimensions[1].height = 28

    ws1["A3"] = "1. Apparatus Parameters & Constants (Yellow cells are editable inputs)"
    ws1["A3"].font = FONT_SUBHDR

    params = [
        ("Parameter", "Symbol", "Value", "Unit", "Description"),
        ("Tube '0 height' mark above beaker bottom", "y_0", data["y0_cm"], "cm", "Measured once with ruler from beaker inner bottom to tube 0-cm mark"),
        ("Initial equal liquid height in both beakers", "h_b0", data["hb0_cm"], "cm", "Same-size beakers filled to exact same starting height"),
        ("Reference density of Water (22 °C)", "rho_w", data["rho_w"], "g/cm^3", "Standard water density (0.9980 g/cm^3 at 22 °C)"),
        ("Charge Resistor value", "R_c", data["r_mohm"], "MOhm", "0.22 MOhm = 220 kOhm"),
        ("Comparator threshold ln factor", "ln_k", data["vref_ln"], "-", "0.69315 for 0.5*Vcc (internal) or 1.09861 for 2/3*Vcc (external)"),
        ("Timer1 tick period (16 MHz Uno)", "dt", 0.0625, "us/tick", "1 / 16 MHz = 62.5 ns per tick"),
    ]
    for r_idx, row in enumerate(params, start=4):
        for c_idx, val in enumerate(row, start=1):
            cell = ws1.cell(row=r_idx, column=c_idx, value=val)
            cell.border = BORDER_ALL
            if r_idx == 4:
                cell.font = FONT_HDR
                cell.fill = FILL_HEADER
            else:
                cell.font = FONT_BOLD if c_idx == 3 else FONT_BODY
                if c_idx == 3:
                    cell.fill = FILL_INPUT

    ws1["A13"] = "2. Physical Equations Used in This Practical"
    ws1["A13"].font = FONT_SUBHDR
    eqs = [
        ("Capacitance from RC Charge Time", "C (pF) = (Ticks * 0.0625) / (R_c * ln_k)"),
        ("True Water Column Height", "H_w = (y_0 + h_w(t)) - h_w(b)"),
        ("True CuSO4 Column Height", "H_l = (y_0 + h_l(t)) - h_l(b)"),
        ("Hydrostatic Balance", "P_atm - P_top = rho_w * g * H_w = rho_l * g * H_l"),
        ("Relative Density (Graph Slope)", "H_w = (rho_l / rho_w) * H_l  =>  Slope m = rho_l / rho_w"),
        ("Unknown CuSO4 Density", "rho_l = m * rho_w"),
    ]
    for r_idx, (name, eq) in enumerate(eqs, start=14):
        c1 = ws1.cell(row=r_idx, column=1, value=name)
        c2 = ws1.cell(row=r_idx, column=2, value=eq)
        ws1.merge_cells(start_row=r_idx, start_column=2, end_row=r_idx, end_column=5)
        _style_range(ws1, f"A{r_idx}:E{r_idx}", font=FONT_BODY)
        c1.font = FONT_BOLD

    ws1["A21"] = "3. Step-by-Step Practical Process (How to Take Values)"
    ws1["A21"].font = FONT_SUBHDR
    steps = [
        "Step 1 (Beaker Setup): Place two identical beakers side by side. Paste two copper strips vertically on each beaker outside wall (bottom = 0 cm). Pour equal volume & height (e.g. 6.5 cm) of Water into Left Beaker and CuSO4 into Right Beaker.",
        "Step 2 (Tube Alignment): Fix the two 80 cm x 5 mm tubes vertically on the supporter board so bottom ends dip ~2 cm above beaker bottoms. Mark a horizontal '0 height' line across both tubes above the beaker rims and measure y_0 (e.g. 8.0 cm) from beaker bottom to that mark.",
        "Step 3 (Individual Calibration): Calibrate all 4 capacitive channels separately (Water Tube, CuSO4 Tube, Water Beaker, CuSO4 Beaker) because CuSO4 is ionic and changes wall capacitance slightly differently from tap water. Record ticks at 0, 10, 20... cm (tubes) and 0, 2, 4, 6, 8 cm (beakers).",
        "Step 4 (Baseline Trial 0): Connect the T-tube & syringe at the top with syringe open/primed so liquid menisci sit near the 0 height mark. Wait 3 s for stability and capture Trial 0 (ticks for all 4 sensors).",
        "Step 5 (Syringe Suction DAQ): Pull the syringe plunger slowly in ~10 equal steps (raising H_w roughly 6-7 cm per step up to ~65-70 cm). At each step, hold plunger steady (or clamp/close valve), wait 3-5 s for menisci to settle, and record all 4 sensors simultaneously.",
        "Step 6 (Graph & Analysis): In 'Hare_Practical_DAQ', Excel calculates H_w and H_l (corrected for beaker level drops) and plots H_w vs H_l. Read the linear trendline slope m = rho_l / rho_w and multiply by rho_w to obtain experimental CuSO4 density.",
    ]
    for idx, s in enumerate(steps, start=22):
        ws1.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=6)
        c = ws1.cell(row=idx, column=1, value=s)
        _style_range(ws1, f"A{idx}:F{idx}", font=FONT_BODY, align=Alignment(wrap_text=True, vertical="center"))
        ws1.row_dimensions[idx].height = 32

    for col, w in [(1, 34), (2, 16), (3, 14), (4, 12), (5, 48), (6, 18)]:
        ws1.column_dimensions[get_column_letter(col)].width = w

    # =========================================================================
    # SHEET 2: Calibration_Data
    # =========================================================================
    ws2 = wb.create_sheet("Calibration_Data")
    ws2.merge_cells("A1:K1")
    ws2["A1"] = "4-SENSOR CAPACITIVE CALIBRATION DATA & LINEAR FITS"
    _style_range(ws2, "A1:K1", font=FONT_TITLE, fill=FILL_TITLE, align=Alignment(horizontal="center", vertical="center"))
    ws2.row_dimensions[1].height = 26

    def write_cal_block(start_row, title, pairs, summary_col_label):
        ws2.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=4)
        ws2.cell(row=start_row, column=1, value=title)
        _style_range(ws2, f"A{start_row}:D{start_row}", font=FONT_SUBHDR, fill=FILL_SUBHDR)

        hdr_row = start_row + 1
        headers = ["True Height (cm)", "Mean Ticks", "Time (us)", "Capacitance (pF)"]
        for ci, h in enumerate(headers, start=1):
            ws2.cell(row=hdr_row, column=ci, value=h)
        _style_range(ws2, f"A{hdr_row}:D{hdr_row}", font=FONT_HDR, fill=FILL_HEADER, align=Alignment(horizontal="center"))

        first_data = hdr_row + 1
        for i, (h_cm, tk) in enumerate(pairs):
            r = first_data + i
            ws2.cell(row=r, column=1, value=h_cm).fill = FILL_INPUT
            ws2.cell(row=r, column=2, value=tk).fill = FILL_INPUT
            ws2.cell(row=r, column=3, value=f"=B{r}*'Setup_&_Procedure'!$C$10").fill = FILL_FORMULA
            ws2.cell(row=r, column=4, value=f"=C{r}/('Setup_&_Procedure'!$C$8*'Setup_&_Procedure'!$C$9)").fill = FILL_FORMULA
            _style_range(ws2, f"A{r}:D{r}", font=FONT_BODY)
            ws2.cell(row=r, column=1).number_format = "0.0"
            ws2.cell(row=r, column=2).number_format = "0.0"
            ws2.cell(row=r, column=3).number_format = "0.00"
            ws2.cell(row=r, column=4).number_format = "0.0"
        last_data = first_data + len(pairs) - 1

        # Fit stats beside table in columns F:G
        ws2.cell(row=start_row, column=6, value=f"{summary_col_label} Linear Fit (Height vs Ticks)")
        _style_range(ws2, f"F{start_row}:G{start_row}", font=FONT_SUBHDR, fill=FILL_SUBHDR)
        stats = [
            ("Slope (cm/tick)", f"=SLOPE(A{first_data}:A{last_data},B{first_data}:B{last_data})", "0.000000"),
            ("Intercept (cm)", f"=INTERCEPT(A{first_data}:A{last_data},B{first_data}:B{last_data})", "0.000"),
            ("R^2", f"=RSQ(A{first_data}:A{last_data},B{first_data}:B{last_data})", "0.00000"),
            ("Sensitivity (pF/cm)", f"=SLOPE(D{first_data}:D{last_data},A{first_data}:A{last_data})", "0.00"),
        ]
        for idx_s, (lbl, fml, fmt) in enumerate(stats):
            rr = hdr_row + idx_s
            ws2.cell(row=rr, column=6, value=lbl).font = FONT_BOLD
            c = ws2.cell(row=rr, column=7, value=fml)
            c.font = FONT_BOLD
            c.fill = FILL_FORMULA
            c.number_format = fmt
            _style_range(ws2, f"F{rr}:G{rr}")

        return first_data, last_data, f"G{hdr_row}", f"G{hdr_row+1}"

    wt_r1, wt_r2, wt_slope_cell, wt_int_cell = write_cal_block(3, "Sensor 1: Water Tube h_w(t)", data["cal_wt"], "Water Tube")
    lt_r1, lt_r2, lt_slope_cell, lt_int_cell = write_cal_block(14, "Sensor 2: CuSO4 Tube h_l(t)", data["cal_lt"], "CuSO4 Tube")
    wb_r1, wb_r2, wb_slope_cell, wb_int_cell = write_cal_block(24, "Sensor 3: Water Beaker h_w(b)", data["cal_wb"], "Water Beaker")
    lb_r1, lb_r2, lb_slope_cell, lb_int_cell = write_cal_block(32, "Sensor 4: CuSO4 Beaker h_l(b)", data["cal_lb"], "CuSO4 Beaker")

    # Calibration Charts in columns I+
    cal_chart1 = ScatterChart()
    cal_chart1.title = "Tube Calibration: Height (cm) vs Capacitance (pF)"
    cal_chart1.x_axis.title = "Capacitance (pF)"
    cal_chart1.y_axis.title = "Height in Tube (cm)"
    cal_chart1.style = 2
    s_wt = Series(Reference(ws2, min_col=1, min_row=wt_r1, max_row=wt_r2), xvalues=Reference(ws2, min_col=4, min_row=wt_r1, max_row=wt_r2), title="Water Tube")
    s_wt.marker.symbol = "circle"
    s_wt.trendline = Trendline(trendlineType="linear", dispEq=True, dispRSqr=True)
    s_lt = Series(Reference(ws2, min_col=1, min_row=lt_r1, max_row=lt_r2), xvalues=Reference(ws2, min_col=4, min_row=lt_r1, max_row=lt_r2), title="CuSO4 Tube")
    s_lt.marker.symbol = "diamond"
    s_lt.trendline = Trendline(trendlineType="linear", dispEq=True, dispRSqr=True)
    cal_chart1.series.append(s_wt)
    cal_chart1.series.append(s_lt)
    cal_chart1.width = 16
    cal_chart1.height = 10
    ws2.add_chart(cal_chart1, "I3")

    cal_chart2 = ScatterChart()
    cal_chart2.title = "Beaker Calibration: Height (cm) vs Capacitance (pF)"
    cal_chart2.x_axis.title = "Capacitance (pF)"
    cal_chart2.y_axis.title = "Height in Beaker (cm)"
    cal_chart2.style = 2
    s_wb = Series(Reference(ws2, min_col=1, min_row=wb_r1, max_row=wb_r2), xvalues=Reference(ws2, min_col=4, min_row=wb_r1, max_row=wb_r2), title="Water Beaker")
    s_wb.marker.symbol = "circle"
    s_wb.trendline = Trendline(trendlineType="linear", dispEq=True, dispRSqr=True)
    s_lb = Series(Reference(ws2, min_col=1, min_row=lb_r1, max_row=lb_r2), xvalues=Reference(ws2, min_col=4, min_row=lb_r1, max_row=lb_r2), title="CuSO4 Beaker")
    s_lb.marker.symbol = "diamond"
    s_lb.trendline = Trendline(trendlineType="linear", dispEq=True, dispRSqr=True)
    cal_chart2.series.append(s_wb)
    cal_chart2.series.append(s_lb)
    cal_chart2.width = 16
    cal_chart2.height = 10
    ws2.add_chart(cal_chart2, "I22")

    for col, w in [(1, 16), (2, 14), (3, 12), (4, 16), (5, 4), (6, 22), (7, 14), (8, 4)]:
        ws2.column_dimensions[get_column_letter(col)].width = w

    # =========================================================================
    # HELPER TO BUILD DAQ SHEET (Populated OR Blank Live Template)
    # =========================================================================
    def build_daq_sheet(sheet_name, title_text, trials_list, is_blank=False):
        ws = wb.create_sheet(sheet_name)
        ws.merge_cells("A1:R1")
        ws["A1"] = title_text
        _style_range(ws, "A1:R1", font=FONT_TITLE, fill=FILL_TITLE, align=Alignment(horizontal="center", vertical="center"))
        ws.row_dimensions[1].height = 28

        # Top reference bar
        ws["A3"] = "y_0 (cm):"
        ws["B3"] = "='Setup_&_Procedure'!C5"
        ws["C3"] = "rho_w (g/cm^3):"
        ws["D3"] = "='Setup_&_Procedure'!C7"
        ws["E3"] = "R_c (MOhm):"
        ws["F3"] = "='Setup_&_Procedure'!C8"
        ws["G3"] = "ln_k:"
        ws["H3"] = "='Setup_&_Procedure'!C9"
        _style_range(ws, "A3:H3", font=FONT_BOLD, fill=FILL_ACCENT)

        headers = [
            "Trial #", "Syringe Action",
            "Ticks_w(t)", "C_w(t) [pF]", "h_w(t) [cm]",
            "Ticks_l(t)", "C_l(t) [pF]", "h_l(t) [cm]",
            "Ticks_w(b)", "h_w(b) [cm]",
            "Ticks_l(b)", "h_l(b) [cm]",
            "H_w = y0+hw(t)-hw(b) [cm]", "H_l = y0+hl(t)-hl(b) [cm]",
            "d_hw(b) Drop [cm]", "d_hl(b) Drop [cm]",
            "Ratio H_w/H_l", "rho_CuSO4 [g/cm^3]",
        ]
        hdr_row = 5
        for ci, h in enumerate(headers, start=1):
            ws.cell(row=hdr_row, column=ci, value=h)
        _style_range(ws, f"A{hdr_row}:R{hdr_row}", font=FONT_HDR, fill=FILL_HEADER, align=Alignment(horizontal="center", vertical="center", wrap_text=True))
        ws.row_dimensions[hdr_row].height = 30

        r_start = 6
        n_rows = 11 if is_blank else len(trials_list)
        for i in range(n_rows):
            r = r_start + i
            t = trials_list[i] if (not is_blank and i < len(trials_list)) else None

            ws.cell(row=r, column=1, value=i if is_blank else t["trial"])
            ws.cell(row=r, column=2, value=("Baseline (0 suction)" if i == 0 else f"Suction step {i}") if is_blank else t["note"])

            if not is_blank and t is not None:
                ws.cell(row=r, column=3, value=t["ticks_wt"])
                ws.cell(row=r, column=6, value=t["ticks_lt"])
                ws.cell(row=r, column=9, value=t["ticks_wb"])
                ws.cell(row=r, column=11, value=t["ticks_lb"])

            # Formulas converting raw ticks -> capacitance -> calibrated heights -> true H_w, H_l -> density
            ws.cell(row=r, column=4, value=f'=IF(C{r}="","",(C{r}*\'Setup_&_Procedure\'!$C$10)/($F$3*$H$3))')
            ws.cell(row=r, column=5, value=f'=IF(C{r}="","",Calibration_Data!${wt_slope_cell}*C{r}+Calibration_Data!${wt_int_cell})')
            ws.cell(row=r, column=7, value=f'=IF(F{r}="","",(F{r}*\'Setup_&_Procedure\'!$C$10)/($F$3*$H$3))')
            ws.cell(row=r, column=8, value=f'=IF(F{r}="","",Calibration_Data!${lt_slope_cell}*F{r}+Calibration_Data!${lt_int_cell})')
            ws.cell(row=r, column=10, value=f'=IF(I{r}="","",Calibration_Data!${wb_slope_cell}*I{r}+Calibration_Data!${wb_int_cell})')
            ws.cell(row=r, column=12, value=f'=IF(K{r}="","",Calibration_Data!${lb_slope_cell}*K{r}+Calibration_Data!${lb_int_cell})')

            ws.cell(row=r, column=13, value=f'=IF(OR(E{r}="",J{r}=""),"",$B$3+E{r}-J{r})')
            ws.cell(row=r, column=14, value=f'=IF(OR(H{r}="",L{r}=""),"",$B$3+H{r}-L{r})')
            ws.cell(row=r, column=15, value=f'=IF(OR(J{r}="",$J$6=""),"",$J$6-J{r})')
            ws.cell(row=r, column=16, value=f'=IF(OR(L{r}="",$L$6=""),"",$L$6-L{r})')
            ws.cell(row=r, column=17, value=f'=IF(OR(M{r}="",N{r}="",N{r}<=2),"",M{r}/N{r})')
            ws.cell(row=r, column=18, value=f'=IF(Q{r}="","",Q{r}*$D$3)')

            _style_range(ws, f"A{r}:R{r}", font=FONT_BODY)
            for inp_c in (3, 6, 9, 11):
                ws.cell(row=r, column=inp_c).fill = FILL_INPUT
                ws.cell(row=r, column=inp_c).number_format = "0.0"
            for f_c in (4, 5, 7, 8, 10, 12, 13, 14, 15, 16):
                ws.cell(row=r, column=f_c).fill = FILL_FORMULA
                ws.cell(row=r, column=f_c).number_format = "0.00"
            ws.cell(row=r, column=17).fill = FILL_FORMULA
            ws.cell(row=r, column=17).number_format = "0.0000"
            ws.cell(row=r, column=18).fill = FILL_FORMULA
            ws.cell(row=r, column=18).number_format = "0.0000"

        r_end = r_start + n_rows - 1

        # Regression & Final Density Result Summary Table
        sum_row = r_end + 2
        ws.merge_cells(start_row=sum_row, start_column=1, end_row=sum_row, end_column=4)
        ws.cell(row=sum_row, column=1, value="HARE'S APPARATUS GRAPH & DENSITY SUMMARY (H_w vs H_l)")
        _style_range(ws, f"A{sum_row}:D{sum_row}", font=FONT_HDR, fill=FILL_HEADER)

        reg_rows = [
            ("Regression Slope m (= rho_l / rho_w)", f"=IFERROR(SLOPE(M{r_start}:M{r_end},N{r_start}:N{r_end}),\"\")", "0.0000", "Relative Density (Specific Gravity)"),
            ("Regression Intercept c (cm)", f"=IFERROR(INTERCEPT(M{r_start}:M{r_end},N{r_start}:N{r_end}),\"\")", "0.000", "Should be ~0 cm"),
            ("Linearity R^2", f"=IFERROR(RSQ(M{r_start}:M{r_end},N{r_start}:N{r_end}),\"\")", "0.00000", "Closer to 1.00000 is better"),
            ("Std Error of H_w (cm)", f"=IFERROR(STEYX(M{r_start}:M{r_end},N{r_start}:N{r_end}),\"\")", "0.000", "Experimental column scatter"),
            ("Experimental CuSO4 Density (g/cm^3)", f"=IF(B{sum_row+1}=\"\",\"\",B{sum_row+1}*$D$3)", "0.0000", "m * rho_w"),
            ("Experimental CuSO4 Density (kg/m^3)", f"=IF(B{sum_row+5}=\"\",\"\",B{sum_row+5}*1000)", "0.0", "SI unit density"),
        ]
        for idx_r, (lbl, fml, fmt, note) in enumerate(reg_rows, start=1):
            rr = sum_row + idx_r
            ws.cell(row=rr, column=1, value=lbl).font = FONT_BOLD
            c_val = ws.cell(row=rr, column=2, value=fml)
            c_val.font = FONT_BOLD
            c_val.fill = FILL_ACCENT if idx_r in (1, 5) else FILL_FORMULA
            c_val.number_format = fmt
            ws.merge_cells(start_row=rr, start_column=3, end_row=rr, end_column=4)
            ws.cell(row=rr, column=3, value=note)
            _style_range(ws, f"A{rr}:D{rr}")

        # Main Scatter Chart: H_w (Y) vs H_l (X)
        chart1 = ScatterChart()
        chart1.title = "Hare's Apparatus Graph: Water Column H_w vs CuSO4 Column H_l"
        chart1.x_axis.title = "CuSO4 True Column Height H_l (cm)"
        chart1.y_axis.title = "Water True Column Height H_w (cm)"
        chart1.style = 2
        s_main = Series(
            Reference(ws, min_col=13, min_row=r_start, max_row=r_end),
            xvalues=Reference(ws, min_col=14, min_row=r_start, max_row=r_end),
            title="Measured H_w vs H_l",
        )
        s_main.marker.symbol = "circle"
        s_main.graphicalProperties.line.noFill = True
        s_main.trendline = Trendline(trendlineType="linear", dispEq=True, dispRSqr=True)
        chart1.series.append(s_main)
        chart1.width = 16
        chart1.height = 10.5
        ws.add_chart(chart1, f"F{sum_row}")

        # Second Chart: Tube Heights & Beaker Drops vs Trial #
        chart2 = LineChart()
        chart2.title = "Tube Column Heights (H_w, H_l) Across Syringe Steps"
        chart2.x_axis.title = "Trial #"
        chart2.y_axis.title = "Height (cm)"
        chart2.style = 2
        chart2.add_data(Reference(ws, min_col=13, max_col=14, min_row=hdr_row, max_row=r_end), titles_from_data=True)
        chart2.set_categories(Reference(ws, min_col=1, min_row=r_start, max_row=r_end))
        chart2.width = 15
        chart2.height = 10.5
        ws.add_chart(chart2, f"M{sum_row}")

        widths = [9, 24, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 17, 17, 13, 13, 13, 15]
        for ci, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(ci)].width = w

    build_daq_sheet("Hare_Practical_DAQ", "HARE'S APPARATUS AUTOMATION — PRACTICAL DAQ & GRAPH (WORKED EXAMPLE)", data["trials"], is_blank=False)
    build_daq_sheet("Blank_Live_Template", "HARE'S APPARATUS AUTOMATION — BLANK LIVE LAB TEMPLATE", [], is_blank=True)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out_path))
    return str(out_path)


if __name__ == "__main__":
    p = Path(__file__).resolve().parent / "Hare_Apparatus_DAQ_Practical.xlsx"
    saved = build_hare_workbook(p)
    print("Saved:", saved)
