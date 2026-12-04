`timescale 1ns / 1ps

module tb_reader;
    reg clk = 1'b0;
    reg rst = 1'b1;
    reg start = 1'b0;
    reg hold_sda = 1'b0;
    reg hold_scl = 1'b0;
    wire busy, done, ack_err, bus_fault, rd_we;
    tri1 scl, sda;

    always #5 clk = !clk;
    assign scl = hold_scl ? 1'b0 : 1'bz;
    assign sda = hold_sda ? 1'b0 : 1'bz;

    i2c_eeprom_reader dut(
        .clk(clk), .rst(rst), .start(start), .dev(7'h50), .busy(busy),
        .done(done), .ack_err(ack_err), .bus_fault(bus_fault),
        .rd_data(), .rd_addr(), .rd_we(rd_we), .scl(scl), .sda(sda)
    );

    task reset_reader;
        begin
            rst = 1'b1;
            repeat (8) @(negedge clk);
            rst = 1'b0;
            repeat (8) @(negedge clk);
        end
    endtask

    task start_reader;
        begin
            start = 1'b1;
            @(negedge clk);
            start = 1'b0;
            wait (done);
            @(negedge clk);
        end
    endtask

    initial begin
        hold_sda = 1'b1;
        reset_reader;
        start_reader;
        if (!bus_fault || ack_err || busy || rd_we || dut.scl_oe || dut.sda_oe)
            $fatal(1, "A stuck SDA at idle must stop the read without driving the bus");

        hold_sda = 1'b0;
        reset_reader;
        fork
            start_reader;
            begin
                @(negedge scl);
                hold_scl = 1'b1;
            end
        join
        if (!bus_fault || ack_err || busy || rd_we || dut.scl_oe || dut.sda_oe)
            $fatal(1, "A clock held low during transfer must time out and release both lines");

        hold_scl = 1'b0;
        reset_reader;
        start_reader;
        if (bus_fault || !ack_err || busy || rd_we)
            $fatal(1, "A pulled-up bus without a slave must report NACK");

        $display("PASS: blocked bus, SCL timeout and real NACK are distinguished");
        $finish;
    end

    initial begin
        #30_000_000;
        $fatal(1, "Test timed out");
    end
endmodule
