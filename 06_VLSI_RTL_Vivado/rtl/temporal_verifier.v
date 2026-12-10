// =============================================================================
// Module:      temporal_verifier.v
// Stage:       6 of 6 - Causal Temporal Verification & Stillness State Machine
// Project:     Smart Footwear Low-Power Fall Detection RTL Engine
// Target:      Xilinx Vivado 2025.2 (Verilog-2001)
// Description: Implements the 2-of-3 causal shift-register confirmation filter,
//              dual-path trigger (hard impact + soft/damped plantar collapse),
//              and post-impact immobility confirmation state machine matching
//              smart_insole_fall_detector.ino.
// =============================================================================
`timescale 1ns / 1ps

module temporal_verifier #(
    parameter DATA_WIDTH             = 32,
    parameter FRAC_BITS              = 12,
    parameter IMPACT_SHOCK_MPS2_X100 = 2000, // 20.00 m/s^2 (Preset 2 Balanced)
    parameter STILLNESS_STD_X100     = 120,  // 1.20 m/s^2
    parameter IMPACT_SETTLE_WINS     = 2,    // 2 windows = 1.0 s settle @ 0.5 s/win
    parameter STILLNESS_REQ_WINS     = 3,    // 3 windows = 1.5 s stillness
    parameter COUNTDOWN_WINS         = 4     // Configurable countdown windows
)(
    input  wire                         clk,
    input  wire                         rst_n,
    input  wire                         en,
    input  wire                         alarm_cancel,
    input  wire                         dt_valid,
    input  wire                         raw_fall_pred,
    input  wire signed [DATA_WIDTH-1:0] svm_max_in,
    input  wire signed [DATA_WIDTH-1:0] svm_std_in,
    input  wire signed [DATA_WIDTH-1:0] gm_max_in,
    input  wire signed [DATA_WIDTH-1:0] jerk_max_in,
    input  wire                         pressure_unloaded_flag,
    input  wire                         soft_fall_pressure_flag,
    output reg                          verifier_valid,
    output reg                          temporal_fall_flag,
    output reg                          fall_trigger_event,
    output reg                          stillness_confirmed,
    output reg                          countdown_active,
    output reg                          buzzer_alert,
    output reg                          emergency_confirmed,
    output reg  [2:0]                   state_out
);
    localparam [2:0] STATE_MONITORING           = 3'd0,
                     STATE_IMPACT_DETECTED      = 3'd1,
                     STATE_CONFIRMING_STILLNESS = 3'd2,
                     STATE_ALERT_COUNTDOWN      = 3'd3,
                     STATE_ALARM_DISPATCHED     = 3'd4;

    localparam signed [DATA_WIDTH-1:0] T_IMPACT_SHOCK = (64'd1 * IMPACT_SHOCK_MPS2_X100 * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_STILL_STD    = (64'd1 * STILLNESS_STD_X100     * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_JERK_200     = (64'd20000 * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_SVM_14       = (64'd1400  * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;
    localparam signed [DATA_WIDTH-1:0] T_GM_1_00      = (64'd100   * (64'd1 << FRAC_BITS) + 64'd50) / 64'd100;

    // 2-of-3 causal shift register (stores previous 2 decisions)
    reg [1:0] win_hist;
    reg [7:0] state_win_cnt;

    wire [1:0] hist_sum = {1'b0, win_hist[1]} + {1'b0, win_hist[0]} + {1'b0, raw_fall_pred};
    wire       temporal_trigger = (hist_sum >= 2'd2);

    wire hard_fall_trigger = temporal_trigger && ((svm_max_in > T_IMPACT_SHOCK) || (jerk_max_in > T_JERK_200));
    wire soft_fall_trigger = (svm_max_in > T_SVM_14) && soft_fall_pressure_flag;
    wire dual_trigger      = hard_fall_trigger || soft_fall_trigger;

    wire stillness_ok = (svm_std_in < T_STILL_STD) && (gm_max_in < T_GM_1_00) && pressure_unloaded_flag;

    always @(posedge clk) begin
        if (!rst_n) begin
            win_hist            <= 2'b00;
            state_win_cnt       <= 8'd0;
            state_out           <= STATE_MONITORING;
            verifier_valid      <= 1'b0;
            temporal_fall_flag  <= 1'b0;
            fall_trigger_event  <= 1'b0;
            stillness_confirmed <= 1'b0;
            countdown_active    <= 1'b0;
            buzzer_alert        <= 1'b0;
            emergency_confirmed <= 1'b0;
        end else if (en) begin
            verifier_valid <= dt_valid;

            if (alarm_cancel) begin
                win_hist            <= 2'b00;
                state_win_cnt       <= 8'd0;
                state_out           <= STATE_MONITORING;
                temporal_fall_flag  <= 1'b0;
                fall_trigger_event  <= 1'b0;
                stillness_confirmed <= 1'b0;
                countdown_active    <= 1'b0;
                buzzer_alert        <= 1'b0;
                emergency_confirmed <= 1'b0;
            end else if (dt_valid) begin
                win_hist           <= {win_hist[0], raw_fall_pred};
                temporal_fall_flag <= temporal_trigger;
                fall_trigger_event <= dual_trigger;

                case (state_out)
                    STATE_MONITORING: begin
                        stillness_confirmed <= 1'b0;
                        countdown_active    <= 1'b0;
                        buzzer_alert        <= 1'b0;
                        emergency_confirmed <= 1'b0;
                        if (dual_trigger) begin
                            state_out     <= STATE_IMPACT_DETECTED;
                            state_win_cnt <= 8'd1;
                        end
                    end

                    STATE_IMPACT_DETECTED: begin
                        if (state_win_cnt >= IMPACT_SETTLE_WINS) begin
                            state_out     <= STATE_CONFIRMING_STILLNESS;
                            state_win_cnt <= 8'd0;
                        end else begin
                            state_win_cnt <= state_win_cnt + 8'd1;
                        end
                    end

                    STATE_CONFIRMING_STILLNESS: begin
                        if (stillness_ok) begin
                            if (state_win_cnt + 8'd1 >= STILLNESS_REQ_WINS) begin
                                state_out           <= STATE_ALERT_COUNTDOWN;
                                state_win_cnt       <= 8'd0;
                                stillness_confirmed <= 1'b1;
                                countdown_active    <= 1'b1;
                                buzzer_alert        <= 1'b1;
                            end else begin
                                state_win_cnt <= state_win_cnt + 8'd1;
                            end
                        end else begin
                            // Movement or foot pressure resumed: false alarm suppressed
                            state_out     <= STATE_MONITORING;
                            state_win_cnt <= 8'd0;
                        end
                    end

                    STATE_ALERT_COUNTDOWN: begin
                        countdown_active <= 1'b1;
                        buzzer_alert     <= ~state_win_cnt[0]; // Intermittent alert pulse
                        if (state_win_cnt + 8'd1 >= COUNTDOWN_WINS) begin
                            state_out           <= STATE_ALARM_DISPATCHED;
                            state_win_cnt       <= 8'd0;
                            countdown_active    <= 1'b0;
                            buzzer_alert        <= 1'b1;
                            emergency_confirmed <= 1'b1;
                        end else begin
                            state_win_cnt <= state_win_cnt + 8'd1;
                        end
                    end

                    STATE_ALARM_DISPATCHED: begin
                        emergency_confirmed <= 1'b1;
                        buzzer_alert        <= 1'b1;
                    end

                    default: begin
                        state_out     <= STATE_MONITORING;
                        state_win_cnt <= 8'd0;
                    end
                endcase
            end
        end else begin
            verifier_valid <= 1'b0;
        end
    end

endmodule
