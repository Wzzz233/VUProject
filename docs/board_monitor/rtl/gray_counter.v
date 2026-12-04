`timescale 1ns / 1ps
// Free-running Gray counter in the probed clock domain, synchronized into clk_sys.
module gray_counter(
    input  wire        clk_in,
    input  wire        clk_sys,
    output reg  [31:0] gray_sync
);
reg  [31:0] bin;
reg  [31:0] gray;
reg  [31:0] s1;
wire [31:0] nxt = bin + 32'd1;

always @(posedge clk_in) begin
    bin  <= nxt;
    gray <= nxt ^ (nxt >> 1);
end

always @(posedge clk_sys) begin
    s1        <= gray;
    gray_sync <= s1;
end

endmodule
