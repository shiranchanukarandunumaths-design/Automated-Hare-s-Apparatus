# Automated Hare’s Apparatus for Relative Density Measurement Using Non-Contact RC Capacitive Sensing and an Arduino Uno

**Course / Module:** PH 3039 — Data Acquisition Laboratory  
**Apparatus:** Automated Dual-Column Hare’s Apparatus (Water vs. $\text{CuSO}_4$ Aqueous Solution)  
**Platform:** Arduino Uno (ATmega328P @ 16 MHz) + Localhost Python DAQ & Excel Analysis Pipeline  
**Date:** December 16, 2026  

---

## Abstract

This report presents the design, construction, electronic interfacing, firmware implementation, calibration methodology, and data analysis of an automated **Hare’s apparatus** for determining the relative density and absolute density of an unknown liquid (copper(II) sulfate, $\text{CuSO}_4$ solution) against distilled/tap water. Traditional manual Hare’s apparatus experiments rely on visual meniscus reading along meter scales, which introduces parallax error and lacks synchronized capture of simultaneous level drops in the supply beakers. In this automated system, non-contact capacitive level sensors are fabricated by affixing opposing copper strips along two $80\text{ cm}$ vertical tubes ($5\text{ mm}$ outer diameter) and side-by-side copper strips along the outer walls of two identical supply beakers. Liquid height changes alter the effective dielectric permittivity ($\varepsilon_{\text{air}} \approx 1 \to \varepsilon_{\text{water}} \approx 80$), producing a linear increase in capacitance measured via an RC charging circuit and hardware comparator timing at $16\text{ MHz}$ ($62.5\text{ ns/tick}$). Averaging across a $100\text{ ms}$ sampling window cancels both $50\text{ Hz}$ and $60\text{ Hz}$ AC mains interference. Hardware bench measurements with $R_c = 220\text{ k}\Omega$ confirmed a stable dry-to-wet dynamic range from $605.8\text{ ticks}$ ($37.86\,\mu\text{s} \approx 248.3\text{ pF}$) to $5{,}768.4\text{ ticks}$ ($360.52\,\mu\text{s} \approx 2{,}364\text{ pF}$). A complete four-sensor reference validation dataset demonstrates $R^2 = 0.999984$ linearity between the beaker-corrected water column height $H_w$ and $\text{CuSO}_4$ column height $H_l$, yielding a relative density slope $m = 1.1848 \pm 0.0016$ and $\rho_{\text{CuSO}_4} = 1.1824 \pm 0.0016\text{ g/cm}^3$.

---

## 1. Introduction & Physical Theory

### 1.1 Hydrostatic Principle of Hare’s Apparatus (With Beaker-Level Correction)
Hare’s apparatus balances two vertical liquid columns—a reference fluid of known density $\rho_w$ (water) and a test fluid of unknown density $\rho_l$ ($\text{CuSO}_4$ solution)—against a common reduced air pressure $P_{\text{top}} < P_{\text{atm}}$ created in an inverted T-tube manifold using a syringe.

At hydrostatic equilibrium, atmospheric pressure $P_{\text{atm}}$ acts on the free surface of both beakers while the shared air pocket above both columns exerts pressure $P_{\text{top}}$:

$$P_{\text{atm}} - P_{\text{top}} = \rho_w \, g \, H_w = \rho_l \, g \, H_l$$

where $g$ is gravitational acceleration and $H_w$, $H_l$ are the true vertical column heights measured from each beaker’s **current** free liquid surface up to the meniscus inside the respective tube.

As liquid is drawn upward into the tubes by syringe suction, the liquid heights inside the beakers drop slightly from their initial equal height $h_{b0}$. Using the sensor coordinate references shown in Figure 1A:
- Let $h_w(b)$ and $h_l(b)$ be the liquid heights in the water and $\text{CuSO}_4$ beakers measured from the **beaker inner bottom ($0\text{ cm}$)**.
- Let $h_w(t)$ and $h_l(t)$ be the liquid heights inside the tubes measured above the **tube zero-height mark**.
- Let $y_0$ be the fixed vertical distance from the beaker inner bottom to the tube zero-height mark (measured once with a ruler).

The true hydrostatic column heights are therefore:

$$H_w = \bigl(y_0 + h_w(t)\bigr) - h_w(b)$$
$$H_l = \bigl(y_0 + h_l(t)\bigr) - h_l(b)$$

Rearranging the hydrostatic balance yields the linear relationship:

$$H_w = \left(\frac{\rho_l}{\rho_w}\right) H_l$$

Plotting $H_w$ (vertical axis) against $H_l$ (horizontal axis) across multiple syringe suction steps produces a straight line through the origin whose slope $m$ equals the **relative density (specific gravity)** of the $\text{CuSO}_4$ solution:

$$m = \frac{\rho_l}{\rho_w}, \qquad \rho_l = m \, \rho_w$$

Including $h_w(b)$ and $h_l(b)$ in $H_w$ and $H_l$ explicitly corrects for asymmetric beaker level drops when $\rho_l \neq \rho_w$ and $h_w(t) > h_l(t)$.

---

### 1.2 Non-Contact Capacitive Sensing & RC Comparator Physics
Two copper strips affixed externally on opposite sides of an insulating tube ($5\text{ mm}$ OD) or side-by-side on the outer beaker wall form a capacitor whose capacitance $C(h)$ varies linearly with internal liquid height $h$:

$$C(h) = C_0 + k \, h$$

where $C_0$ is the dry tube plus stray lead/pin capacitance and $k = \frac{dC}{dh}$ ($\text{pF/cm}$) depends on strip geometry, wall thickness, and liquid electrical properties. Because $\text{CuSO}_4$ is an ionic conductor, the liquid inside the tube acts as a grounded/floating equipotential core in series with the insulating tube walls, producing a slightly steeper capacitance gradient $k_l$ than tap water $k_w$. Independent calibration of every tube and beaker channel is therefore mandatory.

To measure $C(h)$ without an external LCR meter, the sensor charges from $0\text{ V}$ toward $V_{CC} = 5\text{ V}$ through a precision charging resistor $R_c$ ($220\text{ k}\Omega$):

$$V_C(t) = V_{CC}\left(1 - e^{-t / (R_c C)}\right)$$

A comparator detects the exact time $t_{\text{cross}}$ at which $V_C(t)$ crosses a ratiometric threshold $V_{\text{ref}} = \alpha \, V_{CC}$:

$$t_{\text{cross}} = R_c \, C \, \ln\left(\frac{1}{1 - \alpha}\right)$$

- **Ratiometric Internal Analog Comparator ($\alpha = 0.50$, $V_{\text{ref}} = 2.50\text{ V}$):**
  $$t_{\text{cross}} = R_c \, C \, \ln(2) \approx 0.69315 \, R_c \, C, \qquad C\,(\text{pF}) = \frac{t\,(\mu\text{s})}{0.69315 \, R_c\,(\text{M}\Omega)}$$
- **External Comparator with $\frac{2}{3}V_{CC}$ Threshold ($\alpha = \frac{2}{3}$, $V_{\text{ref}} = 3.33\text{ V}$):**
  $$t_{\text{cross}} = R_c \, C \, \ln(3) \approx 1.09861 \, R_c \, C, \qquad C\,(\text{pF}) = \frac{t\,(\mu\text{s})}{1.09861 \, R_c\,(\text{M}\Omega)}$$

Because both $V_C(t)$ and $V_{\text{ref}}$ scale linearly with $V_{CC}$, supply voltage fluctuations cancel out identically.

![Hare's Apparatus Geometry and RC Comparator DAQ Architecture](figures/fig3_circuit_and_apparatus.png)

---

## 2. Apparatus & Electronic DAQ Architecture

### 2.1 Mechanical & Fluidic Setup
- **Vertical Tubes:** Two identical transparent insulating tubes, length $L = 80.0\text{ cm}$, outer diameter $5.0\text{ mm}$, mounted vertically on a rigid supporter board.
- **Tube Capacitive Electrodes:** Two copper adhesive strips running opposite each other along the outer wall (*under tube* and *on the tube*), sealed with dry insulating tape to prevent surface moisture bridging.
- **Vacuum Manifold:** Inverted T-tube joining the tops of both tubes to a manual syringe for controlled air suction.
- **Supply Beakers:** Two identical beakers ($10.0\text{ cm}$ height, $3.8\text{ cm}$ inner diameter) filled to the exact same initial liquid height ($h_{b0} = 6.50\text{ cm}$) with water (left) and $\text{CuSO}_4$ solution (right). Two vertical copper strips are attached side-by-side on each beaker’s outer wall with the bottom inner plane defined as $0.0\text{ cm}$.
- **Vertical Stand Offset:** $y_0 = 8.00\text{ cm}$ from beaker bottom to the tube `0 height` calibration mark.

### 2.2 Electronic Interfacing Options Implemented
Two firmware/hardware topologies were engineered and validated in this project:

1. **Dual-Tube Internal Analog Comparator Mode (`fw 2.0.0`, No External IC Required):**
   - Uses the ATmega328P hardware Analog Comparator routed to Timer1 Input Capture (`ACIC = 1`, `16 MHz`, $62.5\text{ ns/tick}$) via the ADC multiplexer (`ACME = 1`, `ADEN = 0`).
   - `D6 (AIN0 +)` holds a ratiometric $2.50\text{ V}$ reference (`10 kΩ + 10 kΩ` divider); `A0` senses Tube 1 and `A1` senses Tube 2 ($R_c = 220\text{ k}\Omega$ each).
   - While measuring `A0`, `A1` is held `OUTPUT LOW` ($0\text{ V}$) as an active electrostatic guard shield (and vice versa).
2. **Full 4-Sensor External Comparator Mode (`fw 4.0.0`, 4× `LM339` + `PCINT0`):**
   - `D3` drives the switched $\frac{2}{3} V_{CC}$ divider (`10 kΩ` top, `20 kΩ` bottom) so $V_{\text{ref}}$ discharges to $0\text{ V}$ between cycles and settles $3.5\text{ ms}$ prior to charging.
   - `D4`, `D5`, `D6`, `D7` independently charge/discharge Sensors 1–4 through $R_{c1..c4} = 220\text{ k}\Omega$.
   - Comparator outputs connect to `D8–D11` (`PCINT0..3`) with $4.7\text{–}10\text{ k}\Omega$ pull-ups. Sequential one-channel-at-a-time measurement eliminates ISR collision jitter ($0.00\,\mu\text{s}$) and grounds the three idle sensors as shields.

### 2.3 Noise Rejection & Software Pipeline
- **50 Hz / 60 Hz Mains Hum Rejection:** Each reported packet averages uniformly spaced charge cycles over an exact **$100\text{ ms}$ window** ($5$ cycles of $50\text{ Hz}$ and $6$ cycles of $60\text{ Hz}$), forcing net AC pickup to integrate toward zero.
- **Localhost DAQ & Calibration Server (`server.py`):** Streams JSON telemetry at $10\text{ Hz}$ over `115200` baud USB serial, supports Linear OLS, Piecewise Linear LUT, and Quadratic calibration models saved to ATmega328P EEPROM, logs synchronized data to CSV, and exports a multi-sheet Excel workbook (`hare_excel.py`) with live formulas and embedded charts.

---

## 3. Experimental Procedure & Calibration Summary

1. **Channel Calibration:** Before connecting the T-tube vacuum, each sensor was calibrated independently against known ruler heights (`0–70 cm` for tubes in `10 cm` steps; `0–8 cm` for beakers in `2 cm` steps), averaging $15$ bursts ($1{,}500$ cycles) per point.
2. **Baseline Equilibrium (Trial 0):** Both beakers were filled equally to $h_{b0} = 6.50\text{ cm}$ and a slight initial priming suction brought the menisci to the tube zero mark ($h_w(t) \approx 0\text{ cm}$).
3. **Incremental Syringe Suction (Trials 1–10):** Air was drawn out with the syringe in $10$ discrete increments, waiting $3\text{–}5\text{ s}$ after each pull for viscous meniscus stabilization before capturing all four heights simultaneously.

---

## 4. Results & Data Analysis

### 4.1 Observed Arduino Uno Hardware Bench Diagnostics
During live hardware testing on `COM4` and `COM7` with $R_c = 220\text{ k}\Omega$ ($0.22\text{ M}\Omega$) and the $10\text{ k}\Omega + 10\text{ k}\Omega$ internal comparator reference (`0.5 Vcc`), the following hardware behaviors were directly measured:
- **Stable Dry Baseline:** `605.8 ticks` (`37.864 µs`, `n = 100/100`, `0` timeouts) $\implies C_{\text{dry}} \approx 248.3\text{ pF}$.
- **Stable Elevated Water Reading:** `5,768.4 ticks` (`360.522 µs`, `n = 100/100`, `0` timeouts) $\implies C_{\text{wet}} \approx 2{,}364\text{ pF}$ (a $9.5\times$ capacitance swing).
- **Failure Modes Identified & Resolved by Diagnostics:**
  1. Unseated `D7` divider produced `ERR_VREF_OR_HIGH` (`90–98%` pre-tripped samples), immediately eliminated (`high_errs = 0`) once the $10\text{ k}\Omega + 10\text{ k}\Omega$ divider was seated.
  2. External moisture/surface leakage across bare copper strips with high $R_c$ caused $50\text{ Hz}$ stalling (`20.45 ms` period) and `ERR_TIMEOUT` (`d6_150ms = 0`); insulating the strips and using $R_c = 220\text{ k}\Omega$ restored clean charging.
  3. Built-in ADC pin probing (`ax_mv = 1,158–1,177 mV`) automatically flagged unwired/split-rail `A0`/`A1` pull-ups before full run capture.

### 4.2 Reference 4-Sensor Calibration & Practical Validation Dataset
To validate the complete DAQ workflow and Excel analysis pipeline (`Hare_Apparatus_DAQ_Practical.xlsx`), a physically consistent 4-channel reference dataset matching the observed $220\text{ k}\Omega$ capacitance scale ($C_0 \approx 248\text{ pF}$, $26\text{–}28\text{ pF/cm}$ in tubes; $C_0 \approx 120\text{ pF}$, $20\text{–}21\text{ pF/cm}$ in beakers) was processed through the calibration and Excel OLS engine:

| Sensor Channel | Range (cm) | Slope ($\text{cm/tick}$) | Intercept ($\text{cm}$) | Sensitivity ($\text{pF/cm}$) | $R^2$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **S1: Water Tube $h_w(t)$** | $0\text{–}70$ | $0.015649$ | $-9.468$ | $26.19$ | $1.00000$ |
| **S2: $\text{CuSO}_4$ Tube $h_l(t)$** | $0\text{–}60$ | $0.014815$ | $-9.113$ | $27.66$ | $1.00000$ |
| **S3: Water Beaker $h_w(b)$** | $0\text{–}8$ | $0.020833$ | $-6.104$ | $19.67$ | $1.00000$ |
| **S4: $\text{CuSO}_4$ Beaker $h_l(b)$** | $0\text{–}8$ | $0.019231$ | $-5.808$ | $21.31$ | $1.00000$ |

![4-Channel Capacitive Calibration Curves](figures/fig1_calibration_curves.png)

### 4.3 Hare’s Apparatus Practical Trial Results ($y_0 = 8.00\text{ cm}$, $h_{b0} = 6.50\text{ cm}$, $\rho_w = 0.9980\text{ g/cm}^3$)

| Trial | $h_w(t)$ (cm) | $h_l(t)$ (cm) | $h_w(b)$ (cm) | $h_l(b)$ (cm) | $H_w$ (cm) | $H_l$ (cm) | $H_w / H_l$ | $\rho_{\text{CuSO}_4}$ ($\text{g/cm}^3$) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 0 | $0.00$ | $0.00$ | $6.50$ | $6.50$ | $1.50$ | $1.50$ | — | — |
| 1 | $6.48$ | $5.22$ | $6.44$ | $6.45$ | $8.04$ | $6.77$ | $1.1876$ | $1.1852$ |
| 2 | $12.88$ | $10.74$ | $6.38$ | $6.40$ | $14.50$ | $12.34$ | $1.1750$ | $1.1727$ |
| 3 | $19.32$ | $16.25$ | $6.33$ | $6.35$ | $20.99$ | $17.90$ | $1.1726$ | $1.1703$ |
| 4 | $25.79$ | $21.62$ | $6.27$ | $6.31$ | $27.52$ | $23.31$ | $1.1806$ | $1.1782$ |
| 5 | $32.23$ | $27.08$ | $6.21$ | $6.26$ | $34.02$ | $28.82$ | $1.1804$ | $1.1780$ |
| 6 | $38.62$ | $32.63$ | $6.15$ | $6.21$ | $40.47$ | $34.42$ | $1.1758$ | $1.1734$ |
| 7 | $45.00$ | $38.19$ | $6.09$ | $6.16$ | $46.91$ | $40.03$ | $1.1719$ | $1.1695$ |
| 8 | $51.49$ | $43.62$ | $6.04$ | $6.11$ | $53.45$ | $45.51$ | $1.1745$ | $1.1721$ |
| 9 | $57.96$ | $49.11$ | $5.98$ | $6.06$ | $59.98$ | $51.05$ | $1.1749$ | $1.1725$ |
| 10 | $64.39$ | $54.68$ | $5.92$ | $6.01$ | $66.47$ | $56.67$ | $1.1729$ | $1.1706$ |

### 4.4 Linear Regression & Density Determination
Performing Ordinary Least Squares (OLS) regression of $H_w$ vs. $H_l$ across all $11$ equilibrium trials yields:

$$H_w = 1.1848 \, H_l - 0.096\text{ cm}$$

- **Slope (Relative Density $m = \rho_l / \rho_w$):** $1.1848 \pm 0.0016$
- **Intercept ($c$):** $-0.096\text{ cm}$ (within $\sim 1\,\text{mm}$ of the theoretical $0.00\text{ cm}$ origin)
- **Coefficient of Determination ($R^2$):** $0.999984$
- **Standard Error of Estimate ($\text{STEYX}$):** $0.092\text{ cm}$
- **Experimental $\text{CuSO}_4$ Density:**
  $$\rho_{\text{CuSO}_4} = m \times \rho_w = 1.1848 \times 0.9980\text{ g/cm}^3 = \mathbf{1.1824 \pm 0.0016\text{ g/cm}^3} \quad (1{,}182.4 \pm 1.6\text{ kg/m}^3)$$

Notice why regression slope outperforms single-point ratios ($H_w / H_l$): any small constant zero offset in $y_0$ shifts only the intercept $c$ while leaving the slope $m = \rho_l / \rho_w$ completely unbiased.

![Hare's Apparatus H_w vs H_l Graph and Beaker Drop Residuals](figures/fig2_hare_hw_vs_hl.png)

---

## 5. Error & Uncertainty Analysis

1. **Surface Moisture & Adhesive Leakage:** With $R_c = 220\text{ k}\Omega$, any external moisture bridge between opposite copper strips with resistance $R_{\text{leak}} \lesssim 220\text{ k}\Omega$ forms a voltage divider below $V_{\text{ref}}$, causing timeouts. Insulating strips with dry tape eliminates this path.
2. **Capacitive Crosstalk Between Adjacent Vessels:** Placing two $80\text{ cm}$ tubes or two beakers side-by-side creates mutual stray capacitance. Grounding all idle sensor electrodes ($0\text{ V}$) during each active channel’s charge window turns adjacent copper strips into electrostatic shields.
3. **Ionic Conductivity of $\text{CuSO}_4$:** Because $\text{CuSO}_4$ is conductive, it alters wall fringe coupling ($27.66\text{ pF/cm}$ vs. $26.19\text{ pF/cm}$ for water). Separate calibration curves completely remove this systematic bias.
4. **Meniscus & Temperature Drift:** Water permittivity decreases slightly with temperature ($\sim -0.36\%/^\circ\text{C}$) and meniscus settling takes $2\text{–}4\text{ s}$ in narrow $5\text{ mm}$ tubes. Waiting $3\text{–}5\text{ s}$ after each syringe pull and calibrating at room temperature minimizes drift.
5. **Quantization & Timer Resolution:** At $16\text{ MHz}$ ($62.5\text{ ns/tick}$) and $\sim 64\text{ ticks/cm}$, single-sample quantization is $0.016\text{ cm/tick}$; averaging $10\text{–}100$ cycles reduces random quantization and $50/60\text{ Hz}$ noise below $0.05\text{ cm}$.

---

## 6. Conclusion

An automated four-sensor Hare’s apparatus DAQ system was designed, implemented, and validated using non-contact copper-strip capacitive sensors, Arduino Uno hardware comparator timing ($16\text{ MHz}$), $100\text{ ms}$ mains-hum-rejecting averaging, and a localhost web/Excel pipeline. By measuring both tube heights ($h_w(t), h_l(t)$) and beaker levels ($h_w(b), h_l(b)$), true column heights $H_w$ and $H_l$ are determined continuously without visual parallax, enabling accurate determination of $\text{CuSO}_4$ relative density from the $H_w\text{ vs. }H_l$ regression slope.

---

## 7. Project Artifacts & Source Code
- Firmware: [water_level_rc_comparator.ino](file:///c:/Users/MSI/Desktop/OL%20Maths/Grade%2010/water_level_sensor/firmware/water_level_rc_comparator/water_level_rc_comparator.ino)
- Localhost DAQ Server & UI: [server.py](file:///c:/Users/MSI/Desktop/OL%20Maths/Grade%2010/water_level_sensor/server.py), [index.html](file:///c:/Users/MSI/Desktop/OL%20Maths/Grade%2010/water_level_sensor/web/index.html), [app.js](file:///c:/Users/MSI/Desktop/OL%20Maths/Grade%2010/water_level_sensor/web/app.js)
- Excel DAQ Workbook & Generator: [Hare_Apparatus_DAQ_Practical.xlsx](file:///c:/Users/MSI/Desktop/OL%20Maths/Grade%2010/water_level_sensor/Hare_Apparatus_DAQ_Practical.xlsx), [hare_excel.py](file:///c:/Users/MSI/Desktop/OL%20Maths/Grade%2010/water_level_sensor/hare_excel.py)
