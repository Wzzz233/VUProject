`timescale 1ns / 1ps
// Reads the lower and mapped upper 128-byte QSFP windows in separate transactions.
// Open-drain pins: drive 0 or release (external/internal pull-up).
module i2c_eeprom_reader #(
    parameter [11:0] QDIV = 12'd249
)(
    input  wire       clk,
    input  wire       rst,
    input  wire       start,
    input  wire [6:0] dev,
    output reg        busy,
    output reg        done,
    output reg        ack_err,
    output reg        bus_fault,
    output reg  [7:0] rd_data,
    output reg  [8:0] rd_addr,
    output reg        rd_we,
    inout  wire       scl,
    inout  wire       sda
);

// Default: 250 clocks per quarter period -> 100 kHz SCL at 100 MHz.
// Keep the released-clock timeout at 10 ms when changing the divider.
localparam [19:0] SCL_WAIT_LIMIT = 1_000_000 / (QDIV + 1) - 1;
// SFF-8636 tBUF is at least 20 us at the transaction boundaries.
localparam [10:0] TRANSFER_GAP_LAST = (2000 + QDIV) / (QDIV + 1) - 1;

localparam [3:0] S_IDLE   = 4'd0,
                 S_START  = 4'd1,
                 S_TX     = 4'd2,
                 S_ACK    = 4'd3,
                 S_RX     = 4'd4,
                 S_MACK   = 4'd5,
                 S_STOP   = 4'd6,
                 S_RSTART = 4'd7,
                 S_DONE   = 4'd8,
                 S_NEXT   = 4'd9;

reg [11:0] qcnt;
wire tick = (qcnt == QDIV);
always @(posedge clk) begin
    if (rst || tick) qcnt <= 12'd0;
    else             qcnt <= qcnt + 1'b1;
end

reg scl_oe, sda_oe;
assign scl = scl_oe ? 1'b0 : 1'bz;
assign sda = sda_oe ? 1'b0 : 1'bz;

reg [2:0] sda_s, scl_s;
wire sda_v = sda_s[2];
wire scl_v = scl_s[2];
always @(posedge clk) begin
    sda_s <= {sda_s[1:0], sda};
    scl_s <= {scl_s[1:0], scl};
end

reg [3:0] st;
reg [1:0] ph;
reg [3:0] bitn;
reg [7:0] txsh;
reg [7:0] rxsh;
reg [8:0] bcnt;
reg [2:0] seq;
reg       ack_sample;
reg [19:0] scl_wait;
reg [10:0] gap_ticks;
wire last_in_page = &bcnt[6:0];
wire wait_for_scl = (ph == 2'd2) &&
    (st == S_TX || st == S_ACK || st == S_RX || st == S_MACK ||
     st == S_RSTART || st == S_STOP);

always @(posedge clk) begin
    if (rst) begin
        st <= S_IDLE; ph <= 2'd0; busy <= 1'b0; done <= 1'b0; ack_err <= 1'b0;
        rd_we <= 1'b0; scl_oe <= 1'b0; sda_oe <= 1'b0; bitn <= 4'd0; bcnt <= 9'd0;
        seq <= 3'd0; txsh <= 8'd0; rxsh <= 8'd0; rd_data <= 8'd0; rd_addr <= 9'd0;
        ack_sample <= 1'b0; bus_fault <= 1'b0; scl_wait <= 20'd0; gap_ticks <= 11'd0;
    end else begin
        rd_we <= 1'b0;
        if (st == S_IDLE) begin
            scl_oe <= 1'b0;
            sda_oe <= 1'b0;
            if (start) begin
                ack_err <= 1'b0; seq <= 3'd0; bcnt <= 9'd0; gap_ticks <= 11'd0;
                bus_fault <= !(scl_v && sda_v);
                busy <= scl_v && sda_v;
                done <= !(scl_v && sda_v);
                if (scl_v && sda_v) begin
                    st <= S_START; ph <= 2'd0;
                end
            end
        end else if (tick) begin
            if (wait_for_scl && !scl_v) begin
                if (scl_wait == SCL_WAIT_LIMIT) begin
                    st <= S_IDLE; ph <= 2'd0; busy <= 1'b0; done <= 1'b1;
                    scl_oe <= 1'b0; sda_oe <= 1'b0; bus_fault <= 1'b1;
                end else begin
                    scl_wait <= scl_wait + 1'b1;
                end
            end else begin
                scl_wait <= 20'd0;
                case (st)
                    S_START: begin
                        case (ph)
                            2'd0: begin sda_oe <= 1'b1; ph <= 2'd1; end
                            2'd1: begin scl_oe <= 1'b1; ph <= 2'd0; txsh <= {dev, 1'b0}; bitn <= 4'd0; st <= S_TX; end
                        endcase
                    end
                    S_TX: begin
                        case (ph)
                            2'd0: begin sda_oe <= ~txsh[7]; ph <= 2'd1; end
                            2'd1: begin scl_oe <= 1'b0;    ph <= 2'd2; end
                            2'd2: begin                    ph <= 2'd3; end
                            2'd3: begin
                                scl_oe <= 1'b1;
                                txsh <= {txsh[6:0], 1'b0};
                                if (bitn == 4'd7) begin st <= S_ACK; ph <= 2'd0; end
                                else begin bitn <= bitn + 1'b1; ph <= 2'd0; end
                            end
                        endcase
                    end
                    S_ACK: begin
                        case (ph)
                            2'd0: begin sda_oe <= 1'b0; ph <= 2'd1; end
                            2'd1: begin scl_oe <= 1'b0; ph <= 2'd2; end
                            2'd2: begin ack_sample <= sda_v; ph <= 2'd3; end
                            2'd3: begin
                                scl_oe <= 1'b1; ph <= 2'd0;
                                ack_err <= ack_sample;
                                if (ack_sample) begin
                                    st <= S_STOP; ph <= 2'd0;
                                end else begin
                                    case (seq)
                                        3'd0: begin seq <= 3'd1; txsh <= bcnt[7:0]; bitn <= 4'd0; st <= S_TX; end
                                        3'd1: begin seq <= 3'd2; st <= S_RSTART; end
                                        3'd3: begin seq <= 3'd4; bitn <= 4'd0; st <= S_RX; end
                                        default: st <= S_STOP;
                                    endcase
                                end
                            end
                        endcase
                    end
                    S_RX: begin
                        case (ph)
                            2'd0: begin sda_oe <= 1'b0; ph <= 2'd1; end
                            2'd1: begin scl_oe <= 1'b0; ph <= 2'd2; end
                            2'd2: begin rxsh <= {rxsh[6:0], sda_v}; ph <= 2'd3; end
                            2'd3: begin
                                scl_oe <= 1'b1;
                                if (bitn == 4'd7) begin st <= S_MACK; ph <= 2'd0; end
                                else begin bitn <= bitn + 1'b1; ph <= 2'd0; end
                            end
                        endcase
                    end
                    S_MACK: begin
                        case (ph)
                            2'd0: begin sda_oe <= !last_in_page; ph <= 2'd1; end
                            2'd1: begin scl_oe <= 1'b0; ph <= 2'd2; end
                            2'd2: begin ph <= 2'd3; end
                            2'd3: begin
                                scl_oe <= 1'b1; sda_oe <= 1'b0;
                                rd_data <= rxsh; rd_addr <= bcnt; rd_we <= 1'b1;
                                bitn <= 4'd0;
                                if (last_in_page) begin st <= S_STOP; ph <= 2'd0; end
                                else begin bcnt <= bcnt + 1'b1; st <= S_RX; ph <= 2'd0; end
                            end
                        endcase
                    end
                    S_RSTART: begin
                        case (ph)
                            2'd0: begin sda_oe <= 1'b0; ph <= 2'd1; end
                            2'd1: begin
                                if (gap_ticks == TRANSFER_GAP_LAST) begin
                                    gap_ticks <= 11'd0; scl_oe <= 1'b0; ph <= 2'd2;
                                end else begin
                                    gap_ticks <= gap_ticks + 1'b1;
                                end
                            end
                            2'd2: begin sda_oe <= 1'b1; ph <= 2'd3; end
                            2'd3: begin scl_oe <= 1'b1; ph <= 2'd0; txsh <= {dev, 1'b1}; bitn <= 4'd0; seq <= 3'd3; st <= S_TX; end
                        endcase
                    end
                    S_STOP: begin
                        case (ph)
                            2'd0: begin sda_oe <= 1'b1; ph <= 2'd1; end
                            2'd1: begin scl_oe <= 1'b0; ph <= 2'd2; end
                            2'd2: begin sda_oe <= 1'b0; ph <= 2'd3; end
                            2'd3: begin
                                ph <= 2'd0;
                                if (bcnt == 9'd127) begin
                                    bcnt <= 9'd128; seq <= 3'd0; st <= S_NEXT;
                                end else begin
                                    st <= S_DONE;
                                end
                            end
                        endcase
                    end
                    // Leave a bus-free interval after STOP before the next START.
                    S_NEXT: begin
                        if (gap_ticks == TRANSFER_GAP_LAST) begin
                            gap_ticks <= 11'd0;
                            if (scl_v && sda_v) begin
                                st <= S_START;
                            end else begin
                                bus_fault <= 1'b1; st <= S_DONE;
                            end
                        end else begin
                            gap_ticks <= gap_ticks + 1'b1;
                        end
                    end
                    S_DONE: begin
                        busy <= 1'b0; done <= 1'b1; st <= S_IDLE;
                    end
                    default: st <= S_IDLE;
                endcase
            end
        end
    end
end

endmodule
