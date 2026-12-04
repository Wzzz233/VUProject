`timescale 1ns / 1ps
// Board monitor v2:
//  - Gray counters in each probed clock domain -> true frequency at 1 s gate
//  - idle level of QSFP I2C lines sampled before the transceiver starts
//  - QSFP A/B A0h EEPROM (256 bytes each) over I2C
//  - button H24
//  - fixed binary frame on COM12 (9600 8N1):
//      A5 5A 44 34 | u32 H26 | u32 Y8 | u32 Y5 | u8 BTN | u8 FLAGS | u8 IDLE
//      | 256B A0h(A) | 256B A0h(B) | 5A A5
//    FLAGS: bit0=A present, bit1=A NACK, bit2=B present, bit3=B NACK,
//           bit4=A done, bit5=B done, bit6=A bus fault, bit7=B bus fault
//    IDLE: low nibble=10.5 ms, high nibble=2.5 s. Both nibbles use A SDA,
//          A SCL, B SDA, B SCL starting with the least significant bit.
module board_monitor #(
    parameter [11:0] I2C_QDIV = 12'd249
)(
    input  wire clk_y2_p,
    input  wire clk_y2_n,
    input  wire clk_h26,
    input  wire clk_y8_p,
    input  wire clk_y8_n,
    input  wire clk_y5_p,
    input  wire clk_y5_n,
    input  wire btn,
    input  wire qsfp_a_prsn,
    input  wire qsfp_b_prsn,
    inout  wire qsfp_a_scl,
    inout  wire qsfp_a_sda,
    inout  wire qsfp_b_scl,
    inout  wire qsfp_b_sda,
    output wire qsfp_a_rst,
    output wire qsfp_a_lpmode,
    output wire qsfp_a_modsel,
    output wire qsfp_b_rst,
    output wire qsfp_b_lpmode,
    output wire qsfp_b_modsel,
    output wire uart_tx,
    output wire [7:0] led
);

assign qsfp_a_rst    = 1'b1;
assign qsfp_a_lpmode = 1'b0;
assign qsfp_a_modsel = 1'b0;
assign qsfp_b_rst    = 1'b1;
assign qsfp_b_lpmode = 1'b0;
assign qsfp_b_modsel = 1'b0;

// ---------------------------------------------------------------- main clock
wire clk_ibuf;
IBUFGDS u_clk(.I(clk_y2_p), .IB(clk_y2_n), .O(clk_ibuf));
wire clk;
BUFG u_bufg(.I(clk_ibuf), .O(clk));

// ---------------------------------------------------------------- probe clocks
wire h26_i, y8_i, y5_i;
IBUF   u_h26(.I(clk_h26),  .O(h26_i));
IBUFDS u_y8 (.I(clk_y8_p), .IB(clk_y8_n), .O(y8_i));
IBUFDS u_y5 (.I(clk_y5_p), .IB(clk_y5_n), .O(y5_i));

wire h26_clk, y8_clk, y5_clk;
BUFG b_h26(.I(h26_i), .O(h26_clk));
BUFG b_y8 (.I(y8_i),  .O(y8_clk));
BUFG b_y5 (.I(y5_i),  .O(y5_clk));

wire [31:0] gray_h26, gray_y8, gray_y5;
gray_counter u_g_h26(.clk_in(h26_clk), .clk_sys(clk), .gray_sync(gray_h26));
gray_counter u_g_y8 (.clk_in(y8_clk),  .clk_sys(clk), .gray_sync(gray_y8));
gray_counter u_g_y5 (.clk_in(y5_clk),  .clk_sys(clk), .gray_sync(gray_y5));

function [31:0] g2b;
    input [31:0] g;
    integer i;
    begin
        g2b[31] = g[31];
        for (i = 30; i >= 0; i = i - 1)
            g2b[i] = g2b[i+1] ^ g[i];
    end
endfunction

wire [31:0] bin_h26 = g2b(gray_h26);
wire [31:0] bin_y8  = g2b(gray_y8);
wire [31:0] bin_y5  = g2b(gray_y5);

// ---------------------------------------------------------------- 1 s gate
reg [26:0] gate;
reg [31:0] lat_h26, lat_y8, lat_y5;
reg [31:0] prv_h26, prv_y8, prv_y5;

always @(posedge clk) begin
    if (gate == 27'd99_999_999) begin
        gate    <= 27'd0;
        lat_h26 <= bin_h26 - prv_h26;
        lat_y8  <= bin_y8  - prv_y8;
        lat_y5  <= bin_y5  - prv_y5;
        prv_h26 <= bin_h26;
        prv_y8  <= bin_y8;
        prv_y5  <= bin_y5;
    end else begin
        gate <= gate + 1'b1;
    end
end

// ---------------------------------------------------------------- power-on reset / start
reg [20:0] pwr = 21'd0;
always @(posedge clk) begin
    if (!pwr[20]) pwr <= pwr + 1'b1;
end
wire rst = ~pwr[20];
reg pwr_d = 1'b0;
always @(posedge clk) pwr_d <= pwr[20];
wire early_sample = pwr[20] & ~pwr_d;

// Give the management interface more than the specified 2 s to start.
reg [27:0] startup_cycles = 28'd0;
wire start_pulse = startup_cycles == 28'd249_999_999;
always @(posedge clk) begin
    if (startup_cycles != 28'd250_000_000)
        startup_cycles <= startup_cycles + 1'b1;
end

reg [2:0] a_prsn_s, b_prsn_s;

// ---------------------------------------------------------------- QSFP EEPROM
wire       a_busy, a_done, a_err, a_fault, a_we;
wire [7:0] a_data;
wire [8:0] a_addr;
wire       b_busy, b_done, b_err, b_fault, b_we;
wire [7:0] b_data;
wire [8:0] b_addr;

i2c_eeprom_reader #(.QDIV(I2C_QDIV)) u_i2c_a(
    .clk(clk), .rst(rst), .start(start_pulse && !a_prsn_s[2]), .dev(7'h50),
    .busy(a_busy), .done(a_done), .ack_err(a_err), .bus_fault(a_fault),
    .rd_data(a_data), .rd_addr(a_addr), .rd_we(a_we),
    .scl(qsfp_a_scl), .sda(qsfp_a_sda)
);

i2c_eeprom_reader #(.QDIV(I2C_QDIV)) u_i2c_b(
    .clk(clk), .rst(rst), .start(start_pulse && !b_prsn_s[2]), .dev(7'h50),
    .busy(b_busy), .done(b_done), .ack_err(b_err), .bus_fault(b_fault),
    .rd_data(b_data), .rd_addr(b_addr), .rd_we(b_we),
    .scl(qsfp_b_scl), .sda(qsfp_b_sda)
);

reg [7:0] mem_a [0:255];
reg [7:0] mem_b [0:255];
always @(posedge clk) begin
    if (a_we) mem_a[a_addr[7:0]] <= a_data;
    if (b_we) mem_b[b_addr[7:0]] <= b_data;
end

// ---------------------------------------------------------------- presence / idle
reg [1:0] btn_s, a_sda_s, a_scl_s, b_sda_s, b_scl_s;
reg btn_r;
reg [3:0] idle_early = 4'd0;
reg [3:0] idle_late = 4'd0;
wire [3:0] idle_pins = {b_scl_s[1], b_sda_s[1], a_scl_s[1], a_sda_s[1]};
always @(posedge clk) begin
    a_prsn_s <= {a_prsn_s[1:0], qsfp_a_prsn};
    b_prsn_s <= {b_prsn_s[1:0], qsfp_b_prsn};
    btn_s    <= {btn_s[0], btn};
    btn_r    <= btn_s[1];
    a_sda_s  <= {a_sda_s[0], qsfp_a_sda};
    a_scl_s  <= {a_scl_s[0], qsfp_a_scl};
    b_sda_s  <= {b_sda_s[0], qsfp_b_sda};
    b_scl_s  <= {b_scl_s[0], qsfp_b_scl};
    if (early_sample) idle_early <= idle_pins;
    if (start_pulse) idle_late <= idle_pins;
end
wire [7:0] flags = {b_fault, a_fault, b_done, a_done,
                    b_err, ~b_prsn_s[2], a_err, ~a_prsn_s[2]};
wire [7:0] idle  = {idle_late, idle_early};

// ---------------------------------------------------------------- frame streamer
reg  [9:0] fidx;
wire [7:0] ridx = fidx[7:0] - 8'd19;
wire [1:0] cs   = ~fidx[1:0];

reg  [7:0] fb;
always @(*) begin
    fb = 8'h00;
    if      (fidx == 10'd0)  fb = 8'hA5;
    else if (fidx == 10'd1)  fb = 8'h5A;
    else if (fidx == 10'd2)  fb = 8'h44;
    else if (fidx == 10'd3)  fb = 8'h34;
    else if (fidx <  10'd8)  fb = lat_h26 >> {cs, 3'b000};
    else if (fidx <  10'd12) fb = lat_y8  >> {cs, 3'b000};
    else if (fidx <  10'd16) fb = lat_y5  >> {cs, 3'b000};
    else if (fidx == 10'd16) fb = {7'b0, btn_r};
    else if (fidx == 10'd17) fb = flags;
    else if (fidx == 10'd18) fb = idle;
    else if (fidx <  10'd275) fb = mem_a[ridx];
    else if (fidx <  10'd531) fb = mem_b[ridx];
    else if (fidx == 10'd531) fb = 8'h5A;
    else                      fb = 8'hA5;
end

reg  tx_send;
wire tx_busy;
uart_tx u_uart(.clk(clk), .send(tx_send), .data(fb), .tx(uart_tx), .busy(tx_busy));

always @(posedge clk) begin
    if (tx_send) begin
        tx_send <= 1'b0;
        fidx    <= (fidx == 10'd532) ? 10'd0 : fidx + 1'b1;
    end else if (!tx_busy) begin
        tx_send <= 1'b1;
    end
end

// ---------------------------------------------------------------- LEDs
reg [25:0] hb;
always @(posedge clk) hb <= hb + 1'b1;
assign led = {3'b000, b_err, a_err, b_done, a_done, hb[25]};

endmodule
