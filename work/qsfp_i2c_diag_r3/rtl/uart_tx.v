`timescale 1ns / 1ps
// Simple 8N1 UART transmitter, 100 MHz -> BAUD_DIV+1 cycles per bit.
module uart_tx #(
    parameter integer BAUD_DIV = 10416
)(
    input  wire       clk,
    input  wire       send,
    input  wire [7:0] data,
    output reg        tx,
    output reg        busy
);

reg [13:0] div;
reg [3:0]  bitn;
reg [9:0]  sh;

always @(posedge clk) begin
    if (!busy) begin
        tx <= 1'b1;
        if (send) begin
            sh   <= {1'b1, data, 1'b0};
            busy <= 1'b1;
            div  <= 14'd0;
            bitn <= 4'd0;
            tx   <= 1'b0;              // start bit
        end
    end else begin
        if (div == BAUD_DIV) begin
            div <= 14'd0;
            if (bitn == 4'd9) begin
                busy <= 1'b0;
                tx   <= 1'b1;
            end else begin
                sh   <= {1'b1, sh[9:1]};
                tx   <= sh[1];
                bitn <= bitn + 1'b1;
            end
        end else begin
            div <= div + 1'b1;
        end
    end
end

endmodule
