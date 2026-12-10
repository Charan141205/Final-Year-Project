// =============================================================================
// Module:      fixed_window_processor.v
// Stage:       2 of 6 - Fixed-Duration Windowing Buffer
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Verilog-2001)
// Description: Dual-port Block-RAM circular buffer framing 1.0 s sliding windows
//              (WINDOW_SIZE = 50 samples @ 50 Hz) with 50% overlap (STEP_SIZE = 25).
//              Emits chronological window bursts (idx 0..49) while keeping
//              downstream logic idle between window events.
// =============================================================================
`timescale 1ns / 1ps

module fixed_window_processor #(
    parameter DATA_WIDTH  = 32,
    parameter WINDOW_SIZE = 50,
    parameter STEP_SIZE   = 25
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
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
    output reg                          win_valid,
    output reg                          win_start,
    output reg                          win_last,
    output reg  [5:0]                   win_idx,
    output wire                         busy,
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
    localparam integer BUS_W = 10 * DATA_WIDTH;

    // Synthesizes into Artix-7 Block RAM to save ~16,000 flip-flops
    (* ram_style = "block" *) reg [BUS_W-1:0] ring_mem [0:63];
    reg [BUS_W-1:0] rd_data;

    wire [BUS_W-1:0] pack_in;
    assign pack_in = {
        toe_in, mid2_in, mid1_in, heel_in,
        gz_in,  gy_in,   gx_in,
        az_in,  ay_in,   ax_in
    };

    assign ax_out   = rd_data[ 1*DATA_WIDTH-1 -: DATA_WIDTH];
    assign ay_out   = rd_data[ 2*DATA_WIDTH-1 -: DATA_WIDTH];
    assign az_out   = rd_data[ 3*DATA_WIDTH-1 -: DATA_WIDTH];
    assign gx_out   = rd_data[ 4*DATA_WIDTH-1 -: DATA_WIDTH];
    assign gy_out   = rd_data[ 5*DATA_WIDTH-1 -: DATA_WIDTH];
    assign gz_out   = rd_data[ 6*DATA_WIDTH-1 -: DATA_WIDTH];
    assign heel_out = rd_data[ 7*DATA_WIDTH-1 -: DATA_WIDTH];
    assign mid1_out = rd_data[ 8*DATA_WIDTH-1 -: DATA_WIDTH];
    assign mid2_out = rd_data[ 9*DATA_WIDTH-1 -: DATA_WIDTH];
    assign toe_out  = rd_data[10*DATA_WIDTH-1 -: DATA_WIDTH];

    reg [5:0] wr_ptr;
    reg [5:0] sample_cnt;
    reg [5:0] hop_cnt;

    reg       streaming;
    reg [5:0] rd_addr;
    reg [5:0] rd_step;

    wire [5:0] next_wr_ptr;
    wire [5:0] next_rd_addr;
    wire       trigger_window;

    assign next_wr_ptr  = (wr_ptr  == WINDOW_SIZE - 1) ? 6'd0 : (wr_ptr  + 6'd1);
    assign next_rd_addr = (rd_addr == WINDOW_SIZE - 1) ? 6'd0 : (rd_addr + 6'd1);

    // Trigger on 50th sample initially, then every 25 samples thereafter
    assign trigger_window = valid_in && (
        (sample_cnt == WINDOW_SIZE - 1) ||
        ((sample_cnt == WINDOW_SIZE) && (hop_cnt == STEP_SIZE - 1))
    );

    assign busy = streaming || win_valid;

    // Synchronous BRAM write & read (no reset on memory array for clean BRAM inference)
    always @(posedge clk) begin
        if (en && valid_in) begin
            ring_mem[wr_ptr] <= pack_in;
        end
        if (en && streaming) begin
            rd_data <= ring_mem[rd_addr];
        end
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            wr_ptr     <= 6'd0;
            sample_cnt <= 6'd0;
            hop_cnt    <= 6'd0;
            streaming  <= 1'b0;
            rd_addr    <= 6'd0;
            rd_step    <= 6'd0;
            win_valid  <= 1'b0;
            win_start  <= 1'b0;
            win_last   <= 1'b0;
            win_idx    <= 6'd0;
        end else if (en) begin
            // Write pointer & step counter management
            if (valid_in) begin
                wr_ptr <= next_wr_ptr;
                if (sample_cnt < WINDOW_SIZE) begin
                    sample_cnt <= sample_cnt + 6'd1;
                    hop_cnt    <= 6'd0;
                end else if (hop_cnt == STEP_SIZE - 1) begin
                    hop_cnt    <= 6'd0;
                end else begin
                    hop_cnt    <= hop_cnt + 6'd1;
                end
            end

            // Burst readout FSM (1-cycle aligned with rd_data)
            if (streaming) begin
                win_valid <= 1'b1;
                win_start <= (rd_step == 6'd0);
                win_last  <= (rd_step == WINDOW_SIZE - 1);
                win_idx   <= rd_step;

                if (rd_step == WINDOW_SIZE - 1) begin
                    streaming <= 1'b0;
                    rd_step   <= 6'd0;
                end else begin
                    rd_addr <= next_rd_addr;
                    rd_step <= rd_step + 6'd1;
                end
            end else begin
                win_valid <= 1'b0;
                win_start <= 1'b0;
                win_last  <= 1'b0;
                if (trigger_window) begin
                    streaming <= 1'b1;
                    rd_addr   <= next_wr_ptr; // Start from oldest sample in window
                    rd_step   <= 6'd0;
                end
            end
        end else begin
            win_valid <= 1'b0;
            win_start <= 1'b0;
            win_last  <= 1'b0;
        end
    end

endmodule
