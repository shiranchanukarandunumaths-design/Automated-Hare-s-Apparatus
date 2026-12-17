import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
import hare_excel

FIG_DIR = BASE_DIR / "docs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)


def make_fig1_calibration(d):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5), dpi=200)

    def plot_pair(ax, key1, lbl1, col1, key2, lbl2, col2, title, xlabel):
        for key, lbl, col, mk in [(key1, lbl1, col1, "o"), (key2, lbl2, col2, "s")]:
            pts = d[key]
            hs = np.array([p[0] for p in pts], dtype=float)
            tks = np.array([p[1] for p in pts], dtype=float)
            pf = (tks * 0.0625) / (d["r_mohm"] * d["vref_ln"])
            m, b = np.polyfit(pf, hs, 1)
            xs = np.linspace(pf.min() * 0.95, pf.max() * 1.03, 50)
            ax.scatter(pf, hs, color=col, marker=mk, s=45, zorder=3, label=f"{lbl} ({1/m:.2f} pF/cm)")
            ax.plot(xs, m * xs + b, color=col, linewidth=1.8, linestyle="-")
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel(xlabel, fontsize=10)
        ax.set_ylabel("Calibrated Liquid Height (cm)", fontsize=10)
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend(fontsize=8.5)

    plot_pair(ax1, "cal_wt", "Water Tube h_w(t)", "#0284c7", "cal_lt", "CuSO4 Tube h_l(t)", "#d97706",
              "Tube Sensors (0–70 cm, 5 mm Tube)", "Capacitance (pF) [R_c = 220 kΩ]")
    plot_pair(ax2, "cal_wb", "Water Beaker h_w(b)", "#059669", "cal_lb", "CuSO4 Beaker h_l(b)", "#7c3aed",
              "Beaker Sensors (0–8 cm, Bottom = 0)", "Capacitance (pF) [R_c = 220 kΩ]")

    fig.suptitle("4-Channel Capacitive Calibration Curves (Reference Validation Dataset)", fontsize=12, fontweight="bold", y=1.01)
    plt.tight_layout()
    out = FIG_DIR / "fig1_calibration_curves.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def make_fig2_hare_results(d):
    trs = d["trials"]
    Hw = np.array([d["y0_cm"] + t["hw_t_direct"] - t["hw_b_direct"] for t in trs], dtype=float)
    Hl = np.array([d["y0_cm"] + t["hl_t_direct"] - t["hl_b_direct"] for t in trs], dtype=float)
    trial_ids = np.array([t["trial"] for t in trs])
    dh_wb = np.array([d["hb0_cm"] - t["hw_b_direct"] for t in trs], dtype=float)
    dh_lb = np.array([d["hb0_cm"] - t["hl_b_direct"] for t in trs], dtype=float)

    m, b = np.polyfit(Hl, Hw, 1)
    preds = m * Hl + b
    res = Hw - preds
    steyx = np.sqrt(np.sum(res**2) / (len(Hw) - 2))
    r2 = 1.0 - np.sum(res**2) / np.sum((Hw - np.mean(Hw))**2)
    se_m = steyx / np.sqrt(np.sum((Hl - np.mean(Hl))**2))
    rho_l = m * d["rho_w"]
    se_rho = se_m * d["rho_w"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), dpi=200)

    # Panel A: Hw vs Hl
    ax1.scatter(Hl, Hw, color="#0284c7", s=48, zorder=3, label="Measured (H_l, H_w)")
    xs = np.linspace(0, Hl.max() * 1.05, 80)
    ax1.plot(xs, m * xs + b, color="#dc2626", linewidth=2.0, label="OLS Linear Fit")
    eq_txt = (
        f"H_w = {m:.4f} H_l + ({b:.3f} cm)\n"
        f"R² = {r2:.5f}   |   SE(H_w) = {steyx:.3f} cm\n"
        f"Slope m = ρ_l / ρ_w = {m:.4f} ± {se_m:.4f}\n"
        f"ρ_CuSO4 = {rho_l:.4f} ± {se_rho:.4f} g/cm³"
    )
    ax1.text(0.05, 0.94, eq_txt, transform=ax1.transAxes, va="top", fontsize=8.5,
             bbox=dict(boxstyle="round,pad=0.4", facecolor="#f8fafc", edgecolor="#cbd5e1"))
    ax1.set_title("Hare's Apparatus Hydrostatic Graph: H_w vs H_l", fontsize=11, fontweight="bold")
    ax1.set_xlabel("CuSO4 True Column Height H_l (cm)", fontsize=10)
    ax1.set_ylabel("Water True Column Height H_w (cm)", fontsize=10)
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.legend(loc="lower right", fontsize=8.5)

    # Panel B: Beaker Drop & Regression Residuals
    ax2.plot(trial_ids, dh_wb, "o-", color="#059669", label="Water Beaker Drop Δh_w(b) (cm)")
    ax2.plot(trial_ids, dh_lb, "s-", color="#7c3aed", label="CuSO4 Beaker Drop Δh_l(b) (cm)")
    ax2.set_title("Beaker Level Drop Correction & Fit Residuals", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Syringe Suction Trial #", fontsize=10)
    ax2.set_ylabel("Beaker Level Drop Δh(b) (cm)", fontsize=10)
    ax2.grid(True, linestyle="--", alpha=0.35)

    ax2_r = ax2.twinx()
    ax2_r.bar(trial_ids, res, width=0.35, color="#f59e0b", alpha=0.55, label="Fit Residual (H_w - Ĥ_w)")
    ax2_r.axhline(0, color="#64748b", linewidth=0.8)
    ax2_r.set_ylabel("Residual (cm)", fontsize=10, color="#b45309")
    ax2_r.set_ylim(-0.35, 0.35)

    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8)

    plt.tight_layout()
    out = FIG_DIR / "fig2_hare_hw_vs_hl.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def make_fig3_apparatus_diagram():
    fig, ax = plt.subplots(figsize=(10.5, 5.4), dpi=200)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 60)
    ax.axis("off")

    # Left: Physical Hare's Apparatus Geometry
    ax.text(26, 58, "A. Hare's Apparatus Sensor Geometry", ha="center", fontsize=11, fontweight="bold", color="#0f172a")

    # Supporter board
    ax.add_patch(patches.Rectangle((9, 14), 34, 34, facecolor="#f8fafc", edgecolor="#64748b", linewidth=1.2))
    ax.text(42, 46, "Supporter", ha="right", fontsize=8, color="#475569")

    # T-tube & Syringe
    ax.plot([18, 18, 34, 34], [47, 50, 50, 47], color="#334155", linewidth=3)
    ax.plot([26, 26, 33], [50, 52, 52], color="#334155", linewidth=2.5)
    ax.add_patch(patches.Rectangle((33, 50.8), 10, 2.4, facecolor="#e2e8f0", edgecolor="#0f172a", linewidth=1.2))
    ax.plot([43, 46], [52, 52], color="#0f172a", linewidth=2)
    ax.plot([46, 46], [50.8, 53.2], color="#0f172a", linewidth=2)
    ax.text(38, 54.4, "Syringe (Suction)", ha="center", fontsize=8, fontweight="bold")
    ax.text(14, 51, "T-Tube", ha="center", fontsize=8)

    # Zero-height calibration mark across tubes
    ax.plot([10, 42], [16, 16], color="#dc2626", linewidth=1.3, linestyle="--")
    ax.text(43.5, 16, "Tube 0-mark\n(y_0 above base)", va="center", fontsize=7.5, color="#dc2626", fontweight="bold")

    # Beakers
    for bx, col, lbl, hl in [(11, "#38bdf8", "Water\nBeaker", 11.5), (27, "#60a5fa", "CuSO4\nBeaker", 11.5)]:
        ax.add_patch(patches.Rectangle((bx, 3), 14, 10, facecolor="none", edgecolor="#0f172a", linewidth=1.8))
        ax.add_patch(patches.Rectangle((bx + 0.2, 3.2), 13.6, hl - 3.2, facecolor=col, alpha=0.45))
        # Side-by-side copper strips on beaker
        ax.add_patch(patches.Rectangle((bx + 11.0, 3.4), 0.7, 9.0, facecolor="#d97706"))
        ax.add_patch(patches.Rectangle((bx + 12.2, 3.4), 0.7, 9.0, facecolor="#92400e"))
        ax.text(bx + 7, 6.2, lbl, ha="center", va="center", fontsize=8, fontweight="bold", color="#0f172a")

    # Tubes & Copper strips
    # Water Tube (left)
    ax.add_patch(patches.Rectangle((16.5, 6), 3, 41, facecolor="none", edgecolor="#0f172a", linewidth=1.3))
    ax.add_patch(patches.Rectangle((16.7, 6.2), 2.6, 33.8, facecolor="#0284c7", alpha=0.6))
    ax.add_patch(patches.Rectangle((15.7, 16), 0.6, 30, facecolor="#d97706"))
    ax.add_patch(patches.Rectangle((19.7, 16), 0.6, 30, facecolor="#92400e"))
    ax.annotate("", xy=(13.5, 40), xytext=(13.5, 16), arrowprops=dict(arrowstyle="<->", color="#0284c7", lw=1.3))
    ax.text(12.8, 28, "h_w(t)", ha="right", va="center", fontsize=8.5, color="#0284c7", fontweight="bold")
    ax.annotate("", xy=(5.5, 40), xytext=(5.5, 11.5), arrowprops=dict(arrowstyle="<->", color="#0f172a", lw=1.4))
    ax.text(4.8, 25.5, "H_w", ha="right", va="center", fontsize=9, fontweight="bold")

    # CuSO4 Tube (right)
    ax.add_patch(patches.Rectangle((32.5, 6), 3, 41, facecolor="none", edgecolor="#0f172a", linewidth=1.3))
    ax.add_patch(patches.Rectangle((32.7, 6.2), 2.6, 27.8, facecolor="#2563eb", alpha=0.6))
    ax.add_patch(patches.Rectangle((31.7, 16), 0.6, 30, facecolor="#d97706"))
    ax.add_patch(patches.Rectangle((35.7, 16), 0.6, 30, facecolor="#92400e"))
    ax.annotate("", xy=(38.5, 34), xytext=(38.5, 16), arrowprops=dict(arrowstyle="<->", color="#2563eb", lw=1.3))
    ax.text(39.2, 25, "h_l(t)", ha="left", va="center", fontsize=8.5, color="#2563eb", fontweight="bold")

    # Beaker base line (y = 0 for beakers)
    ax.plot([4, 44], [3, 3], color="#059669", linewidth=1.3, linestyle=":")
    ax.text(26, 1.2, "Beaker Bottom = 0 cm Reference (y_0 = 8.0 cm to Tube 0-mark)", ha="center", fontsize=8, color="#059669", fontweight="bold")

    # Right: Dual / Quad RC Comparator Architecture Block
    ax.text(74, 58, "B. Arduino Uno RC Comparator DAQ Architecture", ha="center", fontsize=11, fontweight="bold", color="#0f172a")
    ax.add_patch(patches.FancyBboxPatch((52, 28), 44, 22, boxstyle="round,pad=0.6", facecolor="#eff6ff", edgecolor="#1d4ed8", linewidth=1.3))
    ax.text(74, 47.5, "Option 1: Dual-Tube (Internal Analog Comparator + ACME)", ha="center", fontsize=9, fontweight="bold", color="#1e3a8a")
    ax.text(54, 43.0, "• D6 (AIN0 +): 5V → 10 kΩ → D6 ← 10 kΩ ← GND (V_ref = 2.50 V)", fontsize=8)
    ax.text(54, 39.2, "• A0 (Tube 1): 5V → 220 kΩ → A0 → Water Tube Strip A (Strip B → GND)", fontsize=8)
    ax.text(54, 35.4, "• A1 (Tube 2): 5V → 220 kΩ → A1 → CuSO4 Tube Strip A (Strip B → GND)", fontsize=8)
    ax.text(54, 31.2, "• Timer1 ICP1 @ 16 MHz (62.5 ns/tick), 100-sample 50/60 Hz avg", fontsize=8, color="#0369a1", fontweight="bold")

    ax.add_patch(patches.FancyBboxPatch((52, 3), 44, 22, boxstyle="round,pad=0.6", facecolor="#fefce8", edgecolor="#b45309", linewidth=1.3))
    ax.text(74, 22.5, "Option 2: Full 4-Sensor (4x LM339 + PCINT0, V_ref = 2/3 Vcc)", ha="center", fontsize=9, fontweight="bold", color="#92400e")
    ax.text(54, 18.0, "• D3 (V_ref): D3 → 10 kΩ → V_ref → 20 kΩ → GND (3.33 V / 0 V)", fontsize=8)
    ax.text(54, 14.2, "• D4..D7 (4 Charge Pins): 1 pin → 220 kΩ → Sensor 1..4 (CMP IN+)", fontsize=8)
    ax.text(54, 10.4, "• D8..D11 (PCINT0..3): CMP1..4 OUT (+10 kΩ pull-up to 5V)", fontsize=8)
    ax.text(54, 6.2, "• Sequential zero-collision capture: C(pF) = t(us) / (R_c * ln 3)", fontsize=8, color="#b45309", fontweight="bold")

    plt.tight_layout()
    out = FIG_DIR / "fig3_circuit_and_apparatus.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


if __name__ == "__main__":
    d = hare_excel.default_practical_data()
    print("Generated:", make_fig1_calibration(d))
    print("Generated:", make_fig2_hare_results(d))
    print("Generated:", make_fig3_apparatus_diagram())
