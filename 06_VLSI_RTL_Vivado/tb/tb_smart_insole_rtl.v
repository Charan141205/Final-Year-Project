// =============================================================================
// Testbench:   tb_smart_insole_rtl.v
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 xsim (Verilog-2001)
// Description: Self-checking testbench performing two verification passes:
//                Phase 1: Exhaustive 7,753-window Q12 Decision Tree check vs
//                         golden Python/C outputs (dt_golden_vectors.hex)
//                Phase 2: End-to-end 6-stage RTL pipeline test on real CAPPIMU
//                         walk, high-impact run, real fall, and post-fall
//                         immobility stream (sensor_stream_vectors.hex vs
//                         window_golden_outputs.hex), plus alarm_cancel check.
//              Also measures exact window latency and dumps VCD activity.
// =============================================================================
`timescale 1ns / 1ps

module tb_smart_insole_rtl;

    localparam integer DATA_WIDTH     = 32;
    localparam integer FRAC_BITS      = 12;
    localparam integer NUM_DT_VECTORS = 7753;
    localparam integer MAX_SAMPLES    = 2000;
    localparam integer MAX_WINDOWS    = 200;

    // 100 MHz clock (10 ns period)
    localparam integer CLK_PERIOD_NS = 10;

    reg clk;
    reg rst_n;
    reg en;
    reg filter_bypass;
    reg alarm_cancel;
    reg valid_in;

    reg signed [DATA_WIDTH-1:0] ax_in, ay_in, az_in;
    reg signed [DATA_WIDTH-1:0] gx_in, gy_in, gz_in;
    reg signed [DATA_WIDTH-1:0] fsr_heel_in, fsr_mid1_in, fsr_mid2_in, fsr_toe_in;
    reg signed [DATA_WIDTH-1:0] p_baseline_in;

    wire       window_busy;
    wire       feature_valid;
    wire       dt_valid;
    wire       verifier_valid;
    wire       raw_fall_pred;
    wire       temporal_fall_flag;
    wire       fall_trigger_event;
    wire       stillness_confirmed;
    wire       countdown_active;
    wire       buzzer_alert;
    wire       emergency_confirmed;
    wire [2:0] state_out;

    // Phase 1 standalone Decision Tree Engine signals
    reg                         dt_u_valid_in;
    reg signed [DATA_WIDTH-1:0] dt_u_svm_max, dt_u_svm_min, dt_u_svm_range, dt_u_svm_std;
    reg signed [DATA_WIDTH-1:0] dt_u_gm_max, dt_u_gm_range, dt_u_jerk_max;
    reg signed [DATA_WIDTH-1:0] dt_u_pmin_r, dt_u_pdrop_r, dt_u_heel_m;
    wire                        dt_u_valid_out;
    wire                        dt_u_pred_out;

    // Top-Level 6-Stage DUT
    smart_insole_rtl_top #(
        .DATA_WIDTH(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS),
        .TAPS_LOG2(2),
        .WINDOW_SIZE(50),
        .STEP_SIZE(25),
        .IMPACT_SHOCK_MPS2_X100(2000),
        .STILLNESS_STD_X100(120),
        .IMPACT_SETTLE_WINS(2),
        .STILLNESS_REQ_WINS(3),
        .COUNTDOWN_WINS(4)
    ) u_dut (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .filter_bypass(filter_bypass),
        .alarm_cancel(alarm_cancel),
        .valid_in(valid_in),
        .ax_in(ax_in),
        .ay_in(ay_in),
        .az_in(az_in),
        .gx_in(gx_in),
        .gy_in(gy_in),
        .gz_in(gz_in),
        .fsr_heel_in(fsr_heel_in),
        .fsr_mid1_in(fsr_mid1_in),
        .fsr_mid2_in(fsr_mid2_in),
        .fsr_toe_in(fsr_toe_in),
        .p_baseline_in(p_baseline_in),
        .window_busy(window_busy),
        .feature_valid(feature_valid),
        .dt_valid(dt_valid),
        .verifier_valid(verifier_valid),
        .raw_fall_pred(raw_fall_pred),
        .temporal_fall_flag(temporal_fall_flag),
        .fall_trigger_event(fall_trigger_event),
        .stillness_confirmed(stillness_confirmed),
        .countdown_active(countdown_active),
        .buzzer_alert(buzzer_alert),
        .emergency_confirmed(emergency_confirmed),
        .state_out(state_out)
    );

    // Phase 1 Direct Decision Tree Verification Instance
    decision_tree_engine #(
        .DATA_WIDTH(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS)
    ) u_dt_unit (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .fusion_valid(dt_u_valid_in),
        .svm_max_in(dt_u_svm_max),
        .svm_min_in(dt_u_svm_min),
        .svm_range_in(dt_u_svm_range),
        .svm_std_in(dt_u_svm_std),
        .gm_max_in(dt_u_gm_max),
        .gm_range_in(dt_u_gm_range),
        .jerk_max_in(dt_u_jerk_max),
        .p_total_min_ratio_in(dt_u_pmin_r),
        .p_drop_range_in(dt_u_pdrop_r),
        .heel_ratio_mean_in(dt_u_heel_m),
        .dt_valid(dt_u_valid_out),
        .raw_fall_pred(dt_u_pred_out)
    );

    // Golden Vector Memories
    reg [323:0] dt_mem      [0:NUM_DT_VECTORS-1];
    reg [31:0]  cfg_mem     [0:2];
    reg [319:0] stream_mem  [0:MAX_SAMPLES-1];
    reg [271:0] win_exp_mem [0:MAX_WINDOWS-1];

    integer i, num_samples, num_windows;
    integer dt_mismatches, pipe_mismatches;
    integer cycle_cnt, trigger_cycle, win_latency_cycles;
    integer emg_seen;
    reg [323:0] dt_vec;
    reg [319:0] smp_vec;
    reg [271:0] exp_vec;

    // Expected unpacked fields per window
    reg        exp_raw_pred;
    reg        exp_temp_trig;
    reg [2:0]  exp_state;
    reg        exp_emg;
    reg signed [31:0] exp_svm_max, exp_svm_min, exp_svm_std, exp_gm_max;
    reg signed [31:0] exp_jerk_max, exp_pmin_r, exp_pdrop_r, exp_heel_m;

    // Clock & cycle counter
    initial clk = 1'b0;
    always #(CLK_PERIOD_NS / 2) clk = ~clk;

    always @(posedge clk) begin
        if (!rst_n)
            cycle_cnt <= 0;
        else
            cycle_cnt <= cycle_cnt + 1;
    end

    initial begin
        $dumpfile("smart_insole_rtl.vcd");
        $dumpvars(0, u_dut);

        // Load golden hex files
        $readmemh("dt_golden_vectors.hex", dt_mem);
        $readmemh("stream_config.hex", cfg_mem);
        $readmemh("sensor_stream_vectors.hex", stream_mem);
        $readmemh("window_golden_outputs.hex", win_exp_mem);

        num_samples   = cfg_mem[0];
        num_windows   = cfg_mem[1];
        p_baseline_in = cfg_mem[2];

        // Initialize signals
        rst_n         = 1'b0;
        en            = 1'b1;
        filter_bypass = 1'b0;
        alarm_cancel  = 1'b0;
        valid_in      = 1'b0;
        ax_in = 0; ay_in = 0; az_in = 0;
        gx_in = 0; gy_in = 0; gz_in = 0;
        fsr_heel_in = 0; fsr_mid1_in = 0; fsr_mid2_in = 0; fsr_toe_in = 0;

        dt_u_valid_in = 1'b0;
        dt_u_svm_max = 0; dt_u_svm_min = 0; dt_u_svm_range = 0; dt_u_svm_std = 0;
        dt_u_gm_max = 0; dt_u_gm_range = 0; dt_u_jerk_max = 0;
        dt_u_pmin_r = 0; dt_u_pdrop_r = 0; dt_u_heel_m = 0;

        dt_mismatches      = 0;
        pipe_mismatches    = 0;
        win_latency_cycles = 0;
        emg_seen           = 0;

        repeat (5) @(posedge clk);
        rst_n = 1'b1;
        @(posedge clk);

        $display("====================================================================");
        $display(" PHASE 1: Q12 DECISION TREE GOLDEN VERIFICATION (%0d WINDOWS)", NUM_DT_VECTORS);
        $display("====================================================================");

        for (i = 0; i < NUM_DT_VECTORS; i = i + 1) begin
            dt_vec = dt_mem[i];
            @(negedge clk);
            dt_u_valid_in  = 1'b1;
            dt_u_svm_max   = dt_vec[323:292];
            dt_u_svm_min   = dt_vec[291:260];
            dt_u_svm_range = dt_vec[259:228];
            dt_u_svm_std   = dt_vec[227:196];
            dt_u_gm_max    = dt_vec[195:164];
            dt_u_gm_range  = dt_vec[163:132];
            dt_u_jerk_max  = dt_vec[131:100];
            dt_u_pmin_r    = dt_vec[99:68];
            dt_u_pdrop_r   = dt_vec[67:36];
            dt_u_heel_m    = dt_vec[35:4];
            @(posedge clk);
            #1;
            if (!dt_u_valid_out || (dt_u_pred_out !== dt_vec[0])) begin
                dt_mismatches = dt_mismatches + 1;
                if (dt_mismatches <= 10)
                    $display("[DT FAIL] idx=%0d exp=%b got=%b", i, dt_vec[0], dt_u_pred_out);
            end
        end
        @(negedge clk);
        dt_u_valid_in = 1'b0;
        $display("[PHASE 1 RESULT] Decision Tree Mismatches: %0d / %0d", dt_mismatches, NUM_DT_VECTORS);

        $display("====================================================================");
        $display(" PHASE 2: END-TO-END 6-STAGE PIPELINE VERIFICATION (%0d SAMPLES, %0d WINDOWS)", num_samples, num_windows);
        $display("====================================================================");

        begin : b_stream
            integer win_idx_cnt;
            win_idx_cnt = 0;

            for (i = 0; i < num_samples; i = i + 1) begin
                smp_vec = stream_mem[i];
                @(negedge clk);
                valid_in    = 1'b1;
                ax_in       = smp_vec[319:288];
                ay_in       = smp_vec[287:256];
                az_in       = smp_vec[255:224];
                gx_in       = smp_vec[223:192];
                gy_in       = smp_vec[191:160];
                gz_in       = smp_vec[159:128];
                fsr_heel_in = smp_vec[127:96];
                fsr_mid1_in = smp_vec[95:64];
                fsr_mid2_in = smp_vec[63:32];
                fsr_toe_in  = smp_vec[31:0];

                @(posedge clk);
                if ((i >= 49) && (((i - 49) % 25) == 0)) begin
                    trigger_cycle = cycle_cnt;
                end

                @(negedge clk);
                valid_in = 1'b0;

                // Wait for window processing completion when triggering sample arrives
                if ((i >= 49) && (((i - 49) % 25) == 0)) begin
                    while (!verifier_valid) @(posedge clk);
                    #1;

                    if (win_latency_cycles == 0)
                        win_latency_cycles = cycle_cnt - trigger_cycle;

                    exp_vec       = win_exp_mem[win_idx_cnt];
                    exp_raw_pred  = exp_vec[268];
                    exp_temp_trig = exp_vec[264];
                    exp_state     = exp_vec[262:260];
                    exp_emg       = exp_vec[256];
                    exp_svm_max   = exp_vec[255:224];
                    exp_svm_min   = exp_vec[223:192];
                    exp_svm_std   = exp_vec[191:160];
                    exp_gm_max    = exp_vec[159:128];
                    exp_jerk_max  = exp_vec[127:96];
                    exp_pmin_r    = exp_vec[95:64];
                    exp_pdrop_r   = exp_vec[63:32];
                    exp_heel_m    = exp_vec[31:0];

                    if (emergency_confirmed)
                        emg_seen = emg_seen + 1;

                    if ((raw_fall_pred       !== exp_raw_pred)  ||
                        (temporal_fall_flag  !== exp_temp_trig) ||
                        (state_out           !== exp_state)     ||
                        (emergency_confirmed !== exp_emg)       ||
                        (u_dut.u_stage4_fusion.svm_max_out           !== exp_svm_max)  ||
                        (u_dut.u_stage4_fusion.svm_min_out           !== exp_svm_min)  ||
                        (u_dut.u_stage4_fusion.svm_std_out           !== exp_svm_std)  ||
                        (u_dut.u_stage4_fusion.gm_max_out            !== exp_gm_max)   ||
                        (u_dut.u_stage4_fusion.jerk_max_out          !== exp_jerk_max) ||
                        (u_dut.u_stage4_fusion.p_total_min_ratio_out !== exp_pmin_r)   ||
                        (u_dut.u_stage4_fusion.p_drop_range_out      !== exp_pdrop_r)  ||
                        (u_dut.u_stage4_fusion.heel_ratio_mean_out   !== exp_heel_m)) begin
                        pipe_mismatches = pipe_mismatches + 1;
                        $display("[PIPE FAIL] win=%0d raw(exp=%b got=%b) tmp(exp=%b got=%b) st(exp=%0d got=%0d) emg(exp=%b got=%b)",
                                 win_idx_cnt, exp_raw_pred, raw_fall_pred,
                                 exp_temp_trig, temporal_fall_flag,
                                 exp_state, state_out,
                                 exp_emg, emergency_confirmed);
                        $display("            SVM_max(exp=%0d got=%0d) SVM_std(exp=%0d got=%0d) GM_max(exp=%0d got=%0d) Pmin(exp=%0d got=%0d)",
                                 exp_svm_max, u_dut.u_stage4_fusion.svm_max_out,
                                 exp_svm_std, u_dut.u_stage4_fusion.svm_std_out,
                                 exp_gm_max,  u_dut.u_stage4_fusion.gm_max_out,
                                 exp_pmin_r,  u_dut.u_stage4_fusion.p_total_min_ratio_out);
                    end

                    win_idx_cnt = win_idx_cnt + 1;
                end
            end
        end

        // Verify alarm_cancel resets STATE_ALARM_DISPATCHED cleanly back to STATE_MONITORING (0)
        @(negedge clk);
        alarm_cancel = 1'b1;
        @(posedge clk);
        @(negedge clk);
        alarm_cancel = 1'b0;
        #1;
        if (emergency_confirmed !== 1'b0 || state_out !== 3'd0) begin
            pipe_mismatches = pipe_mismatches + 1;
            $display("[CANCEL FAIL] state_out=%0d emg=%b after alarm_cancel", state_out, emergency_confirmed);
        end

        $display("====================================================================");
        $display(" SIMULATION VERIFICATION SUMMARY");
        $display("--------------------------------------------------------------------");
        $display(" Phase 1 Decision Tree Mismatches : %0d / %0d", dt_mismatches, NUM_DT_VECTORS);
        $display(" Phase 2 6-Stage Mismatches       : %0d / %0d windows", pipe_mismatches, num_windows);
        $display(" Emergency Confirmed Assertions   : %0d windows (expected 6)", emg_seen);
        $display(" Window Processing Latency        : %0d cycles (%.3f us @ 100 MHz | %.3f us @ 50 MHz)",
                 win_latency_cycles,
                 win_latency_cycles * 0.010,
                 win_latency_cycles * 0.020);
        if (dt_mismatches == 0 && pipe_mismatches == 0 && emg_seen > 0) begin
            $display(" OVERALL TEST RESULT              : PASS (0 MISMATCHES)");
        end else begin
            $display(" OVERALL TEST RESULT              : FAIL");
        end
        $display("====================================================================");

        $finish;
    end

endmodule
