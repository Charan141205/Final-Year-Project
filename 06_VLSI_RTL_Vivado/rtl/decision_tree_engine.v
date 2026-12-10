// =============================================================================
// Module:      decision_tree_engine.v
// Stage:       5 of 6 - OIN-10 Fixed-Point Decision Tree Classifier
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Verilog-2001)
// Description: Exact Q12/Q16 fixed-point translation of classify_oin_window()
//              from 05_ESP32_Firmware/smart_insole_fall_detector/decision_tree_classifier.h.
//              Uses pure signed <= comparisons with deterministic 1-cycle latency.
// =============================================================================
`timescale 1ns / 1ps

module decision_tree_engine #(
    parameter DATA_WIDTH = 32,
    parameter FRAC_BITS  = 12
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         fusion_valid,
    input  wire signed [DATA_WIDTH-1:0] svm_max_in,
    input  wire signed [DATA_WIDTH-1:0] svm_min_in,
    input  wire signed [DATA_WIDTH-1:0] svm_range_in,
    input  wire signed [DATA_WIDTH-1:0] svm_std_in,
    input  wire signed [DATA_WIDTH-1:0] gm_max_in,
    input  wire signed [DATA_WIDTH-1:0] gm_range_in,
    input  wire signed [DATA_WIDTH-1:0] jerk_max_in,
    input  wire signed [DATA_WIDTH-1:0] p_total_min_ratio_in,
    input  wire signed [DATA_WIDTH-1:0] p_drop_range_in,
    input  wire signed [DATA_WIDTH-1:0] heel_ratio_mean_in,
    output reg                          dt_valid,
    output reg                          raw_fall_pred
);
    // Exact quantized split thresholds (64-bit intermediate prevents overflow up to Q16+)
    localparam signed [DATA_WIDTH-1:0] T_GM_1_24   = (64'd124   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_10_03 = (64'd1003  * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_5_08  = (64'd508   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_STD_1_00  = (64'd100   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_JERK_249  = (64'd24919 * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_RNG_1_19  = (64'd119   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_10_42 = (64'd1042  * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_DROP_0_55 = (64'd55    * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_11_07 = (64'd1107  * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_DROP_0_12 = (64'd12    * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_9_03  = (64'd903   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_5_93  = (64'd593   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_GRNG_5_81 = (64'd581   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_GM_1_90   = (64'd190   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_HEEL_0_01 = (64'd1     * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_RNG_7_80  = (64'd780   * (64'd1 << FRAC_BITS) + 64'd50)   / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_TINY_0001 = (64'd1     * (64'd1 << FRAC_BITS) + 64'd5000) / 64'd10000;

    reg tree_pred_comb;

    always @(*) begin
        if (gm_max_in <= T_GM_1_24) begin
            if (svm_max_in <= T_SVM_10_03) begin
                tree_pred_comb = 1'b0;
            end else begin
                if (svm_min_in <= T_SVM_5_08) begin
                    if (svm_std_in <= T_STD_1_00) begin
                        tree_pred_comb = (jerk_max_in <= T_JERK_249) ? 1'b0 : 1'b1;
                    end else begin
                        tree_pred_comb = 1'b0;
                    end
                end else begin
                    if (svm_range_in <= T_RNG_1_19) begin
                        tree_pred_comb = (svm_max_in <= T_SVM_10_42) ? 1'b0 : 1'b1;
                    end else begin
                        tree_pred_comb = 1'b0;
                    end
                end
            end
        end else begin // gm_max_in > 1.24 rad/s
            if (p_drop_range_in <= T_DROP_0_55) begin
                if (svm_max_in <= T_SVM_11_07) begin
                    tree_pred_comb = 1'b1;
                end else begin
                    if (p_drop_range_in <= T_DROP_0_12) begin
                        tree_pred_comb = 1'b1;
                    end else begin
                        tree_pred_comb = (svm_min_in <= T_SVM_9_03) ? 1'b1 : 1'b0;
                    end
                end
            end else begin // p_drop_range_in > 0.55
                if (svm_min_in <= T_SVM_5_93) begin
                    if (gm_range_in <= T_GRNG_5_81) begin
                        tree_pred_comb = (gm_max_in <= T_GM_1_90) ? 1'b0 : 1'b1;
                    end else begin
                        tree_pred_comb = (heel_ratio_mean_in <= T_HEEL_0_01) ? 1'b1 : 1'b0;
                    end
                end else begin
                    if (svm_range_in <= T_RNG_7_80) begin
                        tree_pred_comb = (heel_ratio_mean_in <= T_TINY_0001) ? 1'b0 : 1'b1;
                    end else begin
                        tree_pred_comb = (p_total_min_ratio_in <= T_TINY_0001) ? 1'b0 : 1'b1;
                    end
                end
            end
        end
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            dt_valid      <= 1'b0;
            raw_fall_pred <= 1'b0;
        end else if (en) begin
            dt_valid <= fusion_valid;
            if (fusion_valid) begin
                raw_fall_pred <= tree_pred_comb;
            end
        end else begin
            dt_valid <= 1'b0;
        end
    end

endmodule
