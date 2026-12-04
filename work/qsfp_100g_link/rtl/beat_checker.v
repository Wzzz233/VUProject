`timescale 1ns / 1ps
// Phase-independent payload checker for the CMAC example packet generator.
//
// The generator holds one repeated byte for every 512-bit beat of a packet and
// increments that byte once per packet (255 -> 6).  The CMAC RX AXIS presents
// the last beat of a frame with only the upper bytes valid (the low bytes of
// tkeep are cleared), so the reference byte must be taken from the first *set*
// tkeep bit, not from data[7:0].
module beat_checker (
    input  wire         clk,          // txusrclk2 / RX AXIS clock
    input  wire         rst,          // usr_rx_reset, active high
    input  wire         valid,
    input  wire         last,
    input  wire [511:0] data,
    input  wire [63:0]  keep,
    output reg          err_toggle
);

    reg        locked;
    reg  [7:0] expected;
    reg  [7:0] first_byte;
    reg  [7:0] ref_byte;
    reg  [7:0] beat_in_frame;
    reg        found;
    integer    i, j;
    reg        byte_bad;

    // First valid byte: lowest set bit of tkeep.
    always @(*) begin
        ref_byte = 8'd0;
        found    = 1'b0;
        for (j = 0; j < 64; j = j + 1) begin
            if (!found && keep[j]) begin
                ref_byte = data[j*8 +: 8];
                found    = 1'b1;
            end
        end
    end

    always @(posedge clk) begin
        if (rst) begin
            locked        <= 1'b0;
            expected      <= 8'd0;
            first_byte    <= 8'd0;
            beat_in_frame <= 8'd0;
            err_toggle    <= 1'b0;
        end else if (valid) begin
            byte_bad = 1'b0;
            for (i = 0; i < 64; i = i + 1) begin
                if (keep[i] && (data[i*8 +: 8] != ref_byte))
                    byte_bad = 1'b1;
            end

            if (beat_in_frame == 8'd0)
                first_byte <= ref_byte;

            // One toggle per errored beat.  Single-beat frames are pause
            // frames; multi-beat frames must keep the byte constant and
            // increment it once per packet (255 -> 6).
            if (((beat_in_frame != 8'd0 || !last) && byte_bad) ||
                (last && (beat_in_frame != 8'd0) &&
                 ((ref_byte != first_byte) ||
                  (locked && (ref_byte != expected)))))
                err_toggle <= ~err_toggle;

            if (last) begin
                if (beat_in_frame != 8'd0) begin
                    locked   <= 1'b1;
                    expected <= (ref_byte == 8'd255) ? 8'd6 : ref_byte + 8'd1;
                end
                beat_in_frame <= 8'd0;
            end else begin
                beat_in_frame <= beat_in_frame + 8'd1;
            end
        end
    end

endmodule
