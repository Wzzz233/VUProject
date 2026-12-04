# board_monitor 参考设计

一次性扫描板卡上可数字读取的外设：H26 / F10·E10 / AN9·AN10 三路时钟频率、QSFP A/B 的 ModPrsL 与 A0h EEPROM、按键 H24、LED 心跳；结果从 **COM12（9600 8N1）** 以固定二进制帧输出。

背景与实测结论见 `docs/板卡实测记录.md`。

## 文件

```
rtl/board_monitor.v      顶层：时钟/频率计/帧发送/I2C 例化
rtl/gray_counter.v       被测时钟域 Gray 计数器
rtl/i2c_eeprom_reader.v  100 kHz 位操作 I2C，读 256 字节
rtl/uart_tx.v            9600 8N1 发送
monitor.xdc              引脚与时钟约束
build.tcl                Vivado 批量构建
program.tcl              JTAG 烧录（-tclargs 传 bit 路径）
capture.py               串口采集/解码
```

## 帧格式（533 字节，大端）

```
A5 5A 4D 31 | u32 H26 | u32 Y8 | u32 Y5 | u8 BTN | u8 FLAGS | u8 IDLE
| 256B A0h(A) | 256B A0h(B) | 5A A5
```

- `FLAGS`：bit0=A 在位，bit1=A NACK，bit2=B 在位，bit3=B NACK。
- `IDLE`：bit0=A SDA，bit1=A SCL，bit2=B SDA，bit3=B SCL（I2C 启动前的空闲电平）。
- 频率单位为 Hz，闸门 1 s（基准 J11/H11 100M）。

## 构建

需要 Vivado 2026.1，器件 `xcvu065-ffvc1517-2-i`。

```bat
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch -source build.tcl
```

工程生成在 `prj/`，bit 在 `prj\mon.runs\impl_1\board_monitor.bit`。

## 烧录

先起 hw_server（或让 Vivado 自行连接），然后：

```bat
C:\AMDDesignTools\2026.1\Vivado\bin\vivado.bat -mode batch ^
  -source program.tcl -tclargs <board_monitor.bit 的绝对路径>
```

## 采集

```bat
python capture.py COM12
```

脚本采集 12 秒，取最后一帧，打印频率、按键、flags、空闲电平和 QSFP 的 SFF-8636 字段（厂商/型号/序列号/日期）。

另外会打印 `Options[195]` 的 bit0 —— 按 SFF-8636，这一位是“本模块是否实现 page 20h/21h”的唯一声明。
`0` 表示该料号没有 PAM4 扩展监测页，也就**没有 pre-FEC BER 遥测**；`1` 才值得继续分页读 20h。
这是插上模块后 5 分钟内就该看的一行。

## 注意

- 串口输出是**二进制帧**，串口助手会显示乱码，正常。
- QSFP EEPROM **只在 FPGA 配置后读一次**；热插拔模块后需重烧 bit 才能重新读取。
- 不插模块时 QSFP 的 SDA/SCL 空闲可能为低，此时“ACK + 全 0”是假响应，不能作为模块识别结果。
- 频率计必须在被测时钟域计数；用 100M 采样 100M 会混叠（第一版踩过）。
