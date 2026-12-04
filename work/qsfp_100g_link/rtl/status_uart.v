`timescale 1ns / 1ps
// Sends a 15-byte status frame every 200 ms at 9600 8N1:
//   A5 5A 4C 31 | status | err | fcs | code | ber | heartbeat[31:0] | 5A A5
// err  : phase-independent payload checker error events
// fcs  : CMAC per-lane bad-FCS pulses
// code : CMAC per-lane bad-code pulses
// ber  : CMAC hi_ber rising edges
module status_uart (
    input  wire       clk,        // 100 MHz
    input  wire [7:0] status,     // asynchronous status bits, synchronized here
    input  wire       beat_err_toggle,
    input  wire       fcs_toggle,
    input  wire       code_toggle,
    input  wire       ber_toggle,
    output wire       uart_tx
);

    reg [7:0] meta, sync;
    always @(posedge clk) begin
        meta <= status;
        sync <= meta;
    end

    wire [7:0] err_events, fcs_events, code_events, ber_events;
    edge_counter u_err  (.clk(clk), .sig(beat_err_toggle), .count(err_events));
    edge_counter u_fcs  (.clk(clk), .sig(fcs_toggle),      .count(fcs_events));
    edge_counter u_code (.clk(clk), .sig(code_toggle),     .count(code_events));
    edge_counter u_ber  (.clk(clk), .sig(ber_toggle),      .count(ber_events));

    reg [24:0] period = 25'd0;
    reg        start  = 1'b0;
    always @(posedge clk) begin
        if (period == 25'd19_999_999) begin
            period <= 25'd0;
            start  <= 1'b1;
        end else begin
            period <= period + 1'b1;
            start  <= 1'b0;
        end
    end

    reg [3:0]  idx      = 4'd0;
    reg        sending  = 1'b0;
    reg [31:0] heartbeat = 32'd0;
    reg [31:0] hb_live   = 32'd0;

    wire       busy;
    reg        send = 1'b0;
    reg  [7:0] data = 8'd0;

    always @(posedge clk) begin
        send <= 1'b0;
        if (!sending) begin
            if (start) begin
                sending   <= 1'b1;
                idx       <= 4'd0;
                hb_live   <= heartbeat;
                heartbeat <= heartbeat + 1'b1;
            end
        end else if (!busy && !send) begin
            case (idx)
                4'd0:  data <= 8'hA5;
                4'd1:  data <= 8'h5A;
                4'd2:  data <= 8'h4C;
                4'd3:  data <= 8'h31;
                4'd4:  data <= sync;
                4'd5:  data <= err_events;
                4'd6:  data <= fcs_events;
                4'd7:  data <= code_events;
                4'd8:  data <= ber_events;
                4'd9:  data <= hb_live[31:24];
                4'd10: data <= hb_live[23:16];
                4'd11: data <= hb_live[15:8];
                4'd12: data <= hb_live[7:0];
                4'd13: data <= 8'h5A;
                4'd14: data <= 8'hA5;
                default: data <= 8'h00;
            endcase
            if (idx == 4'd14) begin
                send    <= 1'b1;
                sending <= 1'b0;
            end else begin
                send <= 1'b1;
                idx  <= idx + 1'b1;
            end
        end
    end

    uart_tx u_uart (
        .clk  (clk),
        .send (send),
        .data (data),
        .tx   (uart_tx),
        .busy (busy)
    );

endmodule
