#!/usr/bin/env python3
"""
Golden Q12 Fixed-Point Test Vector Generator for Smart Insole 6-Stage RTL Engine.

Generates two verification vector sets in 06_VLSI_RTL_Vivado/tb/:
  1. dt_golden_vectors.hex:
     All 7,753 OIN-10 feature windows from orientation_invariant_features_subject8.csv
     quantized to Q12 fixed-point with expected decision_tree_classifier.h outputs.
  2. sensor_stream_vectors.hex & window_golden_outputs.hex:
     Real contiguous sensor samples extracted from subject8_cappimu_raw_verified.csv
     (covering walk ADL, high-impact run ADL, real fall trial, and post-fall stillness)
     simulated through a bit-accurate Python model of the 6-stage Q12 RTL pipeline.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

FRAC_BITS = 12
SCALE = 1 << FRAC_BITS
G0 = 9.80665
DEG_TO_RAD = math.pi / 180.0
WINDOW_SIZE = 50
STEP_SIZE = 25
TAPS_LOG2 = 2
TAPS = 1 << TAPS_LOG2

REPO_ROOT = Path(__file__).resolve().parents[2]
TB_DIR = REPO_ROOT / "06_VLSI_RTL_Vivado" / "tb"
RAW_CSV = REPO_ROOT / "01_Training_Data_and_Analysis" / "subject8_cappimu_raw_verified.csv"
FEAT_CSV = REPO_ROOT / "01_Training_Data_and_Analysis" / "orientation_invariant_features_subject8.csv"


def to_q(val: float, frac_bits: int = FRAC_BITS) -> int:
    return int(round(val * (1 << frac_bits)))


def u32_hex(val: int) -> str:
    return f"{val & 0xFFFFFFFF:08x}"


def q_thresh_100(num_x100: int, frac_bits: int = FRAC_BITS) -> int:
    return (num_x100 * (1 << frac_bits) + 50) // 100


def q_thresh_10000(num_x10000: int, frac_bits: int = FRAC_BITS) -> int:
    return (num_x10000 * (1 << frac_bits) + 5000) // 10000


def rtl_decision_tree_q(f: Dict[str, int], frac_bits: int = FRAC_BITS) -> int:
    """Bit-exact equivalent of decision_tree_engine.v & decision_tree_classifier.h."""
    T_GM_1_24   = q_thresh_100(124, frac_bits)
    T_SVM_10_03 = q_thresh_100(1003, frac_bits)
    T_SVM_5_08  = q_thresh_100(508, frac_bits)
    T_STD_1_00  = q_thresh_100(100, frac_bits)
    T_JERK_249  = q_thresh_100(24919, frac_bits)
    T_RNG_1_19  = q_thresh_100(119, frac_bits)
    T_SVM_10_42 = q_thresh_100(1042, frac_bits)
    T_DROP_0_55 = q_thresh_100(55, frac_bits)
    T_SVM_11_07 = q_thresh_100(1107, frac_bits)
    T_DROP_0_12 = q_thresh_100(12, frac_bits)
    T_SVM_9_03  = q_thresh_100(903, frac_bits)
    T_SVM_5_93  = q_thresh_100(593, frac_bits)
    T_GRNG_5_81 = q_thresh_100(581, frac_bits)
    T_GM_1_90   = q_thresh_100(190, frac_bits)
    T_HEEL_0_01 = q_thresh_100(1, frac_bits)
    T_RNG_7_80  = q_thresh_100(780, frac_bits)
    T_TINY_0001 = q_thresh_10000(1, frac_bits)

    if f["GM_max"] <= T_GM_1_24:
        if f["SVM_max"] <= T_SVM_10_03:
            return 0
        if f["SVM_min"] <= T_SVM_5_08:
            if f["SVM_std"] <= T_STD_1_00:
                return 0 if f["Jerk_max"] <= T_JERK_249 else 1
            return 0
        if f["SVM_range"] <= T_RNG_1_19:
            return 0 if f["SVM_max"] <= T_SVM_10_42 else 1
        return 0
    else:
        if f["P_drop_range"] <= T_DROP_0_55:
            if f["SVM_max"] <= T_SVM_11_07:
                return 1
            if f["P_drop_range"] <= T_DROP_0_12:
                return 1
            return 1 if f["SVM_min"] <= T_SVM_9_03 else 0
        else:
            if f["SVM_min"] <= T_SVM_5_93:
                if f["GM_range"] <= T_GRNG_5_81:
                    return 0 if f["GM_max"] <= T_GM_1_90 else 1
                return 1 if f["Heel_ratio_mean"] <= T_HEEL_0_01 else 0
            else:
                if f["SVM_range"] <= T_RNG_7_80:
                    return 0 if f["Heel_ratio_mean"] <= T_TINY_0001 else 1
                return 0 if f["P_total_min_ratio"] <= T_TINY_0001 else 1


def arith_rshift(val: int, shift: int) -> int:
    return val >> shift


def rtl_ma_stream(samples: List[List[int]], taps_log2: int = TAPS_LOG2, bypass: bool = False) -> List[List[int]]:
    """Bit-accurate model of moving_avg_filter.v across 10 signed channels."""
    taps = 1 << taps_log2
    ch_cnt = len(samples[0])
    buf = [[0] * taps for _ in range(ch_cnt)]
    acc = [0] * ch_cnt
    primed = False
    out = []
    for row in samples:
        if not primed:
            primed = True
            for c in range(ch_cnt):
                buf[c] = [row[c]] * taps
                acc[c] = row[c] << taps_log2
            out.append(list(row))
        else:
            res = [0] * ch_cnt
            for c in range(ch_cnt):
                oldest = buf[c][-1]
                buf[c] = [row[c]] + buf[c][:-1]
                acc[c] = acc[c] - oldest + row[c]
                res[c] = row[c] if bypass else arith_rshift(acc[c], taps_log2)
            out.append(res)
    return out


def rtl_extract_window(win: List[List[int]], p_baseline_q: int) -> Dict[str, int]:
    """Bit-accurate model of feature_extractor.v and multimodal_feature_fusion.v."""
    svm_vals = []
    gm_vals = []
    p_vals = []
    heel_ratios = []

    for row in win:
        ax, ay, az, gx, gy, gz, h, m1, m2, t = row
        h_c = max(0, h)
        m1_c = max(0, m1)
        m2_c = max(0, m2)
        t_c = max(0, t)
        p_tot = h_c + m1_c + m2_c + t_c

        svm_sq = ax * ax + ay * ay + az * az
        gm_sq = gx * gx + gy * gy + gz * gz
        svm_q = math.isqrt(svm_sq)
        gm_q = math.isqrt(gm_sq)
        hr_q = ((h_c << FRAC_BITS) // p_tot) if p_tot > 0 else 0

        svm_vals.append(svm_q)
        gm_vals.append(gm_q)
        p_vals.append(p_tot)
        heel_ratios.append(hr_q)

    svm_max = max(svm_vals)
    svm_min = min(svm_vals)
    gm_max = max(gm_vals)
    gm_min = min(gm_vals)
    p_min = min(p_vals)
    p_max = max(p_vals)
    p_last = p_vals[-1]

    jerk_max = 0
    for i in range(1, len(svm_vals)):
        j = abs(svm_vals[i] - svm_vals[i - 1]) * 50
        if j > jerk_max:
            jerk_max = j

    svm_ref = svm_vals[0]
    diffs = [s - svm_ref for s in svm_vals]
    sum_d = sum(diffs)
    sum_d_sq = sum(d * d for d in diffs)
    numer = max(0, WINDOW_SIZE * sum_d_sq - sum_d * sum_d)
    var_q2f = numer // (WINDOW_SIZE * WINDOW_SIZE)
    svm_std = math.isqrt(var_q2f)

    p_base_safe = max(p_baseline_q, 1 << FRAC_BITS)
    p_min_ratio = (p_min << FRAC_BITS) // p_base_safe
    p_drop_range = ((p_max - p_min) << FRAC_BITS) // p_base_safe
    heel_mean = sum(heel_ratios) // WINDOW_SIZE

    return {
        "SVM_max": svm_max,
        "SVM_min": svm_min,
        "SVM_range": svm_max - svm_min,
        "SVM_std": svm_std,
        "GM_max": gm_max,
        "GM_range": gm_max - gm_min,
        "Jerk_max": jerk_max,
        "P_total_min_ratio": p_min_ratio,
        "P_drop_range": p_drop_range,
        "Heel_ratio_mean": heel_mean,
        "P_total_last": p_last,
    }


def generate_dt_vectors() -> int:
    df = pd.read_csv(FEAT_CSV)
    out_path = TB_DIR / "dt_golden_vectors.hex"
    lines = []
    for _, row in df.iterrows():
        q = {
            "SVM_max": to_q(row["SVM_max"]),
            "SVM_min": to_q(row["SVM_min"]),
            "SVM_range": to_q(row["SVM_range"]),
            "SVM_std": to_q(row["SVM_std"]),
            "GM_max": to_q(row["GM_max"]),
            "GM_range": to_q(row["GM_range"]),
            "Jerk_max": to_q(row["Jerk_max"]),
            "P_total_min_ratio": to_q(row["P_total_min_ratio"]),
            "P_drop_range": to_q(row["P_drop_range"]),
            "Heel_ratio_mean": to_q(row["Heel_ratio_mean"]),
        }
        pred = rtl_decision_tree_q(q)
        fields = [
            u32_hex(q["SVM_max"]),
            u32_hex(q["SVM_min"]),
            u32_hex(q["SVM_range"]),
            u32_hex(q["SVM_std"]),
            u32_hex(q["GM_max"]),
            u32_hex(q["GM_range"]),
            u32_hex(q["Jerk_max"]),
            u32_hex(q["P_total_min_ratio"]),
            u32_hex(q["P_drop_range"]),
            u32_hex(q["Heel_ratio_mean"]),
            f"{pred:01x}",
        ]
        lines.append("_".join(fields))

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[GEN] Wrote {len(lines)} Decision Tree golden vectors -> {out_path}")
    return len(lines)


def build_realistic_stream() -> Tuple[List[List[int]], int]:
    """
    Build a continuous 10-channel Q12 sensor stream from subject8_cappimu_raw_verified.csv:
      - 150 samples of normal 'walk' ADL
      - 150 samples of high-impact 'run' ADL
      - 250 samples covering an actual peak fall trial from 'fall' segment
      - 350 samples of post-fall horizontal immobility & plantar unloading
    """
    df = pd.read_csv(RAW_CSV)
    labels = df["label"].astype(str).str.strip().str.lower().to_numpy()

    ax_all = df["knee_r(ax)"].to_numpy(dtype=np.float64) * G0
    ay_all = df["knee_r(ay)"].to_numpy(dtype=np.float64) * G0
    az_all = df["knee_r(az)"].to_numpy(dtype=np.float64) * G0
    gx_all = df["knee_r(wx)"].to_numpy(dtype=np.float64) * DEG_TO_RAD
    gy_all = df["knee_r(wy)"].to_numpy(dtype=np.float64) * DEG_TO_RAD
    gz_all = df["knee_r(wz)"].to_numpy(dtype=np.float64) * DEG_TO_RAD

    heel_all = df[["insole_r(p6)", "insole_r(p7)", "insole_r(p8)"]].mean(axis=1).to_numpy(dtype=np.float64)
    mid_all = df[["insole_r(p4)", "insole_r(p5)"]].mean(axis=1).to_numpy(dtype=np.float64)
    fore_all = df[["insole_r(p2)", "insole_r(p3)"]].mean(axis=1).to_numpy(dtype=np.float64)
    toe_all = df["insole_r(p1)"].to_numpy(dtype=np.float64)

    quiet_mask = np.isin(labels, ["walk", "folding_clothes", "brushing_teeth"])
    p_baseline = float(np.percentile((heel_all + mid_all + fore_all + toe_all)[quiet_mask], 75))
    p_baseline_q = to_q(p_baseline)

    # Locate walk, run, and peak fall slices
    walk_idx = int(np.where(labels == "walk")[0][100])
    run_idx = int(np.where(labels == "run")[0][100])
    fall_indices = np.where(labels == "fall")[0]
    svm_fall = np.sqrt(ax_all[fall_indices]**2 + ay_all[fall_indices]**2 + az_all[fall_indices]**2)
    peak_rel = int(np.argmax(svm_fall))
    fall_start = max(int(fall_indices[0]), int(fall_indices[peak_rel]) - 100)

    def rows_to_q(start: int, count: int) -> List[List[int]]:
        rows = []
        for idx in range(start, start + count):
            rows.append([
                to_q(ax_all[idx]), to_q(ay_all[idx]), to_q(az_all[idx]),
                to_q(gx_all[idx]), to_q(gy_all[idx]), to_q(gz_all[idx]),
                to_q(heel_all[idx]), to_q(mid_all[idx]), to_q(fore_all[idx]), to_q(toe_all[idx]),
            ])
        return rows

    stream: List[List[int]] = []
    stream.extend(rows_to_q(walk_idx, 150))   # 150 samples normal walk
    stream.extend(rows_to_q(run_idx, 150))    # 150 samples high-impact run
    stream.extend(rows_to_q(fall_start, 225)) # 225 samples covering real high-G fall impact

    # Append 350 samples of post-fall immobility (horizontal 1g resting + unloaded shoe)
    rng = np.random.default_rng(42)
    for _ in range(350):
        ax_s = 9.75 + rng.normal(0.0, 0.04)
        ay_s = 0.25 + rng.normal(0.0, 0.03)
        az_s = 0.15 + rng.normal(0.0, 0.03)
        gx_s = rng.normal(0.0, 0.02)
        gy_s = rng.normal(0.0, 0.02)
        gz_s = rng.normal(0.0, 0.02)
        stream.append([
            to_q(ax_s), to_q(ay_s), to_q(az_s),
            to_q(gx_s), to_q(gy_s), to_q(gz_s),
            0, 0, 0, 0,
        ])

    return stream, p_baseline_q


def simulate_6stage_python(stream: List[List[int]], p_baseline_q: int, countdown_wins: int = 4) -> List[Dict[str, int]]:
    ma_out = rtl_ma_stream(stream, taps_log2=TAPS_LOG2, bypass=False)

    T_IMPACT = q_thresh_100(2000)
    T_STILL  = q_thresh_100(120)
    T_JERK   = q_thresh_100(20000)
    T_SVM_14 = q_thresh_100(1400)
    T_GM_1   = q_thresh_100(100)
    T_PMIN   = q_thresh_100(20)
    T_PDROP  = q_thresh_100(40)

    hist = [0, 0]
    state = 0  # 0:MON, 1:IMP, 2:STILL, 3:COUNT, 4:ALARM
    cnt = 0
    results = []

    for end_idx in range(WINDOW_SIZE - 1, len(ma_out), STEP_SIZE):
        win = ma_out[end_idx - WINDOW_SIZE + 1 : end_idx + 1]
        feats = rtl_extract_window(win, p_baseline_q)
        raw_pred = rtl_decision_tree_q(feats)

        p_unloaded = 1 if (feats["P_total_last"] * 100 < p_baseline_q * 35) else 0
        soft_p_flag = 1 if (feats["P_total_min_ratio"] < T_PMIN and feats["P_drop_range"] > T_PDROP) else 0

        temporal_trig = 1 if (hist[0] + hist[1] + raw_pred >= 2) else 0
        hard_trig = 1 if (temporal_trig and (feats["SVM_max"] > T_IMPACT or feats["Jerk_max"] > T_JERK)) else 0
        soft_trig = 1 if (feats["SVM_max"] > T_SVM_14 and soft_p_flag) else 0
        dual_trig = 1 if (hard_trig or soft_trig) else 0
        still_ok = 1 if (feats["SVM_std"] < T_STILL and feats["GM_max"] < T_GM_1 and p_unloaded) else 0

        hist = [hist[1], raw_pred]

        emergency = 0
        if state == 0:
            if dual_trig:
                state = 1
                cnt = 1
        elif state == 1:
            if cnt >= 2:
                state = 2
                cnt = 0
            else:
                cnt += 1
        elif state == 2:
            if still_ok:
                if cnt + 1 >= 3:
                    state = 3
                    cnt = 0
                else:
                    cnt += 1
            else:
                state = 0
                cnt = 0
        elif state == 3:
            if cnt + 1 >= countdown_wins:
                state = 4
                cnt = 0
                emergency = 1
            else:
                cnt += 1
        elif state == 4:
            emergency = 1

        results.append({
            **feats,
            "raw_pred": raw_pred,
            "temporal_trig": temporal_trig,
            "emergency": emergency,
            "state": state,
        })
    return results


def main() -> None:
    TB_DIR.mkdir(parents=True, exist_ok=True)
    generate_dt_vectors()

    stream, p_baseline_q = build_realistic_stream()
    win_results = simulate_6stage_python(stream, p_baseline_q, countdown_wins=4)

    # Export config header/params file for testbench
    cfg_path = TB_DIR / "stream_config.hex"
    cfg_path.write_text(f"{len(stream):08x}\n{len(win_results):08x}\n{u32_hex(p_baseline_q)}\n", encoding="utf-8")

    # Export 10-channel raw Q12 sample stream
    stream_path = TB_DIR / "sensor_stream_vectors.hex"
    stream_lines = ["_".join(u32_hex(x) for x in row) for row in stream]
    stream_path.write_text("\n".join(stream_lines) + "\n", encoding="utf-8")

    # Export expected window outputs (raw_pred, temporal_trig, state, emergency + 10 features)
    win_path = TB_DIR / "window_golden_outputs.hex"
    win_lines = []
    for r in win_results:
        packed_flags = (
            f"{r['raw_pred']:01x}_"
            f"{r['temporal_trig']:01x}_"
            f"{r['state']:01x}_"
            f"{r['emergency']:01x}_"
            f"{u32_hex(r['SVM_max'])}_"
            f"{u32_hex(r['SVM_min'])}_"
            f"{u32_hex(r['SVM_std'])}_"
            f"{u32_hex(r['GM_max'])}_"
            f"{u32_hex(r['Jerk_max'])}_"
            f"{u32_hex(r['P_total_min_ratio'])}_"
            f"{u32_hex(r['P_drop_range'])}_"
            f"{u32_hex(r['Heel_ratio_mean'])}"
        )
        win_lines.append(packed_flags)
    win_path.write_text("\n".join(win_lines) + "\n", encoding="utf-8")

    emg_count = sum(r["emergency"] for r in win_results)
    raw_falls = sum(r["raw_pred"] for r in win_results)
    print(f"[GEN] Stream samples: {len(stream)}, Windows: {len(win_results)}, p_baseline_q: {p_baseline_q} ({p_baseline_q/SCALE:.2f})")
    print(f"[GEN] Raw fall windows: {raw_falls}, Confirmed emergency windows: {emg_count}")


if __name__ == "__main__":
    main()
