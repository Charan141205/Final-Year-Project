// =============================================================================
// Module:      feature_extractor.v
// Stage:       3 of 6 - IMU Kinematic & Plantar Pressure Feature Extractor
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Verilog-2001)
// Description: Extracts all 10 OIN-10 features in Q12/Q16 fixed-point across a
//              50-sample sliding window using:
//                - 26-stage pipelined restoring integer square root (SVM, GM)
//                - Shift-add Jerk calculation (|dSVM| * 50, zero divider)
//                - Shifted-mean exact variance (50*sum(d^2) - (sum(d))^2) / 2500
//                - Sequential restoring dividers for pressure normalization
//              Idle stages are valid-gated for minimal dynamic power.
// =============================================================================
`timescale 1ns / 1ps

module pipelined_isqrt #(
    parameter OUT_W = 26
)(
    input  wire                   clk,
    input  wire                   rst_n,
    input  wire                   en,
    input  wire                   valid_in,
    input  wire [2*OUT_W-1:0]     rad_in,
    output wire                   valid_out,
    output wire [OUT_W-1:0]       root_out
);
    reg                   v_pipe   [0:OUT_W];
    reg [2*OUT_W-1:0]     rad_pipe [0:OUT_W];
    reg [OUT_W+1:0]       rem_pipe [0:OUT_W];
    reg [OUT_W-1:0]       rt_pipe  [0:OUT_W];

    always @(*) begin
        v_pipe[0]   = valid_in;
        rad_pipe[0] = rad_in;
        rem_pipe[0] = {(OUT_W+2){1'b0}};
        rt_pipe[0]  = {OUT_W{1'b0}};
    end

    genvar s;
    generate
        for (s = 0; s < OUT_W; s = s + 1) begin : g_sqrt_stage
            wire [OUT_W+1:0] rem_cand;
            wire [OUT_W+1:0] trial;
            wire             ge_flag;

            assign rem_cand = {rem_pipe[s][OUT_W-1:0], rad_pipe[s][2*OUT_W-1 -: 2]};
            assign trial    = {rt_pipe[s], 2'b01};
            assign ge_flag  = (rem_cand >= trial);

            always @(posedge clk) begin
                if (!rst_n) begin
                    v_pipe[s+1]   <= 1'b0;
                    rad_pipe[s+1] <= {(2*OUT_W){1'b0}};
                    rem_pipe[s+1] <= {(OUT_W+2){1'b0}};
                    rt_pipe[s+1]  <= {OUT_W{1'b0}};
                end else if (en) begin
                    v_pipe[s+1] <= v_pipe[s];
                    if (v_pipe[s]) begin
                        rad_pipe[s+1] <= {rad_pipe[s][2*OUT_W-3:0], 2'b00};
                        rem_pipe[s+1] <= ge_flag ? (rem_cand - trial) : rem_cand;
                        rt_pipe[s+1]  <= {rt_pipe[s][OUT_W-2:0], ge_flag};
                    end
                end
            end
        end
    endgenerate

    assign valid_out = v_pipe[OUT_W];
    assign root_out  = rt_pipe[OUT_W];
endmodule

module pipelined_heel_div #(
    parameter DIV_W        = 32,
    parameter FRAC_BITS    = 12,
    parameter TOTAL_STAGES = 26
)(
    input  wire                clk,
    input  wire                rst_n,
    input  wire                en,
    input  wire                valid_in,
    input  wire [DIV_W-1:0]    num_in,
    input  wire [DIV_W-1:0]    den_in,
    output wire [DIV_W-1:0]    quot_out
);
    localparam integer DIV_STAGES = FRAC_BITS + 1;

    reg                 v_pipe   [0:TOTAL_STAGES];
    reg [DIV_W:0]       rem_pipe [0:DIV_STAGES];
    reg [DIV_W-1:0]     den_pipe [0:DIV_STAGES];
    reg [DIV_W-1:0]     q_pipe   [0:TOTAL_STAGES];

    always @(*) begin
        v_pipe[0]   = valid_in;
        rem_pipe[0] = {1'b0, num_in};
        den_pipe[0] = den_in;
        q_pipe[0]   = {DIV_W{1'b0}};
    end

    genvar s;
    generate
        for (s = 0; s < DIV_STAGES; s = s + 1) begin : g_div_stage
            wire [DIV_W:0] den_ext;
            wire           den_nz;
            wire           ge_flag;
            wire [DIV_W:0] rem_sub;

            assign den_ext = {1'b0, den_pipe[s]};
            assign den_nz  = (den_pipe[s] != {DIV_W{1'b0}});
            assign ge_flag = den_nz && (rem_pipe[s] >= den_ext);
            assign rem_sub = ge_flag ? (rem_pipe[s] - den_ext) : rem_pipe[s];

            always @(posedge clk) begin
                if (!rst_n) begin
                    v_pipe[s+1]   <= 1'b0;
                    rem_pipe[s+1] <= {(DIV_W+1){1'b0}};
                    den_pipe[s+1] <= {DIV_W{1'b0}};
                    q_pipe[s+1]   <= {DIV_W{1'b0}};
                end else if (en) begin
                    v_pipe[s+1] <= v_pipe[s];
                    if (v_pipe[s]) begin
                        den_pipe[s+1] <= den_pipe[s];
                        rem_pipe[s+1] <= {rem_sub[DIV_W-1:0], 1'b0};
                        if (!den_nz) begin
                            q_pipe[s+1] <= {DIV_W{1'b0}};
                        end else begin
                            q_pipe[s+1] <= q_pipe[s] | ({{(DIV_W-1){1'b0}}, ge_flag} << (FRAC_BITS - s));
                        end
                    end
                end
            end
        end

        // Align delay to match 26-stage isqrt pipeline
        for (s = DIV_STAGES; s < TOTAL_STAGES; s = s + 1) begin : g_pad_stage
            always @(posedge clk) begin
                if (!rst_n) begin
                    v_pipe[s+1] <= 1'b0;
                    q_pipe[s+1] <= {DIV_W{1'b0}};
                end else if (en) begin
                    v_pipe[s+1] <= v_pipe[s];
                    if (v_pipe[s]) begin
                        q_pipe[s+1] <= q_pipe[s];
                    end
                end
            end
        end
    endgenerate

    assign quot_out = q_pipe[TOTAL_STAGES];
endmodule

module feature_extractor #(
    parameter DATA_WIDTH  = 32,
    parameter FRAC_BITS   = 12,
    parameter WINDOW_SIZE = 50
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         win_valid,
    input  wire                         win_start,
    input  wire                         win_last,
    input  wire [5:0]                   win_idx,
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
    input  wire signed [DATA_WIDTH-1:0] p_baseline_in,
    output reg                          feat_valid,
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
    output reg  signed [DATA_WIDTH-1:0] p_total_last_out
);
    localparam integer SQRT_W = 26;

    // -------------------------------------------------------------------------
    // Stage A: Squared Norms & Clamped Plantar Sum (2-cycle DSP-friendly pipe)
    // -------------------------------------------------------------------------
    // Cycle A0: signed 25x25 -> 50-bit squares (2 DSP48s/axis, ~5.5ns)
    reg                         a0_valid, a0_start, a0_last;
    reg [49:0]                  a0_ax_sq, a0_ay_sq, a0_az_sq;
    reg [49:0]                  a0_gx_sq, a0_gy_sq, a0_gz_sq;
    reg [DATA_WIDTH-1:0]        a0_h_pos, a0_p_tot;

    // Cycle A1: 3-input 52-bit summation
    reg                         a_valid, a_start, a_last;
    reg [2*SQRT_W-1:0]          a_svm_sq, a_gm_sq;
    reg [DATA_WIDTH-1:0]        a_h_pos, a_p_tot;

    wire [DATA_WIDTH-1:0]       h_clamp, m1_clamp, m2_clamp, t_clamp;
    wire signed [24:0]          ax_25, ay_25, az_25, gx_25, gy_25, gz_25;
    wire signed [49:0]          ax_sq_w, ay_sq_w, az_sq_w;
    wire signed [49:0]          gx_sq_w, gy_sq_w, gz_sq_w;

    assign h_clamp  = heel_in[DATA_WIDTH-1] ? {DATA_WIDTH{1'b0}} : heel_in[DATA_WIDTH-1:0];
    assign m1_clamp = mid1_in[DATA_WIDTH-1] ? {DATA_WIDTH{1'b0}} : mid1_in[DATA_WIDTH-1:0];
    assign m2_clamp = mid2_in[DATA_WIDTH-1] ? {DATA_WIDTH{1'b0}} : mid2_in[DATA_WIDTH-1:0];
    assign t_clamp  = toe_in[DATA_WIDTH-1]  ? {DATA_WIDTH{1'b0}} : toe_in[DATA_WIDTH-1:0];

    assign ax_25 = ax_in[24:0];
    assign ay_25 = ay_in[24:0];
    assign az_25 = az_in[24:0];
    assign gx_25 = gx_in[24:0];
    assign gy_25 = gy_in[24:0];
    assign gz_25 = gz_in[24:0];

    assign ax_sq_w = ax_25 * ax_25;
    assign ay_sq_w = ay_25 * ay_25;
    assign az_sq_w = az_25 * az_25;
    assign gx_sq_w = gx_25 * gx_25;
    assign gy_sq_w = gy_25 * gy_25;
    assign gz_sq_w = gz_25 * gz_25;

    always @(posedge clk) begin
        if (!rst_n) begin
            a0_valid <= 1'b0; a0_start <= 1'b0; a0_last <= 1'b0;
            a0_ax_sq <= 50'd0; a0_ay_sq <= 50'd0; a0_az_sq <= 50'd0;
            a0_gx_sq <= 50'd0; a0_gy_sq <= 50'd0; a0_gz_sq <= 50'd0;
            a0_h_pos <= {DATA_WIDTH{1'b0}}; a0_p_tot <= {DATA_WIDTH{1'b0}};
            a_valid  <= 1'b0; a_start  <= 1'b0; a_last  <= 1'b0;
            a_svm_sq <= {(2*SQRT_W){1'b0}};
            a_gm_sq  <= {(2*SQRT_W){1'b0}};
            a_h_pos  <= {DATA_WIDTH{1'b0}};
            a_p_tot  <= {DATA_WIDTH{1'b0}};
        end else if (en) begin
            a0_valid <= win_valid;
            a0_start <= win_start;
            a0_last  <= win_last;
            if (win_valid) begin
                a0_ax_sq <= ax_sq_w[49:0];
                a0_ay_sq <= ay_sq_w[49:0];
                a0_az_sq <= az_sq_w[49:0];
                a0_gx_sq <= gx_sq_w[49:0];
                a0_gy_sq <= gy_sq_w[49:0];
                a0_gz_sq <= gz_sq_w[49:0];
                a0_h_pos <= h_clamp;
                a0_p_tot <= h_clamp + m1_clamp + m2_clamp + t_clamp;
            end

            a_valid <= a0_valid;
            a_start <= a0_start;
            a_last  <= a0_last;
            if (a0_valid) begin
                a_svm_sq <= {2'b00, a0_ax_sq} + {2'b00, a0_ay_sq} + {2'b00, a0_az_sq};
                a_gm_sq  <= {2'b00, a0_gx_sq} + {2'b00, a0_gy_sq} + {2'b00, a0_gz_sq};
                a_h_pos  <= a0_h_pos;
                a_p_tot  <= a0_p_tot;
            end
        end else begin
            a0_valid <= 1'b0;
            a_valid  <= 1'b0;
        end
    end

    // -------------------------------------------------------------------------
    // Stage B: Pipelined Exact Integer Sqrt & Heel Ratio Divider (26 cycles)
    // -------------------------------------------------------------------------
    wire               b_valid;
    wire [SQRT_W-1:0]  b_svm_root, b_gm_root;
    wire [DATA_WIDTH-1:0] b_heel_ratio;

    pipelined_isqrt #(.OUT_W(SQRT_W)) u_sqrt_svm (
        .clk(clk), .rst_n(rst_n), .en(en),
        .valid_in(a_valid), .rad_in(a_svm_sq),
        .valid_out(b_valid), .root_out(b_svm_root)
    );

    pipelined_isqrt #(.OUT_W(SQRT_W)) u_sqrt_gm (
        .clk(clk), .rst_n(rst_n), .en(en),
        .valid_in(a_valid), .rad_in(a_gm_sq),
        .valid_out(), .root_out(b_gm_root)
    );

    pipelined_heel_div #(
        .DIV_W(DATA_WIDTH),
        .FRAC_BITS(FRAC_BITS),
        .TOTAL_STAGES(SQRT_W)
    ) u_heel_div (
        .clk(clk), .rst_n(rst_n), .en(en),
        .valid_in(a_valid), .num_in(a_h_pos), .den_in(a_p_tot),
        .quot_out(b_heel_ratio)
    );

    // Sideband shift register for start, last, and p_tot across Stage B (26 cycles)
    reg                  sb_v     [0:SQRT_W];
    reg                  sb_start [0:SQRT_W];
    reg                  sb_last  [0:SQRT_W];
    reg [DATA_WIDTH-1:0] sb_ptot  [0:SQRT_W];

    always @(*) begin
        sb_v[0]     = a_valid;
        sb_start[0] = a_start;
        sb_last[0]  = a_last;
        sb_ptot[0]  = a_p_tot;
    end

    integer si;
    always @(posedge clk) begin
        if (!rst_n) begin
            for (si = 1; si <= SQRT_W; si = si + 1) begin
                sb_v[si]     <= 1'b0;
                sb_start[si] <= 1'b0;
                sb_last[si]  <= 1'b0;
                sb_ptot[si]  <= {DATA_WIDTH{1'b0}};
            end
        end else if (en) begin
            for (si = 0; si < SQRT_W; si = si + 1) begin
                sb_v[si+1] <= sb_v[si];
                if (sb_v[si]) begin
                    sb_start[si+1] <= sb_start[si];
                    sb_last[si+1]  <= sb_last[si];
                    sb_ptot[si+1]  <= sb_ptot[si];
                end
            end
        end
    end

    wire                  b_start = sb_start[SQRT_W];
    wire                  b_last  = sb_last[SQRT_W];
    wire [DATA_WIDTH-1:0] b_ptot  = sb_ptot[SQRT_W];
    wire [DATA_WIDTH-1:0] b_svm_q = {{(DATA_WIDTH-SQRT_W){1'b0}}, b_svm_root};
    wire [DATA_WIDTH-1:0] b_gm_q  = {{(DATA_WIDTH-SQRT_W){1'b0}}, b_gm_root};

    // -------------------------------------------------------------------------
    // Stage C: Streaming Window Accumulator & Shifted-Mean Variance Prep
    // -------------------------------------------------------------------------
    reg [DATA_WIDTH-1:0] svm_min_r, svm_max_r;
    reg [DATA_WIDTH-1:0] gm_min_r,  gm_max_r;
    reg [DATA_WIDTH-1:0] p_min_r,   p_max_r, p_last_r;
    reg [DATA_WIDTH-1:0] prev_svm_r, svm_ref_r;
    reg [DATA_WIDTH-1:0] jerk_max_r;
    reg [DATA_WIDTH+7:0] heel_sum_r;

    reg signed [39:0]    sum_d_r;
    reg [63:0]           sum_d_sq_r;

    reg                  d_valid_r,  d_start_r,  d_last_r;
    reg                  d2_valid_r, d2_start_r, d2_last_r;
    reg signed [24:0]    d_cur_r;
    reg [49:0]           d_sq_r;
    reg [DATA_WIDTH-1:0] diff_jerk_r;
    reg [DATA_WIDTH-1:0] jerk_inst_r;

    wire [DATA_WIDTH-1:0] diff_jerk;
    wire [DATA_WIDTH-1:0] jerk_inst_w;
    wire signed [24:0]    d_next;
    wire signed [49:0]    d_sq_prod;

    assign diff_jerk   = (b_svm_q >= prev_svm_r) ? (b_svm_q - prev_svm_r) : (prev_svm_r - b_svm_q);
    // jerk = diff / 0.02 = diff * 50 = (diff << 5) + (diff << 4) + (diff << 1)
    assign jerk_inst_w = (diff_jerk_r << 5) + (diff_jerk_r << 4) + (diff_jerk_r << 1);
    assign d_next      = b_start ? 25'sd0 : ($signed({1'b0, b_svm_q[23:0]}) - $signed({1'b0, svm_ref_r[23:0]}));
    assign d_sq_prod   = d_cur_r * d_cur_r;

    always @(posedge clk) begin
        if (!rst_n) begin
            svm_min_r   <= {DATA_WIDTH{1'b0}};
            svm_max_r   <= {DATA_WIDTH{1'b0}};
            gm_min_r    <= {DATA_WIDTH{1'b0}};
            gm_max_r    <= {DATA_WIDTH{1'b0}};
            p_min_r     <= {DATA_WIDTH{1'b0}};
            p_max_r     <= {DATA_WIDTH{1'b0}};
            p_last_r    <= {DATA_WIDTH{1'b0}};
            prev_svm_r  <= {DATA_WIDTH{1'b0}};
            svm_ref_r   <= {DATA_WIDTH{1'b0}};
            jerk_max_r  <= {DATA_WIDTH{1'b0}};
            diff_jerk_r <= {DATA_WIDTH{1'b0}};
            jerk_inst_r <= {DATA_WIDTH{1'b0}};
            heel_sum_r  <= {(DATA_WIDTH+8){1'b0}};
            sum_d_r     <= 40'sd0;
            sum_d_sq_r  <= 64'd0;
            d_valid_r   <= 1'b0; d_start_r  <= 1'b0; d_last_r  <= 1'b0;
            d2_valid_r  <= 1'b0; d2_start_r <= 1'b0; d2_last_r <= 1'b0;
            d_cur_r     <= 25'sd0;
            d_sq_r      <= 50'd0;
        end else if (en) begin
            d_valid_r  <= b_valid;
            d_start_r  <= b_start;
            d_last_r   <= b_last;
            d2_valid_r <= d_valid_r;
            d2_start_r <= d_start_r;
            d2_last_r  <= d_last_r;

            if (b_valid) begin
                d_cur_r     <= d_next;
                p_last_r    <= b_ptot;
                prev_svm_r  <= b_svm_q;
                diff_jerk_r <= b_start ? {DATA_WIDTH{1'b0}} : diff_jerk;

                if (b_start) begin
                    svm_min_r  <= b_svm_q;
                    svm_max_r  <= b_svm_q;
                    gm_min_r   <= b_gm_q;
                    gm_max_r   <= b_gm_q;
                    p_min_r    <= b_ptot;
                    p_max_r    <= b_ptot;
                    svm_ref_r  <= b_svm_q;
                    jerk_max_r <= {DATA_WIDTH{1'b0}};
                    heel_sum_r <= {{8{1'b0}}, b_heel_ratio};
                    sum_d_r    <= 40'sd0;
                end else begin
                    if (b_svm_q < svm_min_r) svm_min_r <= b_svm_q;
                    if (b_svm_q > svm_max_r) svm_max_r <= b_svm_q;
                    if (b_gm_q  < gm_min_r)  gm_min_r  <= b_gm_q;
                    if (b_gm_q  > gm_max_r)  gm_max_r  <= b_gm_q;
                    if (b_ptot  < p_min_r)   p_min_r   <= b_ptot;
                    if (b_ptot  > p_max_r)   p_max_r   <= b_ptot;
                    heel_sum_r <= heel_sum_r + {{8{1'b0}}, b_heel_ratio};
                    sum_d_r    <= sum_d_r + {{15{d_next[24]}}, d_next};
                end
            end

            if (d_valid_r) begin
                d_sq_r      <= d_start_r ? 50'd0 : d_sq_prod[49:0];
                jerk_inst_r <= d_start_r ? {DATA_WIDTH{1'b0}} : jerk_inst_w;
            end

            if (d2_valid_r) begin
                sum_d_sq_r <= d2_start_r ? 64'd0 : (sum_d_sq_r + {14'd0, d_sq_r});
                if (!d2_start_r && (jerk_inst_r > jerk_max_r)) begin
                    jerk_max_r <= jerk_inst_r;
                end
            end
        end else begin
            d_valid_r  <= 1'b0;
            d2_valid_r <= 1'b0;
        end
    end

    // -------------------------------------------------------------------------
    // Stage D: End-of-Window Finalization FSM (Pipelined Variance + Divs + Sqrt)
    // -------------------------------------------------------------------------
    localparam [2:0] ST_IDLE      = 3'd0,
                     ST_VAR_PREP0 = 3'd1,
                     ST_VAR_PREP1 = 3'd2,
                     ST_VAR_PREP2 = 3'd3,
                     ST_VAR_NUM   = 3'd4,
                     ST_DIV       = 3'd5,
                     ST_SQRT      = 3'd6;

    reg [2:0]  st;
    reg [6:0]  iter_cnt;

    // Pipelined 34x34 squaring registers (17x17 single-DSP partial products)
    reg [33:0] sum_d_abs_r;
    reg [63:0] term1_r, term2_r;
    reg [33:0] p_lo_r, p_mid_r, p_hi_r;

    // 4 parallel sequential restoring dividers (64-bit for uniform cleanliness)
    reg [63:0] rem_pmin, rem_pdrop, rem_heel, rem_var;
    reg [63:0] dvd_pmin, dvd_pdrop, dvd_heel, dvd_var;
    reg [63:0] q_pmin,   q_pdrop,   q_heel,   q_var;
    reg [63:0] den_pbase, den_win, den_win2;

    // Sequential integer sqrt for svm_std (26 cycles)
    reg [51:0] std_rad;
    reg [27:0] std_rem;
    reg [25:0] std_root;

    wire [63:0] p_base_safe;
    wire [63:0] one_q_val;
    assign one_q_val   = 64'd1 << FRAC_BITS;
    assign p_base_safe = (p_baseline_in > $signed(one_q_val[31:0])) ?
                         {32'd0, p_baseline_in[31:0]} : one_q_val;

    localparam [63:0] WIN_U64  = WINDOW_SIZE;
    localparam [63:0] WIN2_U64 = WINDOW_SIZE * WINDOW_SIZE;

    wire [16:0] sd_lo = sum_d_abs_r[16:0];
    wire [16:0] sd_hi = sum_d_abs_r[33:17];
    wire [39:0] sum_d_neg = (~sum_d_r) + 40'd1;

    // Next-step wires for the 4 restoring dividers (combinational 1 step/cycle)
    wire [63:0] r_pm_s  = {rem_pmin[62:0],  dvd_pmin[63]};
    wire [63:0] r_pd_s  = {rem_pdrop[62:0], dvd_pdrop[63]};
    wire [63:0] r_hl_s  = {rem_heel[62:0],  dvd_heel[63]};
    wire [63:0] r_vr_s  = {rem_var[62:0],   dvd_var[63]};

    wire        ge_pm   = (r_pm_s >= den_pbase);
    wire        ge_pd   = (r_pd_s >= den_pbase);
    wire        ge_hl   = (r_hl_s >= den_win);
    wire        ge_vr   = (r_vr_s >= den_win2);

    // Next-step wires for sequential sqrt (1 bit/cycle)
    wire [27:0] std_rem_cand = {std_rem[25:0], std_rad[51:50]};
    wire [27:0] std_trial    = {std_root, 2'b01};
    wire        std_ge       = (std_rem_cand >= std_trial);

    always @(posedge clk) begin
        if (!rst_n) begin
            st                    <= ST_IDLE;
            iter_cnt              <= 7'd0;
            feat_valid            <= 1'b0;
            svm_max_out           <= {DATA_WIDTH{1'b0}};
            svm_min_out           <= {DATA_WIDTH{1'b0}};
            svm_range_out         <= {DATA_WIDTH{1'b0}};
            svm_std_out           <= {DATA_WIDTH{1'b0}};
            gm_max_out            <= {DATA_WIDTH{1'b0}};
            gm_range_out          <= {DATA_WIDTH{1'b0}};
            jerk_max_out          <= {DATA_WIDTH{1'b0}};
            p_total_min_ratio_out <= {DATA_WIDTH{1'b0}};
            p_drop_range_out      <= {DATA_WIDTH{1'b0}};
            heel_ratio_mean_out   <= {DATA_WIDTH{1'b0}};
            p_total_last_out      <= {DATA_WIDTH{1'b0}};
            rem_pmin <= 64'd0; rem_pdrop <= 64'd0; rem_heel <= 64'd0; rem_var <= 64'd0;
            dvd_pmin <= 64'd0; dvd_pdrop <= 64'd0; dvd_heel <= 64'd0; dvd_var <= 64'd0;
            q_pmin   <= 64'd0; q_pdrop   <= 64'd0; q_heel   <= 64'd0; q_var   <= 64'd0;
            den_pbase <= 64'd1; den_win <= 64'd50; den_win2 <= 64'd2500;
            std_rad <= 52'd0; std_rem <= 28'd0; std_root <= 26'd0;
            sum_d_abs_r <= 34'd0; term1_r <= 64'd0; term2_r <= 64'd0;
            p_lo_r <= 34'd0; p_mid_r <= 34'd0; p_hi_r <= 34'd0;
        end else if (en) begin
            feat_valid <= 1'b0;

            case (st)
                ST_IDLE: begin
                    if (d2_valid_r && d2_last_r) begin
                        st <= ST_VAR_PREP0;
                    end
                end

                ST_VAR_PREP0: begin
                    // Shift-add 50 * sum_d_sq (0 DSPs) and take abs(sum_d)
                    term1_r     <= (sum_d_sq_r << 5) + (sum_d_sq_r << 4) + (sum_d_sq_r << 1);
                    sum_d_abs_r <= sum_d_r[39] ? sum_d_neg[33:0] : sum_d_r[33:0];
                    st          <= ST_VAR_PREP1;
                end

                ST_VAR_PREP1: begin
                    // Three 17x17 single-DSP48E1 partial products (< 4 ns)
                    p_lo_r  <= sd_lo * sd_lo;
                    p_mid_r <= sd_hi * sd_lo;
                    p_hi_r  <= sd_hi * sd_hi;
                    st      <= ST_VAR_PREP2;
                end

                ST_VAR_PREP2: begin
                    term2_r <= ({p_hi_r[29:0], 34'd0}) + ({12'd0, p_mid_r, 18'd0}) + ({30'd0, p_lo_r});
                    st      <= ST_VAR_NUM;
                end

                ST_VAR_NUM: begin
                    // Prepare all 4 parallel restoring dividers
                    dvd_pmin  <= ({32'd0, p_min_r}) << FRAC_BITS;
                    dvd_pdrop <= ({32'd0, (p_max_r - p_min_r)}) << FRAC_BITS;
                    dvd_heel  <= {{(64-(DATA_WIDTH+8)){1'b0}}, heel_sum_r};
                    dvd_var   <= (term1_r > term2_r) ? (term1_r - term2_r) : 64'd0;

                    rem_pmin  <= 64'd0; rem_pdrop <= 64'd0; rem_heel <= 64'd0; rem_var <= 64'd0;
                    q_pmin    <= 64'd0; q_pdrop   <= 64'd0; q_heel   <= 64'd0; q_var   <= 64'd0;

                    den_pbase <= p_base_safe;
                    den_win   <= WIN_U64;
                    den_win2  <= WIN2_U64;

                    iter_cnt  <= 7'd0;
                    st        <= ST_DIV;
                end

                ST_DIV: begin
                    dvd_pmin  <= {dvd_pmin[62:0],  1'b0};
                    dvd_pdrop <= {dvd_pdrop[62:0], 1'b0};
                    dvd_heel  <= {dvd_heel[62:0],  1'b0};
                    dvd_var   <= {dvd_var[62:0],   1'b0};

                    rem_pmin  <= ge_pm ? (r_pm_s - den_pbase) : r_pm_s;
                    rem_pdrop <= ge_pd ? (r_pd_s - den_pbase) : r_pd_s;
                    rem_heel  <= ge_hl ? (r_hl_s - den_win)   : r_hl_s;
                    rem_var   <= ge_vr ? (r_vr_s - den_win2)  : r_vr_s;

                    q_pmin    <= {q_pmin[62:0],  ge_pm};
                    q_pdrop   <= {q_pdrop[62:0], ge_pd};
                    q_heel    <= {q_heel[62:0],  ge_hl};
                    q_var     <= {q_var[62:0],   ge_vr};

                    if (iter_cnt == 7'd63) begin
                        std_rad  <= ({q_var[50:0], ge_vr});
                        std_rem  <= 28'd0;
                        std_root <= 26'd0;
                        iter_cnt <= 7'd0;
                        st       <= ST_SQRT;
                    end else begin
                        iter_cnt <= iter_cnt + 7'd1;
                    end
                end

                ST_SQRT: begin
                    std_rad  <= {std_rad[49:0], 2'b00};
                    std_rem  <= std_ge ? (std_rem_cand - std_trial) : std_rem_cand;
                    std_root <= {std_root[24:0], std_ge};

                    if (iter_cnt == SQRT_W - 1) begin
                        svm_max_out           <= $signed(svm_max_r);
                        svm_min_out           <= $signed(svm_min_r);
                        svm_range_out         <= $signed(svm_max_r - svm_min_r);
                        svm_std_out           <= $signed({{(DATA_WIDTH-SQRT_W){1'b0}}, std_root[24:0], std_ge});
                        gm_max_out            <= $signed(gm_max_r);
                        gm_range_out          <= $signed(gm_max_r - gm_min_r);
                        jerk_max_out          <= $signed(jerk_max_r);
                        p_total_min_ratio_out <= $signed(q_pmin[DATA_WIDTH-1:0]);
                        p_drop_range_out      <= $signed(q_pdrop[DATA_WIDTH-1:0]);
                        heel_ratio_mean_out   <= $signed(q_heel[DATA_WIDTH-1:0]);
                        p_total_last_out      <= $signed(p_last_r);
                        feat_valid            <= 1'b1;
                        st                    <= ST_IDLE;
                    end else begin
                        iter_cnt <= iter_cnt + 7'd1;
                    end
                end

                default: st <= ST_IDLE;
            endcase
        end
    end

endmodule
