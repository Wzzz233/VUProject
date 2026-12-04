`timescale 1ns / 1ps
// Counts transitions of an asynchronous toggle in the local clock domain.
module edge_counter (
    input  wire       clk,
    input  wire       sig,
    output reg  [7:0] count
);

    reg [2:0] sync;
    reg       prev;

    initial begin
        sync  = 3'd0;
        prev  = 1'b0;
        count = 8'd0;
    end

    always @(posedge clk) begin
        sync <= {sync[1:0], sig};
        prev <= sync[1];
        if (sync[1] != prev)
            count <= count + 1'b1;
    end

endmodule
