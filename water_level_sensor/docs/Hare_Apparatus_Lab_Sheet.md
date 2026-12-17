# LABORATORY MANUAL & REBUILD SHEET
## Automated Hare’s Apparatus: Capacitive Liquid-Level Data Acquisition (Arduino Uno)

**Course:** PH 3039 — Data Acquisition Laboratory  
**Target Time:** 90–120 minutes (Build, Calibrate, Run & Analyze)  
**Prerequisite:** Basic breadboard wiring, Arduino IDE / Python 3, Excel  

---

## 1. Learning Objectives
By completing this practical sheet, anyone should be able to:
1. Construct a working **Hare’s apparatus** with two $80\text{ cm}$ ($5\text{ mm}$ OD) vertical tubes, T-tube syringe manifold, and two identical supply beakers equipped with non-contact external copper-strip capacitive sensors.
2. Wire an **RC charging & hardware comparator circuit** to an Arduino Uno (using either **Option A: 2-Tube Internal Analog Comparator** or **Option B: 4-Sensor External `LM339` + Pin-Change Interrupts**).
3. Upload the DAQ firmware, calibrate each sensor independently via the localhost GUI (`http://127.0.0.1:8765`), and store calibration constants in EEPROM.
4. Acquire equilibrium syringe-suction data, export to Excel (`Hare_Apparatus_DAQ_Practical.xlsx`), plot $H_w\text{ vs. }H_l$, and determine the density of $\text{CuSO}_4$ solution with uncertainty.

---

## 2. Pre-Lab Theory & Key Equations

When air is sucked out of the T-tube manifold with the syringe ($P_{\text{top}} < P_{\text{atm}}$), the liquid columns rise until hydrostatic equilibrium:

$$P_{\text{atm}} - P_{\text{top}} = \rho_w \, g \, H_w = \rho_l \, g \, H_l \implies H_w = \left(\frac{\rho_l}{\rho_w}\right) H_l$$

Using the **tube zero-mark** ($y_0\text{ cm}$ above the beaker inner bottom) and **beaker bottom ($0\text{ cm}$)** references:

$$H_w = \bigl(y_0 + h_w(t)\bigr) - h_w(b), \qquad H_l = \bigl(y_0 + h_l(t)\bigr) - h_l(b)$$

- **RC Timing to Capacitance:**
  - Option A (`0.5 Vcc = 2.50 V` threshold): $C\,(\text{pF}) = \dfrac{t\,(\mu\text{s})}{R_c\,(\text{M}\Omega) \cdot \ln(2)}$, $\ln(2) \approx 0.69315$
  - Option B (`2/3 Vcc = 3.33 V` threshold): $C\,(\text{pF}) = \dfrac{t\,(\mu\text{s})}{R_c\,(\text{M}\Omega) \cdot \ln(3)}$, $\ln(3) \approx 1.09861$
- **Timer1 Conversion ($16\text{ MHz}$ Uno):** $t\,(\mu\text{s}) = \text{Ticks} \times 0.0625$

![Apparatus Sensor Geometry and DAQ Options](figures/fig3_circuit_and_apparatus.png)

---

## 3. Bill of Materials (BOM)

| Qty | Component | Specification / Notes |
| :---: | :--- | :--- |
| 1 | **Arduino Uno** + USB cable | ATmega328P ($5\text{ V}$, $16\text{ MHz}$) |
| 2 | **Transparent Tubes** | $80\text{ cm}$ long, $5\text{ mm}$ OD (glass or rigid clear plastic) |
| 2 | **Identical Beakers** | Same diameter & height (e.g., $50\text{ mL}$ tall narrow beaker, $10\text{ cm}$ tall) |
| 1 roll | **Adhesive Copper Foil Tape** | $3\text{–}5\text{ mm}$ wide (for opposite tube strips & side-by-side beaker strips) |
| 1 roll | **Clear Packing / Insulating Tape** | To seal copper strips against water spills/condensation |
| 1 | **T-Tube + Flexible Tubing + Syringe** | $20\text{–}60\text{ mL}$ syringe + airtight silicone tubing + T-connector |
| 1 | **Vertical Supporter Stand + Ruler** | Rigid board/stand with $0\text{–}80\text{ cm}$ scale |
| 2–4 | **Charging Resistors $R_c$** | **$220\text{ k}\Omega$** (2 for Option A, 4 for Option B; $470\text{ k}\Omega$ also works) |
| 2 | **Reference Divider Resistors** | Option A: `10 kΩ + 10 kΩ` (`2.50 V`); Option B: `10 kΩ + 20 kΩ` (`3.33 V`) |
| 1 | **100 nF Ceramic Capacitor** | Optional noise filter on $V_{\text{ref}}$ node to `GND` |
| 1 *(Opt B)* | **Quad Comparator IC (`LM339`)** + 4× `10 kΩ` pull-ups | Required **only** for Option B (4 simultaneous sensors) |
| — | **Test Liquids** | Tap/Distilled Water + $\text{CuSO}_4$ aqueous solution (~200 mL each) |

---

## 4. Mechanical & Sensor Construction Guide

1. **Mount Tube Copper Strips:**
   - Clean the outside of both $80\text{ cm} \times 5\text{ mm}$ tubes.
   - Stick two copper strips lengthwise on **exact opposite sides** of each tube (*under tube* and *on the tube*) from `5 cm` above the bottom end up to the top (`~75 cm` strip length).
   - **Critical Check:** Ensure the two strips have a clean gap on both sides and **never touch each other**. Solder short lead wires to the strips and wrap clear insulating tape over the entire strip length so moisture cannot bridge them.
2. **Mount Beaker Copper Strips:**
   - On the outer wall of each identical beaker, stick **two vertical copper strips side-by-side** ($2\text{–}3\text{ mm}$ gap between them) starting flush with the **beaker bottom (`0.0 cm`)** up to the rim. Seal with clear tape.
3. **Assemble Supporter Board & Zero Reference:**
   - Fix both tubes vertically onto the supporter board with a $0\text{–}80\text{ cm}$ scale beside them.
   - Mark one clear horizontal **`0 height`** line across both tubes just above the beaker rims.
   - Measure and record **$y_0$** = vertical distance from the **beaker inner bottom (`0 cm`)** up to the **tube `0 height` mark** (e.g., $y_0 = 8.00\text{ cm}$).
4. **Assemble Vacuum Manifold:**
   - Join the top ends of both tubes to the **T-tube** and connect the middle branch to the **syringe** using snug tubing (test that pulling the syringe holds vacuum without leaking).
5. **Fill Beakers Equally:**
   - Place both beakers side-by-side beneath the tubes (leave $\ge 1\text{–}2\text{ cm}$ gap between beakers).
   - Pour **Water** into the Left Beaker and **$\text{CuSO}_4$ solution** into the Right Beaker to the **exact same starting height** (e.g., $h_{b0} = 6.50\text{ cm}$), with tube ends dipping $\sim 2\text{ cm}$ above the beaker bottoms.

---

## 5. Circuit Wiring Diagrams

### Option A: Dual-Tube Setup (Recommended First Test — No External IC Needed)
Measures **Tube 1 (`h_w(t)`)** and **Tube 2 (`h_l(t)`)** simultaneously using the Arduino Uno's built-in Analog Comparator (`AIN0/ACME`).

| Arduino Uno Pin | Connect To |
| :--- | :--- |
| **`D6` (`AIN0 +`)** | Midpoint of `5V → 10 kΩ → D6 → 10 kΩ → GND` (`2.50 V`) + optional `100 nF` to `GND` |
| **`A0` (Tube 1 — Water)** | `5V → 220 kΩ → A0` **AND** Water Tube Strip A *(Water Tube Strip B → `GND`)* |
| **`A1` (Tube 2 — $\text{CuSO}_4$)** | `5V → 220 kΩ → A1` **AND** $\text{CuSO}_4$ Tube Strip A *($\text{CuSO}_4$ Tube Strip B → `GND`)* |

> **Breadboard Check:** Verify your breadboard's red `+5V` rail does not have a split gap in the middle!

### Option B: Full 4-Sensor Setup (2 Tubes + 2 Beakers Simultaneously via `LM339` + `PCINT0`)
Use this when automating all 4 sensors simultaneously (`V_ref = 2/3 Vcc = 3.33 V`):

| Arduino Pin | Role | Wiring |
| :--- | :--- | :--- |
| **`D3`** | Switched `V_ref` (`2/3 Vcc`) | `D3 → 10 kΩ → V_ref → 20 kΩ → GND` (connect `V_ref` to `IN-` of all 4 `LM339` comparators) |
| **`D4`..`D7`** | 4 Charge Pins (`S1..S4`) | `D4 → 220 kΩ → S1 (CMP1 IN+)`; `D5 → S2`; `D6 → S3`; `D7 → S4` *(all Strip B → `GND`)* |
| **`D8`..`D11`** | 4 Interrupt Inputs (`PCINT0..3`) | `CMP1 OUT → D8`; `CMP2 OUT → D9`; `CMP3 OUT → D10`; `CMP4 OUT → D11` *(each with `4.7k–10k` pull-up to `+5V`)* |
| **IC Power** | `LM339` (14-pin DIP) | **`Pin 3 = +5V`**, **`Pin 12 = GND`** *(Note: `LM393` 8-pin uses `Pin 8 = +5V`, `Pin 4 = GND`)* |

---

## 6. Software Setup & Localhost DAQ Launch

1. **Upload Firmware:**
   - Open `water_level_sensor/firmware/water_level_rc_comparator/water_level_rc_comparator.ino` in Arduino IDE, select **Board: Arduino Uno** and your **COM port** (e.g., `COM7`), and click **Upload** *(or click **Upload Firmware** inside the localhost GUI)*.
2. **Start Localhost DAQ Server:**
   ```powershell
   C:\Users\MSI\AppData\Local\Programs\Python\Python315\python.exe "c:\Users\MSI\Desktop\OL Maths\Grade 10\water_level_sensor\server.py"
   ```
   *(Requires `pyserial`, `numpy`, `openpyxl`.)*
3. **Open Browser GUI:** Go to **`http://127.0.0.1:8765`**, select your COM port, and click **Connect**. Verify status badges turn green (`OK (100)`).

---

## 7. Step-by-Step Calibration Protocol

**Safety & Accuracy Rule:** Calibrate **Water** and **$\text{CuSO}_4$** channels separately (`Tube Length = 80 cm`, `R = 0.22 MΩ`). Keep hands away from copper strips while capturing!

1. **Dry Zero (`0.0 cm`):** With tubes completely dry, select **Tube 1**, enter `0` cm, and click **Capture Point** (averages 15 bursts = 1,500 cycles). Record ticks in Table 1A.
2. **Tube Calibration (`10, 20, 30, 40, 50, 60, 70 cm`):** Slowly draw/fill water to each marked height along the tube ruler, wait `3 s` for meniscus stabilization, enter the true `cm`, and click **Capture Point**. Repeat for **Tube 2 ($\text{CuSO}_4$)** in Table 1B.
3. **Beaker Calibration (`0, 2, 4, 6, 8 cm`):** Starting with empty dry beakers (`0 cm`), add water in `2.0 cm` height increments measured from the **beaker inner bottom**, capturing ticks at each step (Tables 1C & 1D).
4. **Save Calibration:** Check $R^2 \ge 0.995$ in **Calibration Studio** and click **Save Both Tubes to EEPROM**.

---

## 8. Practical Data Acquisition Procedure (Hare’s Run)

1. Open the **Hare’s Apparatus Practical** tab at `http://127.0.0.1:8765`.
2. Enter your measured **$y_0$** (`cm`), initial equal beaker height **$h_{b0}$** (`cm`), and water density **$\rho_w$** (`0.9980 g/cm³` at room temp) and click **Update Parameters**.
3. **Trial 0 (Baseline):** With both beakers at $h_{b0}$ and the syringe at initial priming (menisci near the `0` mark), wait `3 s` and click **Capture Syringe Step**.
4. **Trials 1–10 (Suction Steps):**
   - Pull the syringe plunger slowly to raise the water column by ~`6–7 cm`.
   - Hold the plunger steady (or clamp the tube) and wait **`3–5 s`** for menisci to settle completely.
   - *(In 2-channel mode, read/enter current beaker heights $h_w(b), h_l(b)$ if they shifted; in 4-channel mode they log automatically.)*
   - Click **Capture Syringe Step**. Repeat up to `~65–70 cm` (`10` steps total).
5. **Export Excel Graph:** Click **Export Practical Excel (.xlsx)** (or open `Hare_Apparatus_DAQ_Practical.xlsx` → **`Blank_Live_Template`** sheet and paste your raw `Ticks`).

---

## 9. Printable Blank Data Tables

### Table 1: Sensor Calibration Record (`R_c = ______ MΩ`)
| Tube Height (cm) | Water Tube `Ticks_w(t)` | Water Tube `Cap (pF)` | $\text{CuSO}_4$ Tube `Ticks_l(t)` | $\text{CuSO}_4$ Tube `Cap (pF)` | | Beaker Height (cm) | Water Beaker `Ticks_w(b)` | $\text{CuSO}_4$ Beaker `Ticks_l(b)` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `0.0` | | | | | | `0.0` | | |
| `10.0` | | | | | | `2.0` | | |
| `20.0` | | | | | | `4.0` | | |
| `30.0` | | | | | | `6.0` | | |
| `40.0` | | | | | | `8.0` | | |
| `50.0` | | | | | | **Slope** | | |
| `60.0` | | | | | | **Intercept** | | |
| `70.0` | | | | | | **$R^2$** | | |

### Table 2: Hare’s Apparatus Practical DAQ Sheet
*(Constants: $y_0 = \text{______ cm}$, $h_{b0} = \text{______ cm}$, $\rho_w = \text{______ g/cm}^3$)*

| Trial | Syringe Step | $h_w(t)$ (cm) | $h_l(t)$ (cm) | $h_w(b)$ (cm) | $h_l(b)$ (cm) | $H_w = y_0 + h_w(t) - h_w(b)$ | $H_l = y_0 + h_l(t) - h_l(b)$ | $H_w / H_l$ |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 0 | Baseline | | | | | | | — |
| 1 | Step 1 | | | | | | | |
| 2 | Step 2 | | | | | | | |
| 3 | Step 3 | | | | | | | |
| 4 | Step 4 | | | | | | | |
| 5 | Step 5 | | | | | | | |
| 6 | Step 6 | | | | | | | |
| 7 | Step 7 | | | | | | | |
| 8 | Step 8 | | | | | | | |
| 9 | Step 9 | | | | | | | |
| 10 | Step 10 | | | | | | | |

---

## 10. Graph & Calculation Worksheet
1. **Plot Graph:** Plot **$H_w$ (cm)** on the **Y-axis** vs. **$H_l$ (cm)** on the **X-axis**.
2. **Fit Linear Trendline:** Compute OLS slope $m = \dfrac{\sum (H_{l,i} - \bar{H}_l)(H_{w,i} - \bar{H}_w)}{\sum (H_{l,i} - \bar{H}_l)^2}$, intercept $c$, and $R^2$.
3. **Calculate Density & Uncertainty:**
   - Relative Density (Specific Gravity): $S_l = m = \text{____________}$
   - Experimental Density: $\rho_l = m \times \rho_w = \text{____________ g/cm}^3$ ($\text{____________ kg/m}^3$)
   - Slope Standard Error (`SE_m`): $\sigma_m = \dfrac{\text{STEYX}(H_w, H_l)}{\sqrt{\sum (H_{l,i} - \bar{H}_l)^2}} = \text{____________}$
   - Final Result: $\rho_{\text{CuSO}_4} = \text{______} \pm \text{______ g/cm}^3$

---

## 11. Troubleshooting Quick Reference

| Symptom / Status | Likely Cause | Fix |
| :--- | :--- | :--- |
| **`ERR_TIMEOUT`** (`ax_mv ≈ 1160 mV`) | `5V` not reaching `A0`/`A1` via `220 kΩ`, or breadboard power rail split gap | Bridge breadboard `+` rail gap; re-seat `220 kΩ` from `5V` to `A0`/`A1` |
| **`ERR_TIMEOUT`** (`20.45 ms` / unstable) | Water drop or wet tape bridging Strip A & Strip B (`R_leak <= R_c`) | Dry tube exterior completely; seal copper strips with clear tape |
| **`ERR_VREF_OR_HIGH`** (`D6/D7` mode) | Reference divider floating or near `0 V` | Re-seat `10 kΩ + 10 kΩ` divider on `D6` (Option A) or `D7` (single-tube) |
| **`ERR_ALREADY_HIGH`** (`LM339` mode) | `IN+`/`IN-` swapped, `LM339` unpowered, or missing `D3` `V_ref` | Check `LM339 Pin 3=+5V, Pin 12=GND`; put sensor on `IN+`, `V_ref` on `IN-` |
| **Serial `Access is denied`** | Arduino IDE Serial Monitor or another Python script holds COM port | Close Serial Monitor / other scripts, then click **Connect** |

---

## 12. Pre-Submission Checklist
- [ ] Both tubes and beakers dry-tested and insulated; `y_0` and `h_b0` recorded.
- [ ] All 4 sensors calibrated separately ($R^2 \ge 0.995$) and saved to EEPROM.
- [ ] Trial 0 + 10 equilibrium suction steps recorded with $3\text{–}5\text{ s}$ settling time.
- [ ] Excel workbook (`Hare_Apparatus_DAQ_Practical.xlsx`) plotted with trendline equation, $R^2$, and beaker-corrected $H_w, H_l$.
- [ ] Final $\rho_{\text{CuSO}_4} \pm \sigma_\rho$ reported with physical error discussion.
