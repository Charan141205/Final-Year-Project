#!/usr/bin/env python3
"""Generate clean 300-DPI IEEE diagrams with orthogonal routing and crisp typography."""
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches

FIG_DIR = Path(__file__).resolve().parent / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "DejaVu Serif"]


def draw_box(ax, x, y, w, h, title, subtitle="", fc="#F4F7FA", ec="#1F4E79", lw=1.2, title_fs=8.0, sub_fs=6.8):
    box = patches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        facecolor=fc, edgecolor=ec, linewidth=lw,
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.67, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color="#111111")
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center", fontsize=sub_fs, color="#333333", linespacing=1.18)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=title_fs, fontweight="bold", color="#111111")


def draw_arrow(ax, x1, y1, x2, y2, label="", lx=0, ly=0, color="#2C3E50"):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>,head_width=0.20,head_length=0.32", color=color, lw=1.1),
    )
    if label:
        ax.text(lx, ly, label, ha="center", va="center", fontsize=6.4, color="#111111", style="italic",
                bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none", alpha=0.85))


def draw_orth_arrow(ax, pts, label="", lx=0, ly=0, color="#2C3E50"):
    for i in range(len(pts) - 2):
        ax.plot([pts[i][0], pts[i + 1][0]], [pts[i][1], pts[i + 1][1]], color=color, lw=1.1)
    ax.annotate(
        "", xy=pts[-1], xytext=pts[-2],
        arrowprops=dict(arrowstyle="-|>,head_width=0.20,head_length=0.32", color=color, lw=1.1),
    )
    if label:
        ax.text(lx, ly, label, ha="center", va="center", fontsize=6.4, color="#111111", style="italic",
                bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none", alpha=0.9))


def make_fig1():
    """Fig. 1: Smart Footwear Sensing, ESP32-C3 Edge Processing & Blynk IoT + GPS."""
    fig, ax = plt.subplots(figsize=(7.2, 3.65), dpi=300)
    ax.set_xlim(0, 10.8)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    # Zone containers
    z1 = patches.FancyBboxPatch((0.15, 0.35), 2.85, 4.6, boxstyle="round,pad=0.04", fc="#F9FBFC", ec="#7F8C8D", ls="--", lw=0.9)
    z2 = patches.FancyBboxPatch((3.35, 0.70), 3.70, 4.25, boxstyle="round,pad=0.04", fc="#F9FBFC", ec="#1F4E79", ls="--", lw=0.9)
    z3 = patches.FancyBboxPatch((7.45, 0.35), 3.20, 4.6, boxstyle="round,pad=0.04", fc="#F9FBFC", ec="#2E7D32", ls="--", lw=0.9)
    for z in (z1, z2, z3):
        ax.add_patch(z)

    ax.text(1.57, 4.75, "A. Wearable Insole Layer", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#1F4E79")
    ax.text(5.20, 4.75, "B. ESP32-C3 Edge & RTL Processing", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#1F4E79")
    ax.text(9.05, 4.75, "C. Local & Blynk IoT Response", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#2E7D32")

    # Left: Sensors (ordered cleanly to match targets on right without crossing)
    draw_box(ax, 0.35, 3.40, 2.45, 1.05,
             "4× Plantar FSR Array",
             "ADC1 GPIOs 3, 0, 2, 1 (10-bit)\nHeel, Midfoot 1/2, Toe + Zero-Tare",
             fc="#EBF3FA", ec="#1F4E79")
    draw_box(ax, 0.35, 2.00, 2.45, 1.05,
             "6-DOF IMU (MPU6050/6500)",
             "I²C 400 kHz (SDA 6, SCL 7)\nAccel ±16 g | Gyro ±2000°/s",
             fc="#EBF3FA", ec="#1F4E79")
    draw_box(ax, 0.35, 0.55, 2.45, 1.05,
             "NEO-6M GNSS Receiver",
             "UART1 @ 9600 baud (RX 20, TX 21)\nTinyGPS++ Google Maps Fix",
             fc="#EDF7ED", ec="#2E7D32")

    # Center: ESP32-C3 & Processing Pipeline
    draw_box(ax, 3.57, 3.40, 3.26, 1.05,
             "ESP32-C3 Super Mini Acquisition",
             "50 Hz Hardware Timer ISR (20 ms)\nWi-Fi STA (8.5 dBm TX Power Fix)",
             fc="#FFF8E7", ec="#B7791F")
    draw_box(ax, 3.57, 2.12, 3.26, 1.00,
             "OIN-10 Extraction & Fusion",
             "MA Filter → 50-Sample / 50%-Overlap\nSVM, GM, Jerk & Normalized Ratios",
             fc="#EBF3FA", ec="#1F4E79")
    draw_box(ax, 3.57, 0.85, 3.26, 1.00,
             "Dual-Path & Temporal Verifier",
             "Decision Tree (≤50 µs / 1.81 µs RTL)\n2-of-3 Filter + 1.5 s Stillness Check",
             fc="#E8EEF5", ec="#1F4E79")

    # Right: Outputs (ordered cleanly: Telemetry top, Buzzer middle, Cloud Alert bottom)
    draw_box(ax, 7.65, 3.40, 2.80, 1.05,
             "Blynk IoT Cloud Telemetry",
             "V0–V3 FSRs | V4 G-Force | V5 Status\nV6 Maps Link | V7 Remote Cancel",
             fc="#EDF7ED", ec="#2E7D32")
    draw_box(ax, 7.65, 2.00, 2.80, 1.05,
             "Active-Low Buzzer Alert",
             "GPIO 4 (LOW = ON, HIGH = OFF)\n30 s Countdown (Offline Safe)",
             fc="#FDECEA", ec="#B71C1C")
    draw_box(ax, 7.65, 0.55, 2.80, 1.05,
             "Cloud Emergency Dispatch",
             "Blynk.logEvent(\"fall_alert\")\nPeak G-Force + GPS Maps URL",
             fc="#FDECEA", ec="#B71C1C")

    # Non-crossing orthogonal arrows
    draw_arrow(ax, 2.80, 3.92, 3.57, 3.92)
    draw_orth_arrow(ax, [(2.80, 2.52), (3.15, 2.52), (3.15, 3.65), (3.57, 3.65)])
    draw_arrow(ax, 5.20, 3.40, 5.20, 3.12)
    draw_arrow(ax, 5.20, 2.12, 5.20, 1.85)

    # GPS routed cleanly below Zone B to Zone C (right bottom + up to Telemetry V6)
    draw_orth_arrow(ax, [(2.80, 0.82), (3.20, 0.82), (3.20, 0.20), (9.05, 0.20), (9.05, 0.55)],
                    "GPS Fix", 6.10, 0.20)
    draw_arrow(ax, 6.83, 3.92, 7.65, 3.92, "1 Hz", 7.24, 4.08)
    draw_orth_arrow(ax, [(6.83, 1.52), (7.25, 1.52), (7.25, 2.52), (7.65, 2.52)], "30 s", 7.25, 2.02)
    draw_orth_arrow(ax, [(6.83, 1.10), (7.65, 1.10)], "Fall", 7.24, 1.24)

    plt.tight_layout(pad=0.2)
    plt.savefig(FIG_DIR / "fig1_system_architecture.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_fig2():
    """Fig. 2: 6-Stage Low-Power Q12 VLSI/RTL Architecture (smart_insole_rtl_top)."""
    fig, ax = plt.subplots(figsize=(7.2, 3.35), dpi=300)
    ax.set_xlim(0, 11.4)
    ax.set_ylim(0, 4.9)
    ax.axis("off")

    outer = patches.FancyBboxPatch((0.15, 0.20), 11.10, 4.5, boxstyle="round,pad=0.04", fc="#FAFCFE", ec="#1F4E79", lw=1.3)
    ax.add_patch(outer)
    ax.text(5.70, 4.50, "smart_insole_rtl_top  (Q12 Signed 32-Bit Datapath | Artix-7 xc7a35tcpg236-1 | 100 MHz)",
            ha="center", va="center", fontsize=8.0, fontweight="bold", color="#1F4E79")

    # Top Row: Stages 1, 2, 3 (wide 0.90 gap between boxes so labels fit cleanly)
    draw_box(ax, 0.40, 2.75, 2.95, 1.40,
             "Stage 1: moving_avg_filter",
             "4-Tap Power-of-2 Shift (>>> 2)\n10 Channels | 1,161 LUT / 1,955 FF\n0 DSP | Latency: 1 cycle",
             fc="#EBF3FA", ec="#1F4E79")
    draw_box(ax, 4.22, 2.75, 2.95, 1.40,
             "Stage 2: fixed_window_processor",
             "Circular BRAM (W=50, Step=25)\n4 RAMB36 + 1 RAMB18 (Saves 16k FF)\nLatency: 52 cycles",
             fc="#EBF3FA", ec="#1F4E79")
    draw_box(ax, 8.05, 2.75, 2.95, 1.40,
             "Stage 3: feature_extractor",
             "26-Stage isqrt (II=1) + Jerk (×50)\nShifted-Mean Var + 64-cyc Div\n17 DSP48E1 | Latency: 125 cycles",
             fc="#FFF8E7", ec="#B7791F")

    # Bottom Row: Stages 6, 5, 4 (S-curve)
    draw_box(ax, 8.05, 0.90, 2.95, 1.35,
             "Stage 4: multimodal_feature_fusion",
             "Unified 320-bit OIN-10 Feature Bus\nUnloading (<35%) & Soft-Fall Flags\n356 LUT / 288 FF | Latency: 1 cycle",
             fc="#EBF3FA", ec="#1F4E79")
    draw_box(ax, 4.22, 0.90, 2.95, 1.35,
             "Stage 5: decision_tree_engine",
             "Q12 Signed ≤ Comparator Tree\nMatches C Header (0 / 7,753 Mismatch)\n2 LUT / 2 FF / 0 DSP | Latency: 1 cycle",
             fc="#EDF7ED", ec="#2E7D32")
    draw_box(ax, 0.40, 0.90, 2.95, 1.35,
             "Stage 6: temporal_verifier",
             "2-of-3 Shift Reg + Dual-Path Trigger\n5-State Stillness FSM + alarm_cancel\n82 LUT / 14 FF | Latency: 1 cycle",
             fc="#FDECEA", ec="#B71C1C")

    # Arrows cleanly inside 0.87 gaps
    draw_arrow(ax, 3.35, 3.45, 4.22, 3.45, "s1_valid", 3.78, 3.63)
    draw_arrow(ax, 7.17, 3.45, 8.05, 3.45, "win_valid", 7.61, 3.63)
    draw_arrow(ax, 9.52, 2.75, 9.52, 2.25, "feat_valid", 10.05, 2.50)
    draw_arrow(ax, 8.05, 1.57, 7.17, 1.57, "fusion_valid", 7.61, 1.75)
    draw_arrow(ax, 4.22, 1.57, 3.35, 1.57, "raw_pred", 3.78, 1.75)

    ax.text(5.70, 0.48,
            "Clock-Enable (en) & Operand Isolation | Measured Latency: 181 cycles (1.810 µs @ 100 MHz) | Power: 127 mW (58 mW Dyn, 69 mW Stat)",
            ha="center", va="center", fontsize=6.9, fontweight="bold", color="#111111",
            bbox=dict(boxstyle="round,pad=0.25", fc="#EEF2F6", ec="#7F8C8D", lw=0.7))

    plt.tight_layout(pad=0.2)
    plt.savefig(FIG_DIR / "fig2_rtl_pipeline.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_fig3():
    """Fig. 3: Single-column SisFall F01-F15 Fall Sensitivity & Cohort Accuracy."""
    cats = ["F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08",
            "F09", "F10", "F11", "F12", "F13", "F14", "F15"]
    recalls = [
        117 / 119 * 100, 116 / 120 * 100, 113 / 120 * 100, 119 / 120 * 100,
        119 / 120 * 100, 116 / 120 * 100, 115 / 120 * 100, 119 / 120 * 100,
        117 / 120 * 100, 114 / 119 * 100, 111 / 120 * 100, 118 / 120 * 100,
        108 / 120 * 100, 118 / 120 * 100, 117 / 120 * 100,
    ]
    colors = ["#B71C1C" if r < 95.0 else "#1F4E79" for r in recalls]

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(3.45, 3.15), dpi=300,
        gridspec_kw={"height_ratios": [1.55, 1.0]},
    )

    # Top: F01-F15 per-category recall
    bars1 = ax1.bar(cats, recalls, color=colors, width=0.68, edgecolor="#111111", linewidth=0.4)
    ax1.axhline(96.61, color="#2E7D32", linestyle="--", linewidth=0.9, label="Mean Recall (96.61%)")
    ax1.set_ylim(84, 102)
    ax1.set_ylabel("Fall Recall (%)", fontsize=7.5)
    ax1.set_title("(a) Per-Category Sensitivity Across SisFall Falls (F01–F15)", fontsize=7.8, fontweight="bold", pad=4)
    ax1.tick_params(axis="x", labelsize=6.2, rotation=45)
    ax1.tick_params(axis="y", labelsize=6.8)
    ax1.grid(axis="y", linestyle=":", linewidth=0.45, alpha=0.7)
    ax1.legend(loc="lower right", fontsize=6.4, frameon=True, framealpha=0.92)
    for bar, val in zip(bars1, recalls):
        if val < 94.5 or val > 99.0:
            ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.5, f"{val:.1f}",
                     ha="center", va="bottom", fontsize=5.3, color="#111111")

    # Bottom: Cohort & Overall Summary
    metrics = ["Young\n(SA01–23)", "Elderly\n(SE01–15)", "Overall\nAccuracy", "Fall\nRecall", "ADL\nSpec."]
    vals = [98.33, 97.12, 98.07, 96.61, 99.04]
    c2 = ["#2E6B9E", "#4A89AA", "#1F4E79", "#B7791F", "#2E7D32"]
    bars2 = ax2.bar(metrics, vals, color=c2, width=0.55, edgecolor="#111111", linewidth=0.45)
    ax2.set_ylim(92, 101.2)
    ax2.set_ylabel("Score (%)", fontsize=7.5)
    ax2.set_title("(b) Cohort Accuracy & Cross-Subject Summary (4,505 Trials)", fontsize=7.8, fontweight="bold", pad=4)
    ax2.tick_params(axis="x", labelsize=6.4)
    ax2.tick_params(axis="y", labelsize=6.8)
    ax2.grid(axis="y", linestyle=":", linewidth=0.45, alpha=0.7)
    for bar, val in zip(bars2, vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 0.25, f"{val:.2f}%",
                 ha="center", va="bottom", fontsize=6.1, fontweight="bold", color="#111111")

    plt.tight_layout(pad=0.45)
    plt.savefig(FIG_DIR / "fig3_sisfall_benchmark.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    make_fig1()
    make_fig2()
    make_fig3()
    print("Regenerated Fig. 1, Fig. 2, and Fig. 3 cleanly.")
