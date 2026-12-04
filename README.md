# VU065 / XCVU065 工作区

主要工作区：`E:\VUProject`

> 配套仿真分析工作区：`E:\celestial`（CPO→NPO 光互连时延、SI 裕量、FEC 尾延迟评估，独立 git 仓库，Python 3）。

## 当前入口 · FMC NPO 第一阶段

[第一阶段收尾](docs/FMC_NPO_第一阶段收尾.md)汇总 R4 原理图、外置四轨 PCB D0、三维装配预览及验证记录。PCB D0 已可做摆位和叠层评审，正式封装和布线进入下一阶段。

本阶段末另收敛出 [R5 外置四轨交接原理图](docs/FMC_NPO_底座板原理图_R5_设计说明.md)（五页、ERC 0、173 网络）。J1 `SFCM-DP-08-08-01-VT-S` 的 Samtec Rev.10 八排焊盘图与同料号 Altium 库已到，200 个逻辑针与库焊盘一一对应；三维实体只存在于 `docs/CPX DEMO Application ASM.STEP` 装配体内。核对记录见 [J1 资料核对](docs/FMC_NPO_R5_J1_SFCM资料核对.md)。

## 方案基线 · v0.7 单模块光域汇聚

**取消板上 DSP** 的方案，见 [单模块光域汇聚 v0.7](docs/FMC_NPO_单模块光域汇聚_v0.7.md)：
NRZ→PAM4 汇聚改由零售 100G-DR1 QSFP28 模块在光域完成，载板只做 CPX 承载、四轨电源、
USB-I2C 管理与 A1 一对 lane 的 1.85mm 同轴环出。

配套交付物：

| 内容 | 位置 |
|---|---|
| 六页设计图 | [PDF](output/pdf/FMC_NPO_Demo_v0.7_设计图.pdf) |
| 四页评审原理图 | [PDF](output/schematic/FMC_NPO_Demo_v0.7_原理图.pdf) |
| 审核意见 | [v0.7 审核意见](docs/FMC_NPO_单模块光域汇聚_v0.7_审核意见.md) |
| 独立审计与响应 | [审计意见](docs/FMC_NPO_单模块光域汇聚_v0.7_审计意见.md) · [审计响应](docs/FMC_NPO_单模块光域汇聚_v0.7_审计响应.md) |
| 方案对比（给导师） | [v0.7 方案对比](docs/FMC_NPO_单模块光域汇聚_v0.7_方案对比.md) |
| 连接/BOM/预算/参数模板 | [docs/FMC_NPO_Demo_v0.7/](docs/FMC_NPO_Demo_v0.7/README.md) |
| 评审资料包 | `outputs/FMC_NPO_Demo_v0.7_设计资料包.zip` |

能力边界：**53.125 GBaud、单 lane，且该符号率是模块属性（候选），不是算术结论**。
朴素二进制到 PAM4 映射只有 51.5625 GBaud（103.125/2）；53.125 GBaud 来自模块 106.25 Gb/s 光线路模式，
中间是 PCS 与 FEC，须按具体料号与主机模式（CAUI-4 / 100GAUI-4）冻结。106.25 GBaud 需 224G/lane host。
未制板、未上电。

生成方式：

```
python work/npo_demo_v07/build_design_package.py
python work/npo_schematic_v07/build_schematic.py
python work/npo_demo_v07/package_review_v07.py
```

第三条是发布门禁：交叉校验（CSV 反读与公式复算、A1 环出与 200 针表、功率归属、BOM、JSON 开关、
16 项五级门禁、两份 PDF 缺字），全部通过才重建 zip，并把脚本与审计读回证据一并入包。

## 历史：v0.6（FMC + Dove100）

[FPGA 光回环 Demo v0.6](docs/FMC_NPO_FPGA光回环Demo_v0.6.md) 是上一版基线：FMC 子卡 + 板上
Dove100 做 4:1。它的硬阻断是 DSP 无法零售、无固件、无完整手册，已完成的设计数据保留在
[docs/FMC_NPO_Demo_v0.6/](docs/FMC_NPO_Demo_v0.6/README.md)，v0.7 直接复用其 CPX 200/40 针
全量校验结果（逐字节一致，未改动任何针位）。

## 目录

```
E:\VUProject\
  docs\        厂家资料 + 板卡实测记录 + v0.7/v0.6 设计文档与结构化数据
  projects\    厂家原始工程（10 个，保持原样，不直接改）
  work\        工程副本 / 生成脚本（build_design_package / build_schematic / package_review）
  output\      pdf/（设计图）、schematic/（原理图）、pcb/（布局和三维预览）
  outputs\     给老师的资料包 zip
  archive\     VU065.rar 原始压缩包
  logs\        需要长期保留的日志（可选）
```

上板实测结论、引脚纠错和待测项见 `docs\板卡实测记录.md`；板卡监控见 `docs\board_monitor\`。

CPX 针位已全部闭合，见 [CPX 针位最终结论](docs/FMC_NPO_CPX针位最终结论.md)：200 针（8 列 × 25 行，128 信号 + 72 GND，64 差分对）与 40 针（J/K/M/N × 1–10）均有 Table 7/8 依据，并由 `work/npo_cpx/verify_cpx_pinout.py` 全针断言校验通过。注意 Figure 10 是示意图（行号倒置、列标重编），**不得作为坐标源**。

此前的资料梳理与历史草案见 [FMC NPO 设计图与技术规范](docs/FMC_NPO设计图与技术规范.md)。

当前6.4T级OE以用户提供片段为新输入，已确认内容、带宽口径与条件测试边界见 [6.4T规格片段核查与设计边界](docs/FMC_NPO_6.4T规格片段核查与设计边界.md)。VU065不能直连其目标高速接口；既有3.2T参考参数、内部PRBS假设及其他文档的四轨转录均不能替代实际器件证据。

2026-11-17的两张脱敏表格确认最低工作符号率32GBaud；老师要求的28G是FPGA侧28Gb/s NRZ（VU065 GTY只能NRZ），不是28Gb/s PAM4。1路28G NRZ映射为14GBaud PAM4、2路汇聚为28GBaud PAM4，仍低于32GBaud下限；只有4路28G NRZ汇聚成56GBaud PAM4才进入32–112GBaud范围，但需另选/确认支持28G host的4:1转换器。第一版方案的基线及电源/测试问题见 [v0.5审计意见](docs/FMC_NPO_FMC板设计方案_v0.5_审计意见.md)；速率口径见 [更正说明](docs/FMC_NPO_速率口径更正_28G是NRZ.md)。

多路NRZ汇聚为PAM4的商用候选、FMC lane分配及本地Vivado时钟生成结果见 [NRZ汇聚至PAM4可行性评估](docs/FMC_NPO_NRZ汇聚至PAM4可行性评估.md)。8路26.5625Gb/s、156.25MHz参考和128bit接口的IP已生成；具体8:1转换器模式、OE电气匹配和板级高速性能仍未关闭。

同日补充的电源原表已核对四轨；VCC_4P2最大电压在同文件Table2为5.5V、Table9为5.0V。两种容量模型、2%峰峰噪声和温度测点限制见 [OE电源参数一致性核查](docs/FMC_NPO_OE电源参数一致性核查.md)。

用户确认首版Demo必须由FPGA经实际OE完成光回环并检测误码；一条OE通道的四合一候选及数据校验模式见 [FPGA经OE光回环最小Demo方案](docs/FMC_NPO_FPGA经OE光回环最小Demo方案.md)。当前按用户要求仅考虑设计，费用与工期不作为方案取舍依据；四合一与OE的电气及模式兼容性仍需关闭。

OE的Table5/6已补充双向电气参数，包括输入VMA 200–400mVppd、输出300–600mVppd及输出DC电压2.8–3.2V，见 [OE高速电气接口核查](docs/FMC_NPO_OE高速电气接口核查.md)。耦合、终端和转换器匹配仍待核对，不能据此批准直连。

新增Table7及Socket表给出A1高速针位、RSTN/INTN低有效和40针低速/供电分配，见 [OE管理接口与CPX针位核查](docs/FMC_NPO_OE管理接口与CPX针位核查.md)。三条电源新增noise <5mV要求；I²C电压以及若干表间信号缺项仍待核对。

Table3/4已给出TX平均−3.3至+4dBm、RX平均−6.3至+4dBm，见 [OE光回环功率预算](docs/FMC_NPO_OE光回环功率预算.md)。全边界静态总插损0–3dB，本版工程目标1–2dB；106.25Gb/s模式适用性仍未保证，不任意锁定3dB衰减器。

两份OIF-ELSFP-02.0文件哈希相同，标准供光接口/管理框架与实际OE的CW输入要求分开核对，见 [ELSFP标准与OE供光边界](docs/FMC_NPO_ELSFP标准与OE供光边界核查.md)。用户确认现有手册没有额外CW输入参数，此项转厂家匹配，不再请求重发TP2/TP3表。

FMC 子卡架构/接口/电源/时钟/管理草案见 [FMC NPO 子卡设计 v0.3](docs/FMC_NPO_FMC子卡设计_v0.3.md)；锁定 6.4T OE 的 v0.4 见 [FMC NPO 子卡设计 v0.4（6.4T）](docs/FMC_NPO_FMC子卡设计_v0.4_6.4T.md)；第一版 FMC 板设计方案见 [FMC 板设计方案 v0.5](docs/FMC_NPO_FMC板设计方案_v0.5.md)；PhotonicX 6.4T OE 电源表解读见 [6.4T OE 电源表解读](docs/FMC_NPO_OE电源表解读_6.4T.md)；v0.1 审核意见见 [v0.1 审核意见](docs/FMC_NPO_FMC子卡设计_v0.1_审核意见.md)，v0.2 复核意见见 [v0.2 复核意见](docs/FMC_NPO_FMC子卡设计_v0.2_审核意见.md)。

电压、电流、功率预算及带宽瓶颈的定量分析见 [FMC NPO 电源与带宽可行性报告](docs/FMC_NPO电源与带宽可行性报告.md)。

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
| `pcie` | Gen3 x8，256bit AXI；PCIe BAR0 4KiB；AXI S_AXI BAR0 地址范围参数 1MiB；BRAM 配置 64KiB，无 DMA |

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
