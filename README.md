# VU065 / XCVU065 工作区

主要工作区：`E:\VUProject`

## 目录

```
E:\VUProject\
  docs\        厂家资料 + 板卡实测记录 + board_monitor 参考设计
  projects\    厂家原始工程（10 个，保持原样，不直接改）
  archive\     VU065.rar 原始压缩包
  work\        工程副本 / 构建输出 / Tcl 脚本（实际编译在这里做）
  logs\        需要长期保留的日志（可选）
```

上板实测结论、引脚纠错和待测项见 `docs\板卡实测记录.md`；板卡监控（频率计/QSFP I2C/串口帧）见 `docs\board_monitor\`。

## 环境

```
Vivado:  C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat
Vitis:   C:\AMDDesignTools\2026.1\Vitis\bin\vitis.bat
Part:    xcvu065-ffvc1517-2-i
器件族:  Virtex UltraScale（不是 UltraScale+）
License: Vivado GOLD，Permanent
```

## 工程列表

| 目录 | 作用 |
|---|---|
| `Y20_TCXO100M_LED` | 100M TCXO 单端时钟 LED 流水，最简上板验证 |
| `Y2_100MLVDS_run_led` | Y2 100M LVDS（J11/H11）LED |
| `Y8_100MLVDS_run_led` | Y8 LVDS（F10/E10，IO 表未列，先核对） |
| `SMA_test/key_test` | 按键 H24 控制 SMA AL23/AK23 |
| `uart_loop` | 9600 8N1 串口回环；FPGA 串口在 FT4232 通道 B = **COM12**，已上板验证 |
| `DDR4_QSFP_siade` | QSFP 侧 DDR4，64bit/8GB，2400，M9/M10 状态 |
| `DDR4_POWER_side` | 电源侧 DDR4，64bit/8GB，2400 |
| `100G_QSFPA_IBERT` | QSFP A，4×25G，bank128；refclk 需核对 |
| `40G_QSFPB_IBERT` | QSFP B，4×10G，bank228 |
| `pcie` | Gen3 x8，256bit AXI，BAR0 1MB BRAM，无 DMA |

## 推荐顺序

1. `Y20_TCXO100M_LED`：出 bit，下载，看 LED。
2. `SMA_test`：按键，测 AL23/AK23。
3. `Y2_100MLVDS_run_led`：确认 100M LVDS 和 DDR4 侧时钟。
4. 两侧 DDR4：看 M9 `init_calib_complete`，M10 `data_compare_error`。
5. `40G_QSFPB_IBERT`：40G 模块/回环，PRBS31，逐 lane reset。
6. `100G_QSFPA_IBERT`：先解决 refclk 选择。
7. `pcie`：`lspci -vv` 看 8GT/s x8，BAR 读写。
8. `uart_loop`：已可用，COM12 @9600 8N1 回环。

## 已知坑

- **VU065 是 Virtex UltraScale，不是 UltraScale+**。安装器要装 `Virtex UltraScale`。
- **LED 工程 XDC** 写 `CONFIG_VOLTAGE 3.3/CFGBVS VCCO`；板载 MT25QU512 是 1.8V，正式 bit 用 Y2/PCIe 工程的 `1.8/GND`。
- **UART 约束有两套，别用错**：工程实际使用 `fpga_prj.srcs/constrs_1/new/uart_top.xdc`（TX=D25、RX=D26、时钟 J11、LVCMOS12），已上板验证；`uisrc/04_pin/uart_top.xdc`（C8/C9/J10/AH22、LVCMOS18）是米联客旧板文件，C9/J10 在本板是 DDR4 `adr[0]/adr[4]`，勿用。活动 XDC 只约束了 clk_p。
- **USB 串口编号**：FT4232H 枚举出通道 C=COM11、通道 B=COM12。厂家 doc 说“编号小的接 FPGA”，实测相反：COM11 无回显，**COM12 才是 FPGA**，以实测为准。
- **H26 是 100M TCXO（实测 100,000,010 Hz）**：bank 45 与 UART 同域（1.2V），按 `LVCMOS12` 约束；Y20/key_test 里的 `LVCMOS18` 是错的。FMC 表把 `H26` 标成 `HB06_P_CC` 也不对。
- **Y8（F10/E10）实测 0 Hz**：没有时钟输出，别当 100M 用。Y5（AN9/AN10）实测 100M。
- **QSFP I2C**：不插模块时 A/B 的 SDA/SCL 空闲都为低（上拉未生效或被电平转换器拉低），EEPROM 要插模块后再验；ModPrsL 不插时为 1。
- **按键 H24**：板上找不到物理按键，未验证；读数为 1。
- **QSFP A IBERT refclk** 选的是 `MGTREFCLK0_128`（N33/N34，Y7 默认不贴）；实际 156.25M 在 `MGTREFCLK1_128`（L33/L34）。不改可能不 lock。
- **电源侧 DDR4 时钟 p/n**：IO 表写的 Y5 `p=AN9/n=AN10` 是反的。器件里 `AN9=IO_L11N`、`AN10=IO_L11P`，Vivado 会拒绝把 P 端放在 AN9。按 DDR4 XDC 的 `p=AN10/n=AN9` 约束。
- **多个工程只约束差分 P 端**：PCIe `sys_clk_n`(W6)、IBERT `gty_sysclkn_i`(H11)、UART clk_n 需补齐。
- **QSFP 测试**：默认只贴 156.25M，125M 没贴；60G 数据要 100G 模块；PRBS31；改 PRBS 后每 lane reset。
- **供电/散热**：12V 2.54 座最多 3A；满载用 PCIe 金手指；保证机箱风道。
- **路径**：不要在 OneDrive/中文路径下编译；在 `E:\VUProject\work` 的副本里做。

## 构建方式

把要改的工程从 `projects\` 复制到 `work\`，再跑：

```bat
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch ^
  -source E:\VUProject\work\build.tcl ^
  -log E:\VUProject\work\build.log
```

Tcl 模板和 ILA/VIO/program 脚本见 omp skill：

```
skill://vivado-tcl-debug
```
