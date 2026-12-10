// =============================================================================
// Module:      smart_insole_rtl_top.v
// Level:       Top-Level Wrapper (6-Stage Low-Power Sensor Processing Engine)
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Artix-7 xc7a35tcpg236-1, Verilog-2001)
// Description: Integrates all 6 pipeline stages in order:
//                1. moving_avg_filter
//                2. fixed_window_processor
//                3. feature_extractor
//                4. multimodal_feature_fusion
//                5. decision_tree_engine
//                6. temporal_verifier
// =============================================================================
`timescale 1ns / 1ps

module smart_insole_rtl_top #(
    parameter DATA_WIDTH             = 32,
    parameter FRAC_BITS              = 12,   // Q12 default (scale = 4096); 16 for Q16
    parameter TAPS_LOG2              = 2,    // 4-tap MA filter
    parameter WINDOW_SIZE            = 50,   // 1.0 s @ 50 Hz
    parameter STEP_SIZE              = 25,   // 50% overlap (0.5 s hop)
    parameter IMPACT_SHOCK_MPS2_X100 = 2000, // 20.00 m/s^2
    parameter STILLNESS_STD_X100     = 120,  // 1.20 m/s^2
    parameter IMPACT_SETTLE_WINS     = 2,
    parameter STILLNESS_REQ_WINS     = 3,
    parameter COUNTDOWN_WINS         = 4
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         filter_bypass,
    input  wire                         alarm_cancel,
    input  wire                         valid_in,
    // 6-DOF IMU + 4 Plantar FSR Inputs (signed fixed-point Q[FRAC_BITS])
    input  wire signed [DATA_WIDTH-1:0] ax_in,
    input  wire signed [DATA_WIDTH-1:0] ay_in,
    input  wire signed [DATA_WIDTH-1:0] az_in,
    input  wire signed [DATA_WIDTH-1:0] gx_in,
    input  wire signed [DATA_WIDTH-1:0] gy_in,
    input  wire signed [DATA_WIDTH-1:0] gz_in,
    input  wire signed [DATA_WIDTH-1:0] fsr_heel_in,
    input  wire signed [DATA_WIDTH-1:0] fsr_mid1_in,
    input  wire signed [DATA_WIDTH-1:0] fsr_mid2_in,
    input  wire signed [DATA_WIDTH-1:0] fsr_toe_in,
    input  wire signed [DATA_WIDTH-1:0] p_baseline_in,
    // Pipeline & Emergency Outputs
    output wire                         window_busy,
    output wire                         feature_valid,
    output wire                         dt_valid,
    output wire                         verifier_valid,
    output wire                         raw_fall_pred,
    output wire                         temporal_fall_flag,
    output wire                         fall_trigger_event,
    output wire                         stillness_confirmed,
    output wire                         countdown_active,
    output wire                         buzzer_alert,
    output wire                         emergency_confirmed,
    output wire [2:0]                   state_out
);
    // Stage 1 -> Stage 2 wires
    wire                         s1_valid;
    wire signed [DATA_WIDTH-1:0] s1_ax, s1_ay, s1_az, s1_gx, s1_gy, s1_gz;
    wire signed [DATA_WIDTH-1:0] s1_heel, s1_mid1, s1_mid2, s1_toe;

    // Stage 2 -> Stage 3 wires
    wire                         s2_win_valid, s2_win_start, s2_win_last;
    wire [5:0]                   s2_win_idx;
    wire signed [DATA_WIDTH-1:0] s2_ax, s2_ay, s2_az, s2_gx, s2_gy, s2_gz;
    wire signed [DATA_WIDTH-1:0] s2_heel, s2_mid1, s2_mid2, s2_toe;

    // Stage 3 -> Stage 4 wires
    wire                         s3_feat_valid;
    wire signed [DATA_WIDTH-1:0] s3_svm_max, s3_svm_min, s3_svm_range, s3_svm_std;
    wire signed [DATA_WIDTH-1:0] s3_gm_max, s3_gm_range, s3_jerk_max;
    wire signed [DATA_WIDTH-1:0] s3_pmin_ratio, s3_pdrop_range, s3_heel_mean, s3_p_last;

    // Stage 4 -> Stage 5 & 6 wires
    wire                         s4_fusion_valid;
    wire [10*DATA_WIDTH-1:0]     s4_feature_bus;
    wire signed [DATA_WIDTH-1:0] s4_svm_max, s4_svm_min, s4_svm_range, s4_svm_std;
    wire signed [DATA_WIDTH-1:0] s4_gm_max, s4_gm_range, s4_jerk_max;
    wire signed [DATA_WIDTH-1:0] s4_pmin_ratio, s4_pdrop_range, s4_heel_mean;
    wire                         s4_p_unloaded, s4_soft_fall_p;

    // Align Stage 4 flags/features with 1-cycle Stage 5 Decision Tree latency
    reg signed [DATA_WIDTH-1:0] s5_svm_max_d1, s5_svm_std_d1, s5_gm_max_d1, s5_jerk_max_d1;
    reg                         s5_p_unloaded_d1, s5_soft_fall_p_d1;

    always @(posedge clk) begin
        if (!rst_n) begin
            s5_svm_max_d1    <= {DATA_WIDTH{1'b0}};
            s5_svm_std_d1    <= {DATA_WIDTH{1'b0}};
            s5_gm_max_d1     <= {DATA_WIDTH{1'b0}};
            s5_jerk_max_d1   <= {DATA_WIDTH{1'b0}};
            s5_p_unloaded_d1 <= 1'b0;
            s5_soft_fall_p_d1<= 1'b0;
        end else if (en && s4_fusion_valid) begin
            s5_svm_max_d1    <= s4_svm_max;
            s5_svm_std_d1    <= s4_svm_std;
            s5_gm_max_d1     <= s4_gm_max;
            s5_jerk_max_d1   <= s4_jerk_max;
            s5_p_unloaded_d1 <= s4_p_unloaded;
            s5_soft_fall_p_d1<= s4_soft_fall_p;
        end
    end

    // Stage 1: Moving-Average Digital Filter
    moving_avg_filter #(
        .DATA_WIDTH(DATA_WIDTH),
        .TAPS_LOG2(TAPS_LOG2)
    ) u_stage1_ma_filter (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .filter_bypass(filter_bypass),
        .valid_in(valid_in),
        .ax_in(ax_in),   .ay_in(ay_in),   .az_in(az_in),
        .gx_in(gx_in),   .gy_in(gy_in),   .gz_in(gz_in),
        .heel_in(fsr_heel_in), .mid1_in(fsr_mid1_in), .mid2_in(fsr_mid2_in), .toe_in(fsr_toe_in),
        .valid_out(s1_valid),
        .ax_out(s1_ax),  .ay_out(s1_ay),  .az_out(s1_az),
        .gx_out(s1_gx),  .gy_out(s1_gy),  .gz_out(s1_gz),
        .heel_out(s1_heel), .mid1_out(s1_mid1), .mid2_out(s1_mid2), .toe_out(s1_toe)
    );

    // Stage 2: Fixed-Duration Windowing Buffer
    fixed_window_processor #(
        .DATA_WIDTH(DATA_WIDTH),
        .WINDOW_SIZE(WINDOW_SIZE),
        .STEP_SIZE(STEP_SIZE)
    ) u_stage2_window_proc (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .valid_in(s1_valid),
        .ax_in(s1_ax),   .ay_in(s1_ay),   .az_in(s1_az),
        .gx_in(s1_gx),   .gy_in(s1_gy),   .gz_in(s1_gz),
        .heel_in(s1_heel), .mid1_in(s1_mid1), .mid2_in(s1_mid2), .toe_in(s1_toe),
        .win_valid(s2_win_valid),
        .win_start(s2_win_start),
        .win_last(s2_win_last),
        .win_idx(s2_win_idx),
        .busy(window_busy),
        .ax_out(s2_ax),  .ay_out(s2_ay),  .az_out(s2_az),
        .gx_out(s2_gx),  .gy_out(s2_gy),  .gz_out(s2_gz),
        .heel_out(s2_heel), .mid1_out(s2_mid1), .mid2_out(s2_mid2), .toe_out(s2_toe)
    );

    // Stage 3: Statistical & Gait Feature Extraction
    feature_extractor #(
        .DATA_WIDTH(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS),
        .WINDOW_SIZE(WINDOW_SIZE)
    ) u_stage3_feat_ext (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .win_valid(s2_win_valid),
        .win_start(s2_win_start),
        .win_last(s2_win_last),
        .win_idx(s2_win_idx),
        .ax_in(s2_ax),   .ay_in(s2_ay),   .az_in(s2_az),
        .gx_in(s2_gx),   .gy_in(s2_gy),   .gz_in(s2_gz),
        .heel_in(s2_heel), .mid1_in(s2_mid1), .mid2_in(s2_mid2), .toe_in(s2_toe),
        .p_baseline_in(p_baseline_in),
        .feat_valid(s3_feat_valid),
        .svm_max_out(s3_svm_max),
        .svm_min_out(s3_svm_min),
        .svm_range_out(s3_svm_range),
        .svm_std_out(s3_svm_std),
        .gm_max_out(s3_gm_max),
        .gm_range_out(s3_gm_range),
        .jerk_max_out(s3_jerk_max),
        .p_total_min_ratio_out(s3_pmin_ratio),
        .p_drop_range_out(s3_pdrop_range),
        .heel_ratio_mean_out(s3_heel_mean),
        .p_total_last_out(s3_p_last)
    );

    assign feature_valid = s3_feat_valid;

    // Stage 4: Multimodal Feature Fusion
    multimodal_feature_fusion #(
        .DATA_WIDTH(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS)
    ) u_stage4_fusion (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .feat_valid(s3_feat_valid),
        .svm_max_in(s3_svm_max),
        .svm_min_in(s3_svm_min),
        .svm_range_in(s3_svm_range),
        .svm_std_in(s3_svm_std),
        .gm_max_in(s3_gm_max),
        .gm_range_in(s3_gm_range),
        .jerk_max_in(s3_jerk_max),
        .p_total_min_ratio_in(s3_pmin_ratio),
        .p_drop_range_in(s3_pdrop_range),
        .heel_ratio_mean_in(s3_heel_mean),
        .p_total_last_in(s3_p_last),
        .p_baseline_in(p_baseline_in),
        .fusion_valid(s4_fusion_valid),
        .fused_feature_bus(s4_feature_bus),
        .svm_max_out(s4_svm_max),
        .svm_min_out(s4_svm_min),
        .svm_range_out(s4_svm_range),
        .svm_std_out(s4_svm_std),
        .gm_max_out(s4_gm_max),
        .gm_range_out(s4_gm_range),
        .jerk_max_out(s4_jerk_max),
        .p_total_min_ratio_out(s4_pmin_ratio),
        .p_drop_range_out(s4_pdrop_range),
        .heel_ratio_mean_out(s4_heel_mean),
        .pressure_unloaded_flag(s4_p_unloaded),
        .soft_fall_pressure_flag(s4_soft_fall_p)
    );

    // Stage 5: Decision Tree Inference Engine
    decision_tree_engine #(
        .DATA_WIDTH(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS)
    ) u_stage5_dt (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .fusion_valid(s4_fusion_valid),
        .svm_max_in(s4_svm_max),
        .svm_min_in(s4_svm_min),
        .svm_range_in(s4_svm_range),
        .svm_std_in(s4_svm_std),
        .gm_max_in(s4_gm_max),
        .gm_range_in(s4_gm_range),
        .jerk_max_in(s4_jerk_max),
        .p_total_min_ratio_in(s4_pmin_ratio),
        .p_drop_range_in(s4_pdrop_range),
        .heel_ratio_mean_in(s4_heel_mean),
        .dt_valid(dt_valid),
        .raw_fall_pred(raw_fall_pred)
    );

    // Stage 6: Causal 2-of-3 Temporal Event Verification
    temporal_verifier #(
        .DATA_WIDTH(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS),
        .IMPACT_SHOCK_MPS2_X100(IMPACT_SHOCK_MPS2_X100),
        .STILLNESS_STD_X100(STILLNESS_STD_X100),
        .IMPACT_SETTLE_WINS(IMPACT_SETTLE_WINS),
        .STILLNESS_REQ_WINS(STILLNESS_REQ_WINS),
        .COUNTDOWN_WINS(COUNTDOWN_WINS)
    ) u_stage6_temporal (
        .clk(clk),
        .rst_n(rst_n),
        .en(en),
        .alarm_cancel(alarm_cancel),
        .dt_valid(dt_valid),
        .raw_fall_pred(raw_fall_pred),
        .svm_max_in(s5_svm_max_d1),
        .svm_std_in(s5_svm_std_d1),
        .gm_max_in(s5_gm_max_d1),
        .jerk_max_in(s5_jerk_max_d1),
        .pressure_unloaded_flag(s5_p_unloaded_d1),
        .soft_fall_pressure_flag(s5_soft_fall_p_d1),
        .verifier_valid(verifier_valid),
        .temporal_fall_flag(temporal_fall_flag),
        .fall_trigger_event(fall_trigger_event),
        .stillness_confirmed(stillness_confirmed),
        .countdown_active(countdown_active),
        .buzzer_alert(buzzer_alert),
        .emergency_confirmed(emergency_confirmed),
        .state_out(state_out)
    );

endmodule
