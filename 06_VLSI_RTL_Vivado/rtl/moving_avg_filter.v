// =============================================================================
// Module:      moving_avg_filter.v
// Stage:       1 of 6 - Moving-Average Digital Filter
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Verilog-2001)
// Description: Parameterized power-of-2 moving-average filter (default 4-tap,
//              TAPS_LOG2 = 2) for 4 plantar FSRs and 6-DOF IMU axes in Q12/Q16
//              signed fixed-point. Uses shift-right division (zero multipliers)
//              and operand-isolation clock enabling for minimal dynamic power.
// =============================================================================
`timescale 1ns / 1ps

module ma_channel #(
    parameter DATA_WIDTH = 32,
    parameter TAPS_LOG2  = 2
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         bypass,
    input  wire                         valid_in,
    input  wire signed [DATA_WIDTH-1:0] data_in,
    output reg  signed [DATA_WIDTH-1:0] data_out
);
    localparam integer TAPS = (1 << TAPS_LOG2);

    reg signed [DATA_WIDTH-1:0]          taps [0:TAPS-1];
    reg signed [DATA_WIDTH+TAPS_LOG2:0]  acc;
    reg                                  primed;

    wire signed [DATA_WIDTH+TAPS_LOG2:0] sample_ext;
    wire signed [DATA_WIDTH+TAPS_LOG2:0] oldest_ext;
    wire signed [DATA_WIDTH+TAPS_LOG2:0] acc_next;
    wire signed [DATA_WIDTH+TAPS_LOG2:0] acc_div;

    assign sample_ext = {{(TAPS_LOG2+1){data_in[DATA_WIDTH-1]}}, data_in};
    assign oldest_ext = {{(TAPS_LOG2+1){taps[TAPS-1][DATA_WIDTH-1]}}, taps[TAPS-1]};
    assign acc_next   = acc - oldest_ext + sample_ext;
    assign acc_div    = acc_next >>> TAPS_LOG2;

    integer k;

    always @(posedge clk) begin
        if (!rst_n) begin
            primed   <= 1'b0;
            acc      <= {(DATA_WIDTH+TAPS_LOG2+1){1'b0}};
            data_out <= {DATA_WIDTH{1'b0}};
            for (k = 0; k < TAPS; k = k + 1) begin
                taps[k] <= {DATA_WIDTH{1'b0}};
            end
        end else if (en && valid_in) begin
            if (!primed) begin
                // Pre-load pipeline on first valid sample to avoid cold-start step attenuation
                primed <= 1'b1;
                for (k = 0; k < TAPS; k = k + 1) begin
                    taps[k] <= data_in;
                end
                acc      <= sample_ext <<< TAPS_LOG2;
                data_out <= data_in;
            end else begin
                taps[0] <= data_in;
                for (k = 1; k < TAPS; k = k + 1) begin
                    taps[k] <= taps[k-1];
                end
                acc      <= acc_next;
                data_out <= bypass ? data_in : acc_div[DATA_WIDTH-1:0];
            end
        end
    end
endmodule

module moving_avg_filter #(
    parameter DATA_WIDTH = 32,
    parameter TAPS_LOG2  = 2
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         filter_bypass,
    input  wire                         valid_in,
    input  wire signed [DATA_WIDTH-1:0] ax_in,
    input  wire signed [DATA_WIDTH-1:0] ay_in,
    input  wire signed [DATA_WIDTH-1:0] az_in,
    input  wire signed [DATA_WIDTH-1:0] gx_in,
    input  wire signed [DATA_WIDTH-1:0] gy_in,
    input  wire signed [DATA_WIDTH-1:0] gz_in,
    input  wire signed [DATA_WIDTH-1:0] heel_in,
    input  wire signed [DATA_WIDTH-1:0] mid1_in,
    input  wire signed [DATA_WIDTH-1:0] mid2_in,
    input  wire signed [DATA_WIDTH-1:0] toe_in,
    output reg                          valid_out,
    output wire signed [DATA_WIDTH-1:0] ax_out,
    output wire signed [DATA_WIDTH-1:0] ay_out,
    output wire signed [DATA_WIDTH-1:0] az_out,
    output wire signed [DATA_WIDTH-1:0] gx_out,
    output wire signed [DATA_WIDTH-1:0] gy_out,
    output wire signed [DATA_WIDTH-1:0] gz_out,
    output wire signed [DATA_WIDTH-1:0] heel_out,
    output wire signed [DATA_WIDTH-1:0] mid1_out,
    output wire signed [DATA_WIDTH-1:0] mid2_out,
    output wire signed [DATA_WIDTH-1:0] toe_out
);
    always @(posedge clk) begin
        if (!rst_n) begin
            valid_out <= 1'b0;
        end else if (en) begin
            valid_out <= valid_in;
        end else begin
            valid_out <= 1'b0;
        end
    end

    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_ax   (clk, rst_n, en, filter_bypass, valid_in, ax_in,   ax_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_ay   (clk, rst_n, en, filter_bypass, valid_in, ay_in,   ay_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_az   (clk, rst_n, en, filter_bypass, valid_in, az_in,   az_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_gx   (clk, rst_n, en, filter_bypass, valid_in, gx_in,   gx_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_gy   (clk, rst_n, en, filter_bypass, valid_in, gy_in,   gy_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_gz   (clk, rst_n, en, filter_bypass, valid_in, gz_in,   gz_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_heel (clk, rst_n, en, filter_bypass, valid_in, heel_in, heel_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_mid1 (clk, rst_n, en, filter_bypass, valid_in, mid1_in, mid1_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_mid2 (clk, rst_n, en, filter_bypass, valid_in, mid2_in, mid2_out);
    ma_channel #(.DATA_WIDTH(DATA_WIDTH), .TAPS_LOG2(TAPS_LOG2)) u_toe  (clk, rst_n, en, filter_bypass, valid_in, toe_in,  toe_out);

endmodule
