`timescale 1ns / 1ps
// 100G optical link bring-up on QSFP A (CMAC_SITE_X0Y1, GTY X0Y16..X0Y19).
// The CMAC example design owns the GT/AXI-Lite/packet-generator bring-up;
// this wrapper only supplies power-on reset, the QSFP control levels and a
// UART status frame so both boards can be observed from COM12 / COM21.
module link_top (
    input  wire       clk_h26,        // H26, 100 MHz TCXO, LVCMOS12
    input  wire       qsfp_a_prsn,
    output wire       qsfp_a_rst,
    output wire       qsfp_a_lpmode,
    output wire       qsfp_a_modsel,
    output wire       uart_tx,
    output wire [7:0] led,

    input  wire [3:0] gt_rxp_in,
    input  wire [3:0] gt_rxn_in,
    output wire [3:0] gt_txp_out,
    output wire [3:0] gt_txn_out,
    input  wire       gt_ref_clk_p,
    input  wire       gt_ref_clk_n
);

    // QSFP A: out of reset, high-power mode, module selected.
    assign qsfp_a_rst    = 1'b1;
    assign qsfp_a_lpmode = 1'b0;
    assign qsfp_a_modsel = 1'b0;

    // ~42 ms power-on reset on the 100 MHz init clock.
    reg [21:0] por_cnt = 22'd0;
    reg        sys_reset = 1'b1;
    always @(posedge clk_h26) begin
        if (por_cnt != 22'h3F_FFFF) begin
            por_cnt   <= por_cnt + 1'b1;
            sys_reset <= 1'b1;
        end else begin
            sys_reset <= 1'b0;
        end
    end

    // 1 Hz performance-monitor tick.
    reg [26:0] tick_cnt = 27'd0;
    reg        pm_tick  = 1'b0;
    always @(posedge clk_h26) begin
        if (tick_cnt == 27'd99_999_999) begin
            tick_cnt <= 27'd0;
            pm_tick  <= 1'b1;
        end else begin
            tick_cnt <= tick_cnt + 1'b1;
            pm_tick  <= 1'b0;
        end
    end

    wire [7:0] status;
    wire       beat_err_toggle;
    wire       fcs_toggle;
    wire       code_toggle;
    wire       ber_toggle;

    cmac_alt0_exdes #(
        .PKT_NUM  (16'd65535),
        .PKT_SIZE (14'd522)
    ) u_link (
        .gt_rxp_in              (gt_rxp_in),
        .gt_rxn_in              (gt_rxn_in),
        .gt_txp_out             (gt_txp_out),
        .gt_txn_out             (gt_txn_out),
        .send_continuous_pkts   (1'b1),
        .lbus_tx_rx_restart_in  (1'b0),
        .tx_done_led            (status[0]),
        .tx_busy_led            (status[1]),
        .rx_gt_locked_led       (status[2]),
        .rx_aligned_led         (status[3]),
        .rx_done_led            (status[4]),
        .rx_data_fail_led       (status[5]),
        .rx_busy_led            (status[6]),
        .stat_reg_compare_out   (status[7]),
        .beat_err_toggle        (beat_err_toggle),
        .fcs_toggle             (fcs_toggle),
        .code_toggle            (code_toggle),
        .ber_toggle             (ber_toggle),
        .sys_reset              (sys_reset),
        .pm_tick                (pm_tick),
        .gt_ref_clk_p           (gt_ref_clk_p),
        .gt_ref_clk_n           (gt_ref_clk_n),
        .init_clk               (clk_h26)
    );

    assign led = status;

    status_uart u_status (
        .clk             (clk_h26),
        .status          (status),
        .beat_err_toggle (beat_err_toggle),
        .fcs_toggle      (fcs_toggle),
        .code_toggle     (code_toggle),
        .ber_toggle      (ber_toggle),
        .uart_tx         (uart_tx)
    );

endmodule
