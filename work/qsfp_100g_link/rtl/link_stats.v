`timescale 1ns / 1ps
// Counts rising edges of the CMAC per-lane error pulses in the RX clock domain.
module link_stats (
    input  wire       clk,          // txusrclk2 / RX clock
    input  wire       rst,          // usr_rx_reset
    input  wire [3:0] bad_fcs,
    input  wire [2:0] bad_code,
    input  wire       hi_ber,
    output reg        fcs_toggle,
    output reg        code_toggle,
    output reg        ber_toggle
);

    reg [3:0] fcs_d;
    reg [2:0] code_d;
    reg       ber_d;

    always @(posedge clk) begin
        if (rst) begin
            fcs_toggle  <= 1'b0;
            code_toggle <= 1'b0;
            ber_toggle  <= 1'b0;
            fcs_d       <= 4'd0;
            code_d      <= 3'd0;
            ber_d       <= 1'b0;
        end else begin
            if ((|bad_fcs) && !(|fcs_d))
                fcs_toggle <= ~fcs_toggle;
            if ((|bad_code) && !(|code_d))
                code_toggle <= ~code_toggle;
            if (hi_ber && !ber_d)
                ber_toggle <= ~ber_toggle;
            fcs_d  <= bad_fcs;
            code_d <= bad_code;
            ber_d  <= hi_ber;
        end
    end

endmodule
