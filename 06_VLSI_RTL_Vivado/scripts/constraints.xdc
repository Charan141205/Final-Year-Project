# ==============================================================================
# Constraints:  constraints.xdc
# Target Part:  Xilinx Artix-7 xc7a35tcpg236-1 (Vivado 2025.2)
# Description:  Primary 100 MHz clock constraint (10.0 ns period) and I/O timing
#               budgets for Smart Footwear 6-Stage Low-Power RTL Engine.
# ==============================================================================

# Primary System Clock: 100.0 MHz (10.000 ns)
# (For 50 MHz operation, change -period to 20.000 and -waveform to {0.000 10.000})
create_clock -period 10.000 -name sys_clk -waveform {0.000 5.000} [get_ports clk]

# Clock Uncertainty (jitter + margin)
set_clock_uncertainty -setup 0.150 [get_clocks sys_clk]
set_clock_uncertainty -hold  0.050 [get_clocks sys_clk]

# Input & Output Timing Budgets relative to sys_clk
set_input_delay  -clock [get_clocks sys_clk] -max 2.000 [get_ports -filter {DIRECTION == IN && NAME != "clk"}]
set_input_delay  -clock [get_clocks sys_clk] -min 1.000 [get_ports -filter {DIRECTION == IN && NAME != "clk"}]
set_output_delay -clock [get_clocks sys_clk] -max 2.000 [get_ports -filter {DIRECTION == OUT}]
set_output_delay -clock [get_clocks sys_clk] -min 0.500 [get_ports -filter {DIRECTION == OUT}]

# Power Estimation Operating Conditions
set_operating_conditions -grade commercial -process typical -ambient_temp 25.0
