# VU065 / XCVU065 工作区

主要工作区：`E:\VUProject`

## 目录

```
E:\VUProject\
  docs\        厂家资料：板卡说明、IO 表、FMC 表、DDR4 XDC、QSFP 说明
  projects\    厂家原始工程（10 个，保持原样，不直接改）
  archive\     VU065.rar 原始压缩包
  work\        工程副本 / 构建输出 / Tcl 脚本（实际编译在这里做）
  logs\        需要长期保留的日志（可选）
```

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
| `uart_loop` | 9600 串口回环；XDC 与 DDR4 引脚冲突，先别烧 |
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
8. `uart_loop` 最后，按实际 UART 引脚改 XDC。

## 已知坑

- **VU065 是 Virtex UltraScale，不是 UltraScale+**。安装器要装 `Virtex UltraScale`。
- **LED 工程 XDC** 写 `CONFIG_VOLTAGE 3.3/CFGBVS VCCO`；板载 MT25QU512 是 1.8V，正式 bit 用 Y2/PCIe 工程的 `1.8/GND`。
- **UART 工程 XDC 不是这块板**：C9/J10/AH22 与 DDR4 的 adr/dq 冲突，且只约束了 clk_p。
- **QSFP A IBERT refclk** 选的是 `MGTREFCLK0_128`（N33/N34，Y7 默认不贴）；实际 156.25M 在 `MGTREFCLK1_128`（L33/L34）。不改可能不 lock。
- **电源侧 DDR4 时钟 p/n**：IO 表 Y5 `p=AN9/n=AN10`，XDC 写 `p=AN10/n=AN9`；calibration 不过再对调。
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
