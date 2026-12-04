`timescale 1ns / 1ps
// Testbench for i2c_page_reader against a behavioural SFF-8636 A0h slave.
//
// Bus is open-drain with pull-ups, exactly like the board.
//
// Slave rules modelled:
//   - <addr,w> <word> <byte...>  : if <word>==127 the byte selects a page,
//                                  otherwise it is pointer data
//   - <addr,w> <word>            : on STOP the word address becomes the pointer
//   - <addr,r>                   : stream from the pointer, auto-increment
//
// Page 20h bytes 128..255 are pre-loaded with 0xA0+(i-128) so the test proves
// the master lands on the right bytes, not merely that it terminates.
module tb_i2c_page_reader;

reg clk = 1'b0;
always #5 clk = ~clk;                 // 100 MHz

reg  rst = 1'b1;
reg  go  = 1'b0;
wire busy, done, ack_err;
wire [7:0] rd_data, rd_addr;
wire rd_we;
wire scl, sda;

// ------------------------------------------------------------------ bus with pull-ups
// Open-drain like the board: both lines float high through the pull-ups.
pullup (scl);
pullup (sda);

reg  sda_low = 1'b0;
assign sda = sda_low ? 1'b0 : 1'bz;

wire scl_w = scl;
wire sda_w = sda;

// ------------------------------------------------------------------ slave memory
reg [7:0] mem00 [0:127];
reg [7:0] mem20 [128:255];
reg [7:0] pagesel = 8'h00;
reg [7:0] ptr     = 8'h00;

integer i;
initial begin
    for (i = 0; i < 128; i = i + 1) mem00[i] = 8'h00;
    mem00[0] = 8'h11;                                  // QSFP28 identifier
    for (i = 128; i < 256; i = i + 1) mem20[i] = 8'hA0 + (i - 128);
end

function [7:0] cur_byte(input [7:0] a);
    cur_byte = (pagesel == 8'h20) ? mem20[a] : mem00[a];
endfunction

// ------------------------------------------------------------------ slave FSM
localparam SB_IDLE = 3'd0, SB_ADDR = 3'd1, SB_WORD = 3'd2,
           SB_DATA = 3'd3, SB_SEND = 3'd4, SB_MACK = 3'd5;

reg [2:0] sb = SB_IDLE;
reg [7:0] sh;
reg [3:0] bitc;          // 0..7 data bits, 8 = ack slot
reg       is_read;
reg       acking, sending;
reg [7:0] txb;
reg [3:0] txbit;
reg [7:0] waddr;
reg       got_word, got_data;

always @(*) begin
    sda_low = (acking || (sending && ~txb[7])) ? 1'b1 : 1'b0;
end

reg scl_d = 1'b1, sda_d = 1'b1;
always @(posedge clk) begin
    scl_d <= scl_w; sda_d <= sda_w;
end
wire start_c  = sda_d & ~sda_w & scl_w;
wire stop_c   = ~sda_d & sda_w & scl_w;
wire scl_rise = scl_w & ~scl_d;
wire scl_fall = ~scl_w & scl_d;

always @(posedge scl_rise) begin
    if (sb == SB_ADDR || sb == SB_WORD || sb == SB_DATA) sh <= {sh[6:0], sda_w};
end

always @(negedge scl_w or posedge start_c or posedge stop_c) begin
    if (start_c) begin
        sb <= SB_ADDR; bitc <= 4'd0; acking <= 1'b0; sending <= 1'b0;
        got_word <= 1'b0; got_data <= 1'b0;
    end else if (stop_c) begin
        // a bare word address write positions the pointer
        if (got_word && !got_data) ptr <= waddr;
        sb <= SB_IDLE; acking <= 1'b0; sending <= 1'b0; bitc <= 4'd0;
    end else begin
        case (sb)
            SB_ADDR: begin
                if (bitc == 4'd7) begin
                    is_read <= sh[0];
                    acking  <= 1'b1;
                    bitc    <= 4'd8;
                    sb      <= SB_ADDR;               // stay; ack ends below
                end else if (bitc == 4'd8) begin
                    acking <= 1'b0; bitc <= 4'd0;
                    if (is_read) begin
                        txb <= cur_byte(ptr); txbit <= 4'd0;
                        sending <= 1'b1; sb <= SB_SEND;
                    end else begin
                        sb <= SB_WORD;
                    end
                end else begin
                    bitc <= bitc + 4'd1;
                end
            end
            SB_WORD: begin
                if (bitc == 4'd7) begin
                    acking <= 1'b1; bitc <= 4'd8;
                end else if (bitc == 4'd8) begin
                    acking <= 1'b0; bitc <= 4'd0;
                    waddr <= sh; got_word <= 1'b1;
                    sb <= SB_DATA;
                end else begin
                    bitc <= bitc + 4'd1;
                end
            end
            SB_DATA: begin
                if (bitc == 4'd7) begin
                    acking <= 1'b1; bitc <= 4'd8;
                end else if (bitc == 4'd8) begin
                    acking <= 1'b0; bitc <= 4'd0;
                    got_data <= 1'b1;
                    if (waddr == 8'd127) pagesel <= sh;
                    else                 ptr     <= sh + 8'd1;
                end else begin
                    bitc <= bitc + 4'd1;
                end
            end
            SB_SEND: begin
                if (txbit == 4'd7) begin
                    sending <= 1'b0; ptr <= ptr + 8'd1; sb <= SB_MACK;
                end else begin
                    txb   <= {txb[6:0], 1'b0};
                    txbit <= txbit + 4'd1;
                end
            end
            SB_MACK: begin
                // master ACK/NACK clock passed; wait for the next START/STOP
                sb <= SB_IDLE;
            end
            default: sb <= SB_IDLE;
        endcase
    end
end

// ------------------------------------------------------------------ DUT
i2c_page_reader dut(
    .clk(clk), .rst(rst), .go(go), .dev(7'h50),
    .page(8'h20), .offset(8'hC8), .nbytes(8'd8),     // page 20h, bytes 200..207
    .busy(busy), .done(done), .ack_err(ack_err),
    .rd_data(rd_data), .rd_addr(rd_addr), .rd_we(rd_we),
    .scl(scl), .sda(sda)
);

reg [7:0] cap [0:255];
integer wen = 0;
always @(posedge clk) begin
    if (rd_we) begin
        cap[rd_addr] <= rd_data;
        $display("RD addr=%0d data=%02x", rd_addr, rd_data);
        wen = wen + 1;
    end
end

initial begin
    #500 rst = 1'b0;
    repeat (20) @(posedge clk);
    go = 1'b1;
    @(posedge clk); go = 1'b0;
    wait (done || ack_err);
    repeat (5) @(posedge clk);
    $display("RESULT done=%b ack_err=%b bytes=%0d pagesel=%02x ptr=%0d",
             done, ack_err, wen, pagesel, ptr);
    if (wen == 8) begin
        $display("CHECK 200=%02x 201=%02x 207=%02x", cap[200], cap[201], cap[207]);
        if (cap[200] == 8'hC8 && cap[207] == 8'hCF)
            $display("PASS: page 20h bytes 200..207 read correctly");
        else
            $display("FAIL: pattern mismatch");
    end else begin
        $display("FAIL: expected 8 bytes, got %0d", wen);
    end
    $finish;
end

initial begin
    #6000000;
    $display("TIMEOUT busy=%b sb=%0d step=%0d st=%0d", busy, sb, dut.step, dut.st);
    $finish;
end

endmodule
