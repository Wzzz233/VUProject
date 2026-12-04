`timescale 1ns / 1ps

module eeprom_trial #(parameter [11:0] DIV = 12'd249)(output reg passed = 1'b0);
    reg clk = 1'b0;
    reg rst = 1'b1;
    reg start = 1'b0;
    reg slave_low = 1'b0;
    tri1 scl, sda;
    wire done, ack_err, bus_fault, rd_we;
    wire [7:0] rd_data;
    wire [8:0] rd_addr;
    integer received = 0;
    integer address;
    time last_start;
    time last_stop = 0;

    always #5 clk = !clk;
    assign sda = slave_low ? 1'b0 : 1'bz;

`ifdef READER_BASE
    assign bus_fault = 1'b0;
    i2c_eeprom_reader dut(
        .ack_err(ack_err),
`else
    i2c_eeprom_reader #(.QDIV(DIV)) dut(
        .ack_err(ack_err), .bus_fault(bus_fault),
`endif
        .clk(clk), .rst(rst), .start(start), .dev(7'h50), .busy(),
        .done(done),
        .rd_data(rd_data), .rd_addr(rd_addr), .rd_we(rd_we), .scl(scl), .sda(sda)
    );

    function [7:0] content;
        input [7:0] offset;
        begin
            content = offset == 0 ? 8'h11 : (offset ^ 8'h52);
        end
    endfunction

    task wait_start;
        begin
            @(negedge sda);
            while (scl !== 1'b1) @(negedge sda);
            last_start = $time;
            @(negedge scl);
        end
    endtask

    task accept_byte;
        input [7:0] expected;
        reg [7:0] byte_value;
        integer i;
        begin
            for (i = 7; i >= 0; i = i - 1) begin
                @(posedge scl);
                byte_value[i] = sda;
                @(negedge scl);
            end
            if (byte_value !== expected)
                $fatal(1, "Expected host byte %02h, got %02h", expected, byte_value);
            slave_low = 1'b1;
            @(posedge scl);
            @(negedge scl);
            slave_low = 1'b0;
        end
    endtask

    task send_byte;
        input [7:0] byte_value;
        input last_byte;
        integer i;
        begin
            for (i = 7; i >= 0; i = i - 1) begin
                slave_low = !byte_value[i];
                @(posedge scl);
                @(negedge scl);
            end
            slave_low = 1'b0;
            @(posedge scl);
            if (sda !== last_byte)
                $fatal(1, "Host must ACK each byte and NACK the last byte");
            @(negedge scl);
        end
    endtask

    task begin_read;
        input [7:0] offset;
        time offset_ack_end;
        begin
            wait_start;
            if (last_stop != 0 && last_start - last_stop < 20_000)
                $fatal(1, "STOP to START was less than 20 us");
            accept_byte(8'hA0);
            accept_byte(offset);
            offset_ack_end = $time;
            wait_start;
            if (last_start - offset_ack_end < 20_000)
                $fatal(1, "Offset ACK to repeated START was less than 20 us");
            accept_byte(8'hA1);
        end
    endtask

    task end_read;
        begin
            @(posedge sda);
            while (scl !== 1'b1) @(posedge sda);
            last_stop = $time;
        end
    endtask

    always @(posedge clk) begin
        if (rd_we) begin
            if (received > 255 || rd_addr !== received[8:0] || rd_data !== content(received[7:0]))
                $fatal(1, "QDIV %0d: expected byte %0d=%02h, got %0d=%02h",
                       DIV, received, content(received[7:0]), rd_addr, rd_data);
            received = received + 1;
        end
    end

    initial begin
        begin_read(8'h00);
`ifdef READER_R2
        // This target follows SFF-8636: the lower window rolls back to 00h.
        for (address = 0; address < 256; address = address + 1)
            send_byte(content({1'b0, address[6:0]}), address == 255);
`else
        for (address = 0; address < 128; address = address + 1)
            send_byte(content(address[7:0]), address == 127);
        end_read;
        begin_read(8'h80);
        for (address = 128; address < 256; address = address + 1)
            send_byte(content(address[7:0]), address == 255);
        end_read;
`endif
    end

    initial begin
        repeat (10) @(negedge clk);
        rst = 1'b0;
        repeat (4) @(negedge clk);
        start = 1'b1;
        @(negedge clk);
        start = 1'b0;
        wait (done);
        @(negedge clk);
        if (ack_err || bus_fault || received != 256 || scl !== 1'b1 || sda !== 1'b1)
            $fatal(1, "QDIV %0d: read incomplete or bus not released", DIV);
        $display("PASS: QDIV=%0d read both 128-byte windows with the 20 us minimum gaps", DIV);
        passed = 1'b1;
    end
endmodule

module tb_eeprom;
    wire fast_passed;
    eeprom_trial fast(.passed(fast_passed));
`ifdef READER_R2
    wire slow_passed = 1'b1;
`elsif READER_BASE
    wire slow_passed = 1'b1;
`else
    wire slow_passed;
    eeprom_trial #(.DIV(12'd999)) slow(.passed(slow_passed));
`endif
    initial begin
        wait (fast_passed && slow_passed);
        $finish;
    end
    initial begin
        #105_000_000;
        $fatal(1, "EEPROM test timed out");
    end
endmodule
