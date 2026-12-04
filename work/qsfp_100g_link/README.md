# QSFP A 100G 光链路测试（r1）

两块相同的 XCVU065 加速卡，各插一只 `QSFP28-100G-DR1`（1310 nm，单模，500 m，
模块内部做 CAUI-4 ↔ 单波 PAM4 及 KP4 FEC）。两块板都跑同一个 bitstream，A 口对 A 口
用单模双工 LC 跳线对接（TX↔RX 交叉），做 100GBASE-DR 双向链路测试。

## 设计

|项|值|依据|
|---|---|---|
|FPGA|`xcvu065-ffvc1517-2-i`|板卡|
|CMAC|`cmac` v2.6，`CMAC_SITE_X0Y1`|`work/audit_v07/cmac_alt0`|
|GTY|`X0Y16..X0Y19`（bank 128）|`docs/FMC_NPO_DR1下单前接口核对.md`|
|线速|25.78125 Gb/s × 4（CAUI-4）|模块规格|
|参考时钟|156.25 MHz，`MGTREFCLK1_128`（L33/L34）|板卡实测|
|QPLL|QPLL0，分数分频，VCO 12.890625 GHz|UG578 / 审计|
|Host FEC|关（`INCLUDE_RS_FEC=0`）|模块内部 KP4 FEC|
|用户接口|AXI-Stream 512 bit，`gt_txusrclk2`|CMAC 例程|

RTL 直接复用 CMAC v2.6 的 example design（`cmac_alt0_exdes` + `cmac_alt0_pkt_gen_mon`）：
它自带 GT 复位、AXI-Lite 初始化、RX 对齐后使能 TX、连续发包和收包检查。
`link_top.v` 只补电源复位、QSFP A 控制电平（ResetL=1、LPMode=0、ModSelL=0）和 UART 状态帧。
状态位同时驱动 8 个 LED。

## 构建 / 烧录 / 采集

```bat
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source work\qsfp_100g_link\build.tcl
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source work\qsfp_100g_link\program_both.tcl
python work\qsfp_100g_link\capture_link.py COM12 COM21 --seconds 10
python work\qsfp_100g_link\soak_link.py COM12 COM21 --seconds 30
```

`program_both.tcl` 依次烧 `DebugChannelA` 和 `DebugBoard2A`，两个目标必须是
`xcvu065`。串口为 FT4232H 通道 B：第一块 COM12，第二块 COM21。

## UART 状态帧

15 字节，9600 8N1，每 200 ms 一帧：

```
A5 5A 4C 31 | status | err | fcs | code | ber | heartbeat[31:0] | 5A A5
```

|bit|含义|
|---|---|
|0|`tx_done`（例程发完 PKT_NUM 包）|
|1|`tx_busy`|
|2|`rx_gt_locked`（GT/QPLL 锁定）|
|3|`rx_aligned`（CMAC RX PCS 对齐，链路建立的硬判据）|
|4|`rx_done`（收到 PKT_NUM 包）|
|5|`rx_data_fail`（例程收包内容比较失败）|
|6|`rx_busy`|
|7|`stat_reg_compare`（例程统计寄存器比较）|

|字节|含义|
|---|---|
|`err`|相位无关 beat 检查器报错事件（8 bit 回绕）；按帧锁相、跳过单 beat pause 帧、用 `tkeep` 最低有效位取参考字节|
|`fcs`|CMAC `stat_rx_bad_fcs` 每 lane 脉冲计数，**帧 FCS 错误**，链路完整性的主判据|
|`code`|CMAC `stat_rx_bad_code` 每 lane 脉冲计数，PCS 64b/66b 坏码|
|`ber`|CMAC `stat_rx_hi_ber` 上升沿计数|

判读顺序：`rx_gt_locked` → `rx_aligned` → `fcs=0`。
`rx_data_fail` 和 `err` 需要谨慎：例程的收包检查器按“包内常量、包间 +1”检查，
两块板的 AXI 状态机可能让 payload 序列重置/不同步，即使链路无误也可能置位；
不能单独作为帧误码判据。帧完整性以 CMAC 自带 `fcs=0` 为准。

## 实测结果（2026-11-24）

两块板同时运行 `link_top.bit`，A 口单模双工 LC 对接，30 s soak：

|板|串口|`rx_gt_locked`|`rx_aligned`|`err`|`fcs`|`code`|
|---|---|---|---|---|---|---|
|第一块|COM12|全程 1|全程 1|约 658 次/s|0|0|
|第二块|COM21|全程 1|全程 1|0|0|约 946 次/s|

- 双向 CMAC 帧 FCS 均为 0，100G 光链路已承载以太网帧。
- 第一块 `err`/`rx_data_fail` 按现有证据判断为例程发包图案/状态机相位问题，不是 FCS 误码。
- 第二块 `code` 未造成 FCS 错误，属于待收尾的 PCS 观察项；完全干净的物理层签字未完成。

## 物理连接

- 模块是 1310 nm 单模 DR1，必须用 **单模** 双工 LC 跳线（OS1/OS2），不能用多模。
- 两块板 A 口对 A 口：标准双工跳线内部已交叉（A1–B2、A2–B1），直接插即可。
- 插拔前断电或至少确认模块已断电；插好后 `ModPrsL` 应为低。

## 已知问题

第二块板 `DebugBoard2A` 的 QSFP A 管理 I²C 仍回 NACK（r4 实测，`FLAGS=0x13`）。
本设计不读 I²C，所以 NACK 不影响高速链路 bring-up；但若 `rx_aligned` 一直为 0，
需要先确认第二块模块是否被 `ResetL`/电源/笼位接触保持在复位或低功耗。
