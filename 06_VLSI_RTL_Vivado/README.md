# Low-Power VLSI / RTL Sensor Processing Engine (Vivado 2025.2)

Hardware-accelerated 6-stage Verilog-2001 RTL processing engine for the **Smart Footwear Multimodal Emergency Detection System**, matching the offline Scikit-Learn OIN-10 Decision Tree (`decision_tree_classifier.h`) and Q12 fixed-point verification (`scale = 4096`).

---

## 🏗️ 6-Stage RTL Pipeline Hierarchy (`rtl/`)

| Stage | Module | Function & Low-Power Hardware Techniques |
|---|---|---|
| **1** | [`moving_avg_filter.v`](./rtl/moving_avg_filter.v) | Parameterized $2^k$-tap (default 4-tap) digital MA filter for 4 FSRs + 6 IMU axes (`>>> 2` shift divide, zero multipliers, operand isolation) |
| **2** | [`fixed_window_processor.v`](./rtl/fixed_window_processor.v) | 10-channel circular BRAM ring buffer (`WINDOW_SIZE = 50`, `STEP_SIZE = 25`, 50% overlap); prevents ~16k FF bloat |
| **3** | [`feature_extractor.v`](./rtl/feature_extractor.v) | Q12/Q16 feature extraction (`SVM`, `GM`, shift-add `Jerk * 50`, shifted-mean variance `SVM_std`, restoring dividers for plantar ratios) |
| **4** | [`multimodal_feature_fusion.v`](./rtl/multimodal_feature_fusion.v) | Synchronizes IMU kinematics + plantar ratios into unified 10-feature bus with unloading (`< 35%`) & soft-fall collapse flags |
| **5** | [`decision_tree_engine.v`](./rtl/decision_tree_engine.v) | Fixed-point comparator tree matching `classify_oin_window()` with deterministic 1-cycle latency (`<=` only, 0 DSPs) |
| **6** | [`temporal_verifier.v`](./rtl/temporal_verifier.v) | Causal **2-of-3** shift-register filter, dual-path trigger, and 5-state post-impact stillness verifier (`emergency_confirmed`) |
| **Top** | [`smart_insole_rtl_top.v`](./rtl/smart_insole_rtl_top.v) | Structural wrapper connecting Stages 1–6 with `rst_n`, clock-enable `en`, `filter_bypass`, and `alarm_cancel` |

---

## 🧪 Verification & Vivado 2025.2 Workflow

### Step 1: Regenerate Q12 Golden Vectors (Optional)
Extracts real `walk`, `run`, and `fall` clips from `01_Training_Data_and_Analysis/subject8_cappimu_raw_verified.csv` plus all 7,753 windows from `orientation_invariant_features_subject8.csv`:
```powershell
.venv\Scripts\python.exe 06_VLSI_RTL_Vivado\scripts\generate_test_vectors.py
```

### Step 2: Run Full Vivado 2025.2 Flow (Batch TCL)
Runs Behavioral RTL Simulation + SAIF switching capture, Artix-7 (`xc7a35tcpg236-1`) Synthesis & Place-and-Route, and exports Utilization, Timing, Power, and Latency reports into [`reports/`](./reports/):
```powershell
C:\AMDDesignTools\2025.2\Vivado\bin\vivado.bat -mode batch -source 06_VLSI_RTL_Vivado\scripts\run_vivado.tcl
```

### Step 3: Using Vivado 2025.2 GUI
1. Launch **Vivado 2025.2**, open **Tools > Run Tcl Script...**, and select `06_VLSI_RTL_Vivado/scripts/run_vivado.tcl` (or create a project targeting `xc7a35tcpg236-1` and add `rtl/*.v`, `tb/tb_smart_insole_rtl.v`, `tb/*.hex`, and `scripts/constraints.xdc`).
2. Click **Run Simulation > Run Behavioral Simulation** to inspect waveforms (`u_dut`), `raw_fall_pred`, `state_out`, and `emergency_confirmed`.
3. Open **Reports** after Implementation (`reports/01_utilization_report.rpt`, `02_timing_summary.rpt`, `03_power_report.rpt`, `04_latency_and_summary.txt`).
4. *(Optional)* If targeting a physical FPGA board (e.g., Basys-3), assign package pins in `constraints.xdc` (e.g., via a compact SPI/UART bridge wrapper) and set `RUN_BITSTREAM 1` in `run_vivado.tcl`.

---

## 📊 Verified Hardware Evaluation Summary (`xc7a35tcpg236-1` @ 100 MHz, Vivado 2025.2)

| Metric | Measured Result | Notes / Report Source |
|---|---|---|
| **Phase 1 Decision Tree (7,753 windows)** | **0 / 7,753 mismatches (100% pass)** | [`tb_smart_insole_rtl.v`](./tb/tb_smart_insole_rtl.v) vs `dt_golden_vectors.hex` |
| **Phase 2 End-to-End 6-Stage Pipeline** | **0 / 34 window mismatches (6 / 6 emergencies)** | Real CAPPIMU walk, run, fall & immobility stream |
| **Window Processing Latency** | **181 cycles** (`1.810 µs` @ 100 MHz / `3.620 µs` @ 50 MHz) | [`reports/04_latency_and_summary.txt`](./reports/04_latency_and_summary.txt) |
| **Slice LUTs** | **6,353 / 20,800 (30.54%)** | Decision Tree Engine uses only **2 LUTs, 2 FFs, 0 DSPs** |
| **Flip-Flops (Slice Registers)** | **9,277 / 41,600 (22.30%)** | [`reports/01_utilization_report.rpt`](./reports/01_utilization_report.rpt) |
| **Block RAM Tiles** | **4.5 / 50 (9.00%)** (`4 RAMB36E1 + 1 RAMB18E1`) | Circular window ring buffer (`fixed_window_processor`) |
| **DSP48E1 Blocks** | **17 / 90 (18.89%)** | Pipelined `25x25` IMU squaring & `17x17` variance |
| **Timing Closure (`100 MHz` clock)** | **MET** (`WNS = +0.103 ns`, `WHS = +0.046 ns`, `Fmax = 101.04 MHz`) | [`reports/02_timing_summary.rpt`](./reports/02_timing_summary.rpt) |
| **Total On-Chip Power (with SAIF)** | **0.127 W** (Dynamic: `0.058 W`, Static: `0.069 W`, Temp: `25.6 °C`) | [`reports/03_power_report.rpt`](./reports/03_power_report.rpt) |
