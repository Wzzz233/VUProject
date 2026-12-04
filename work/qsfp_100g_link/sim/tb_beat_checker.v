`timescale 1ns / 1ps
module tb_beat_checker;
    reg clk = 0, rst = 1, valid = 0, last = 0;
    reg [511:0] data = 0;
    reg [63:0] keep = 64'hFFFF_FFFF_FFFF_FFFF;
    wire err;
    integer errors = 0;
    integer i;

    beat_checker dut (
        .clk(clk), .rst(rst), .valid(valid), .last(last),
        .data(data), .keep(keep), .err_toggle(err)
    );

    always #1 clk = ~clk;
    always @(err) if (!rst) errors = errors + 1;

    task beat(input [7:0] b, input l);
        begin
            @(negedge clk); data = {64{b}}; valid = 1; last = l;
            @(negedge clk); valid = 0; last = 0;
        end
    endtask

    task frame(input [7:0] b);
        integer k;
        begin
            for (k = 0; k < 9; k = k + 1) begin
                if (k == 8) begin
                    // Last beat: low byte is not valid; valid bytes carry b.
                    @(negedge clk);
                    data = {64{b}}; data[7:0] = 8'hFF;
                    keep = 64'hFFFF_FFFF_FFFF_FFFE;
                    valid = 1; last = 1;
                    @(negedge clk);
                    valid = 0; last = 0; keep = 64'hFFFF_FFFF_FFFF_FFFF;
                end else
                    beat(b, 0);
            end
        end
    endtask

    initial begin
        repeat (4) @(negedge clk);
        rst = 0;

        frame(8'd6);                 // lock, expected 7
        beat(8'hFF, 1);              // pause frame, skipped
        frame(8'd7);                 // clean, expected 8

        // Middle beat with one non-matching byte: one byte_bad error.
        for (i = 0; i < 9; i = i + 1) begin
            if (i == 3) begin
                @(negedge clk); data = {64{8'd8}}; data[80 +: 8] = 8'h00; valid = 1; last = 0;
                @(negedge clk); valid = 0; last = 0;
            end else
                beat(8'd8, (i == 8));
        end

        // Last beat carries the wrong packet byte: first/last mismatch and
        // sequence error (expected 9, last 10).
        for (i = 0; i < 9; i = i + 1) begin
            if (i == 8) begin
                @(negedge clk);
                data = {64{8'd10}}; data[7:0] = 8'hFF;
                keep = 64'hFFFF_FFFF_FFFF_FFFE;
                valid = 1; last = 1;
                @(negedge clk);
                valid = 0; last = 0; keep = 64'hFFFF_FFFF_FFFF_FFFF;
            end else
                beat(8'd9, 0);
        end

        frame(8'd11);                // clean, expected 12

        repeat (3) @(negedge clk);
        $display("ERRORS %0d", errors);
        if (errors != 2) $fatal(1, "expected 2 errors");
        $finish;
    end
endmodule
