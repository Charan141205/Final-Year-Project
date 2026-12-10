// =============================================================================
// Module:      multimodal_feature_fusion.v
// Stage:       4 of 6 - Multimodal Feature Fusion Unit
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Verilog-2001)
// Description: Synchronizes and packs the 7 IMU kinematic features with the
//              3 plantar pressure features into the unified OIN-10 feature bus,
//              and computes hardware-fused plantar unloading & soft-fall flags.
// =============================================================================
`timescale 1ns / 1ps

module multimodal_feature_fusion #(
    parameter DATA_WIDTH = 32,
    parameter FRAC_BITS  = 12
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         feat_valid,
    // IMU Features
    input  wire signed [DATA_WIDTH-1:0] svm_max_in,
    input  wire signed [DATA_WIDTH-1:0] svm_min_in,
    input  wire signed [DATA_WIDTH-1:0] svm_range_in,
    input  wire signed [DATA_WIDTH-1:0] svm_std_in,
    input  wire signed [DATA_WIDTH-1:0] gm_max_in,
    input  wire signed [DATA_WIDTH-1:0] gm_range_in,
    input  wire signed [DATA_WIDTH-1:0] jerk_max_in,
    // Plantar Pressure Features
    input  wire signed [DATA_WIDTH-1:0] p_total_min_ratio_in,
    input  wire signed [DATA_WIDTH-1:0] p_drop_range_in,
    input  wire signed [DATA_WIDTH-1:0] heel_ratio_mean_in,
    input  wire signed [DATA_WIDTH-1:0] p_total_last_in,
    input  wire signed [DATA_WIDTH-1:0] p_baseline_in,
    // Unified Multimodal Outputs
    output reg                          fusion_valid,
    output reg  [10*DATA_WIDTH-1:0]     fused_feature_bus,
    output reg  signed [DATA_WIDTH-1:0] svm_max_out,
    output reg  signed [DATA_WIDTH-1:0] svm_min_out,
    output reg  signed [DATA_WIDTH-1:0] svm_range_out,
    output reg  signed [DATA_WIDTH-1:0] svm_std_out,
    output reg  signed [DATA_WIDTH-1:0] gm_max_out,
    output reg  signed [DATA_WIDTH-1:0] gm_range_out,
    output reg  signed [DATA_WIDTH-1:0] jerk_max_out,
    output reg  signed [DATA_WIDTH-1:0] p_total_min_ratio_out,
    output reg  signed [DATA_WIDTH-1:0] p_drop_range_out,
    output reg  signed [DATA_WIDTH-1:0] heel_ratio_mean_out,
    output reg                          pressure_unloaded_flag,
    output reg                          soft_fall_pressure_flag
);
    // Fixed-point thresholds: P_total_min_ratio < 0.20, P_drop_range > 0.40
    localparam signed [DATA_WIDTH-1:0] T_PMIN_0_20  = (64'd20 * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_PDROP_0_40 = (64'd40 * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;

    wire signed [63:0] p_last_x100 = $signed(p_total_last_in) * 64'sd100;
    wire signed [63:0] p_base_x35  = $signed(p_baseline_in)   * 64'sd35;

    always @(posedge clk) begin
        if (!rst_n) begin
            fusion_valid            <= 1'b0;
            fused_feature_bus       <= {(10*DATA_WIDTH){1'b0}};
            svm_max_out             <= {DATA_WIDTH{1'b0}};
            svm_min_out             <= {DATA_WIDTH{1'b0}};
            svm_range_out           <= {DATA_WIDTH{1'b0}};
            svm_std_out             <= {DATA_WIDTH{1'b0}};
            gm_max_out              <= {DATA_WIDTH{1'b0}};
            gm_range_out            <= {DATA_WIDTH{1'b0}};
            jerk_max_out            <= {DATA_WIDTH{1'b0}};
            p_total_min_ratio_out   <= {DATA_WIDTH{1'b0}};
            p_drop_range_out        <= {DATA_WIDTH{1'b0}};
            heel_ratio_mean_out     <= {DATA_WIDTH{1'b0}};
            pressure_unloaded_flag  <= 1'b0;
            soft_fall_pressure_flag <= 1'b0;
        end else if (en) begin
            fusion_valid <= feat_valid;
            if (feat_valid) begin
                svm_max_out           <= svm_max_in;
                svm_min_out           <= svm_min_in;
                svm_range_out         <= svm_range_in;
                svm_std_out           <= svm_std_in;
                gm_max_out            <= gm_max_in;
                gm_range_out          <= gm_range_in;
                jerk_max_out          <= jerk_max_in;
                p_total_min_ratio_out <= p_total_min_ratio_in;
                p_drop_range_out      <= p_drop_range_in;
                heel_ratio_mean_out   <= heel_ratio_mean_in;

                fused_feature_bus <= {
                    heel_ratio_mean_in,
                    p_drop_range_in,
                    p_total_min_ratio_in,
                    jerk_max_in,
                    gm_range_in,
                    gm_max_in,
                    svm_std_in,
                    svm_range_in,
                    svm_min_in,
                    svm_max_in
                };

                pressure_unloaded_flag  <= (p_last_x100 < p_base_x35);
                soft_fall_pressure_flag <= (p_total_min_ratio_in < T_PMIN_0_20) &&
                                           (p_drop_range_in      > T_PDROP_0_40);
            end
        end else begin
            fusion_valid <= 1'b0;
        end
    end

endmodule
