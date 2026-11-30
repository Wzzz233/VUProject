"""生成 NPO A1 测试底座的四页电气原理图。"""
from collections import Counter
import csv
import importlib.util
from pathlib import Path

import fitz
from reportlab.lib import colors

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'docs' / 'FMC_NPO_Demo_v0.7'
OUT = ROOT / 'output' / 'schematic' / 'NPO底座板_原理图_R0.pdf'

spec = importlib.util.spec_from_file_location(
    'base', ROOT / 'work' / 'npo_schematic' / 'build_schematic.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

W, H = base.W, base.H
NAVY, BLUE, GRAY = base.NAVY, base.BLUE, base.GRAY
WARN = colors.HexColor('#965400')
GRID = colors.HexColor('#C1CDD5')
PALE = colors.HexColor('#F0F4F7')
TEAL = colors.HexColor('#E2F1F0')
WARM = colors.HexColor('#FFF3DF')


def read_table(file):
    with (SOURCE / file).open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


HS_ROWS = read_table('CPX_高速Socket针位_逻辑转录.csv')
LS_ROWS = read_table('CPX_低速与电源Socket针位_逻辑转录.csv')
HS = {row['socket']: row['signal'] for row in HS_ROWS}
LS = {row['socket']: row['signal_as_table'] for row in LS_ROWS}
ACTIVE = {row['CPX_pin']: (row['net'], row['connector'])
          for row in read_table('CPX_A1环出网络表.csv') if row['net'] != 'SHIELD'}
RF = [('A14', 'J5', 'OUT_P'), ('A15', 'J6', 'OUT_N'),
      ('E14', 'J7', 'IN_P'), ('E15', 'J8', 'IN_N')]
MGMT = [('J1', 1, 'I2C_SDA'), ('J2', 3, 'I2C_SCL'),
        ('J5', 5, 'RSTN'), ('J6', 6, 'INTN'),
        ('J7', 7, 'SPI_MISO'), ('J8', 8, 'SPI_MOSI'),
        ('J9', 9, 'SPI_CS'), ('J10', 10, 'SPI_CLK')]
MANAGEMENT_GROUNDS = (2, 4, 11, 12, 13, 14)
# 输入针号，源侧网络，负载端网络，标称，手册电流上限
RAILS = [(1, 'EXT_3P3', 'VCC_3P3', '3.3 V', 5.2),
         (2, 'EXT_4P2', 'VCC_4P2', '4.2 V', 2.7),
         (3, 'EXT_1P2', 'VCC_1P2', '1.2 V', 0.1),
         (4, 'EXT_6', 'VCC_6', '6.0 V', 0.3)]


def validate_inputs():
    assert len(HS_ROWS) == len(HS) == 200
    assert set(HS) == {f'{c}{i}' for c in 'ABCDEFGH' for i in range(1, 26)}
    assert sum(net == 'GND' for net in HS.values()) == 72
    for pin, expected, direction in [
        ('A14', 'HRX_A1P', 'OE_OUTPUT_TO_HOST'),
        ('A15', 'HRX_A1N', 'OE_OUTPUT_TO_HOST'),
        ('E14', 'HTX_A1P', 'OE_INPUT_FROM_HOST'),
        ('E15', 'HTX_A1N', 'OE_INPUT_FROM_HOST'),
    ]:
        assert HS[pin] == ACTIVE[pin][0] == expected
        assert next(row['direction'] for row in HS_ROWS if row['socket'] == pin) == direction
    assert set(ACTIVE) == {pin for pin, _, _ in RF}
    assert len(LS_ROWS) == len(LS) == 40
    assert set(LS) == {f'{c}{i}' for c in 'JKMN' for i in range(1, 11)}
    counts = Counter(LS.values())
    assert [counts[rail] for _, _, rail, _, _ in RAILS] == [8, 3, 1, 2]
    assert counts['GND'] == 12
    assert {pin for pin, net in LS.items() if net == 'NA'} == {'M1', 'M2', 'M9', 'N10'}
    assert {pin for pin, _, _ in MGMT} | {'J3', 'J4'} == {f'J{i}' for i in range(1, 11)}
    assert {header for _, header, _ in MGMT}.union(MANAGEMENT_GROUNDS) == set(range(1, 15))
    for pin, _, net in MGMT:
        assert LS[pin] == ('SPI_MOSO' if net == 'SPI_MISO' else net)


class Schematic(base.Sch):
    def __init__(self):
        super().__init__(OUT)
        self.c.setTitle('NPO 底座板原理图 R0')
        self.c.setSubject('CPX 光引擎 A1 调试底座')

    def rect(self, x, y, w, h, fill=None, stroke=GRID, width=0.7):
        self.c.setStrokeColor(stroke)
        self.c.setLineWidth(width)
        if fill:
            self.c.setFillColor(fill)
        self.c.rect(x, H-y-h, w, h, fill=bool(fill), stroke=1)

    def page_top(self, number, title, subtitle):
        self.page = number
        ident = f'{number:02d}'
        self.c.bookmarkPage(ident)
        self.c.addOutlineEntry(f'{ident} {title}', ident)
        self.txt(42, 46, 'NPO 底座板原理图', 11, BLUE)
        self.txt(42, 79, title, 25)
        self.txt(W-42, 49, f'图幅 {ident} / 04', 11, NAVY, 'r')
        self.txt(W-42, 77, 'R0   评审稿', 11, WARN, 'r')
        self.txt(42, 103, subtitle, 10.5, GRAY)
        self.wire([(42, 119), (W-42, 119)], GRID, 0.8)

    def section(self, x, y, width, title):
        self.txt(x, y, title, 12, NAVY)
        self.wire([(x, y+8), (x+width, y+8)], GRID, 0.7)

    def para(self, x, y, width, text, color=GRAY, size=10, lines=4):
        height = self.note(x, y, width, text, color, size, limit=lines*size*1.6+0.01)
        return y + height

    def end_page(self, sources):
        self.wire([(42, H-53), (W-42, H-53)], GRID, 0.7)
        self.txt(42, H-36, sources, 8.0, GRAY)
        self.txt(42, H-19, '2026-11-26   |   R0   |   仅供评审，暂缓投板与上电', 8.5, WARN)
        self.txt(W-42, H-19, f'NP-CARRIER   {self.page:02d}/04', 8.5, NAVY, 'r')
        self.finish()

    def dot(self, x, y, hollow=False):
        self.c.setStrokeColor(NAVY)
        self.c.setFillColor(colors.white if hollow else NAVY)
        self.c.setLineWidth(0.85)
        self.c.circle(x, H-y, 2.3, stroke=1, fill=1)

    def nc(self, x, y):
        self.wire([(x-3, y-3), (x+3, y+3)], WARN, 0.9)
        self.wire([(x-3, y+3), (x+3, y-3)], WARN, 0.9)

    def gap(self, x, y, left, right, ref, legend):
        self.wire([(left, y), (x-12, y)])
        self.wire([(x+12, y), (right, y)])
        self.dot(x-12, y, True)
        self.dot(x+12, y, True)
        self.wire([(x-9, y), (x+9, y)], WARN, 0.8, [2, 2])
        self.txt(x, y-7, ref, 9, NAVY, 'c')
        self.txt(x, y+11, legend, 8, WARN, 'c')

    def capacitor(self, x, y, left, right, ref, vertical=False):
        if vertical:
            self.wire([(x, left), (x, y-3)])
            self.wire([(x, y+3), (x, right)])
            for offset in (-3, 3):
                self.wire([(x-8, y+offset), (x+8, y+offset)])
            self.txt(x+12, y+2, ref, 9)
        else:
            self.wire([(left, y), (x-3, y)])
            self.wire([(x+3, y), (right, y)])
            for offset in (-3, 3):
                self.wire([(x+offset, y-8), (x+offset, y+8)])
            self.txt(x, y-12, ref, 8.5, NAVY, 'c')


def sheet_interfaces(s):
    s.page_top(1, '接口与装配基准', '单颗 NPO 光引擎   |   项目 v0.7 的 A1 电接口环出   |   外置四轨电源和管理适配器')
    s.section(42, 150, 650, 'STEP 装配局部侧视  /  以 DEMO PCB 安装面为高度基准')
    s.section(726, 150, W-768, '实物接口选型')

    # 从 STEP 装配变换和 B-rep 顶点提取 Z、Y 范围，再投影到正交侧视。
    def x(z):
        return 119 + 16.3*z

    def y(step_y):
        return 445 - 11*(step_y-2.5)

    def body(z0, z1, y0, y1, text, fill=PALE):
        s.rect(x(z0), y(y1), x(z1)-x(z0), y(y0)-y(y1), fill, NAVY)
        s.txt((x(z0)+x(z1))/2, (y(y0)+y(y1))/2+3, text, 8.3, NAVY, 'c')

    body(-1.7, 30.6, 0, 2.5, 'DEMO PCB')
    body(0.02, 27.62, 12.5, 13.5, 'OE 基板', TEAL)
    body(0.02, 27.62, 13.5, 23.5, 'CPX 冷板')
    body(0.04, 16.5, 2.5, 7.2, 'J1  SFCM', TEAL)
    body(0.0, 17.52, 7.2, 12.5, 'SFCF')
    body(21.817, 27.617, 2.5, 7.07, 'J2  SEAF8', TEAL)
    body(21.817, 27.617, 7.07, 12.5, 'SEAM8')
    s.wire([(x(27.62), y(15)), (x(33.5), y(15))], BLUE, 1.2)
    s.wire([(x(33.5)-6, y(15)-3), (x(33.5), y(15)), (x(33.5)-6, y(15)+3)], BLUE, 1.2)
    s.txt(x(33.5), y(15)-9, '光纤出线', 9, BLUE, 'r')
    dimx = 79
    s.wire([(dimx, y(12.5)), (x(0)-4, y(12.5))], GRAY, 0.65)
    s.wire([(dimx, y(2.5)), (x(0)-4, y(2.5))], GRAY, 0.65)
    s.wire([(dimx, y(12.5)), (dimx, y(2.5))], GRAY, 0.65)
    s.txt(dimx-6, (y(12.5)+y(2.5))/2+3, '10.00 mm', 8, GRAY, 'r')
    s.para(42, 489, 650,
           '外廓简图，连接器交叠处简化。STEP 中两个底座安装面同为 Y=2.50 mm，OE 基板下表面为 Y=12.50 mm，基板外廓约 27.60 × 15.50 mm。'
           'Samtec §3 正文写 10 mm，Figure 3 标 10.1 mm，项目 OE Figure 7 记录为 10.10 mm。'
           '实际配对高度与压接公差须用实物和正式配合图复核。', lines=4)

    s.txt(726, 185, 'J1  高速座  /  SFCM 对配 SFCF', 12)
    s.para(726, 198, W-768,
           '200 个逻辑接点。Samtec Figure 4 给出两侧的镜像视图，Figure 6 与 Figure 8 分别定义 R 与 T 的 host 方向。'
           '本板网名与极性采用实际 OE Figure 12 / Table 8 的项目转录。', lines=4)
    s.txt(726, 283, 'J2  低速与供电座  /  4 × 10', 12)
    s.para(726, 296, W-768,
           'Samtec Figure 4 的 DEMO 使用 SEAF8-10-05.0-X-04-X 对配 SEAM8；STEP 亦含 Custom SEAF8-10 与 Custom SEAM8-10。'
           '0.80 mm SEAF8 为候选，实物节距、键位和完整配对料号待确认。', lines=5)
    s.txt(726, 389, '实际 OE 用四轨专用针位', 12, WARN)
    s.para(726, 402, W-768,
           'Samtec Figure 9 的通用针表采用 A–D 和 12 V / 5 V 等网络。实际 OE 采用 J/K/M/N 和 3.3 / 4.2 / 1.2 / 6 V。'
           '两套针表分别核对，载板取实际 OE 信号。禁止将 DEMO 电源针表搭接到本板。', WARN, lines=5)

    s.section(42, 583, W-84, '底座电气接口')
    for i, (ref, title, text) in enumerate([
        ('J1  /  J5–J8', 'A1 高速环出', '四个 1.85 mm 同轴口。P/N 分开，板上另留 OE 输入侧隔直位。详见 02 图幅。'),
        ('J2  /  J4', '低速管理', 'I²C、复位、中断和 SPI 经默认断开的装配位引出。详见 03 图幅。'),
        ('J3  →  J2', '四轨供电', '外置可编程电源负责限流和时序，底座逐轨隔离、测量后接到 OE。详见 04 图幅。'),
    ]):
        x0 = 42+i*369
        s.txt(x0, 621, ref, 10, BLUE)
        s.txt(x0, 645, title, 13)
        s.para(x0, 656, 330, text, lines=3)
    s.para(42, 718, W-84,
           '光纤与 CW 从 OE 原有光口接出。A1 光纤芯序、外置供光条件和 53.125 GBaud 工作点待 OE 方确认。'
           'J1/J2 的正式载板焊盘编号、屏蔽接地焊盘及散热压接要求须以正式图纸和实物闭合。', WARN, lines=3)
    s.end_page('依据  Samtec CPX r2.1.2 §§2–5 ｜ CPX DEMO Application ASM.STEP 装配树与 B-rep ｜ 项目 OE Figure 7 / 12 与 Table 8 转录')


def sheet_rf(s):
    s.page_top(2, 'J1 高速座与 A1 同轴电路', 'SFCM 载板侧  |  A1 收发各一对  |  四个独立 50 Ω 同轴端口')
    s.section(42, 150, 466, 'A1 接线')
    s.section(540, 150, W-582, 'J1 逻辑针位与本板连接')
    s.rect(49, 188, 120, 285, PALE, NAVY)
    s.txt(109, 180, 'J1A  SFCM', 11, NAVY, 'c')
    for i, (pin, jack, port) in enumerate(RF):
        y = (222, 279, 357, 414)[i]
        net = HS[pin]
        s.txt(157, y+3, net, 9, NAVY, 'r')
        s.txt(175, y-7, pin, 8.5, BLUE)
        s.txt(446, y-13, f'{jack}  {port}', 9, NAVY, 'c')
        if i < 2:
            s.wire([(169, y), (446, y)])
        else:
            s.capacitor(303, y, 169, 446, f'C{i-1}  DNP / TBD')
            s.txt(351, y+12, f'RF_{port}', 8, BLUE, 'c')
        s.c.setStrokeColor(NAVY)
        s.c.setLineWidth(0.9)
        s.c.circle(446, H-y, 6, fill=0, stroke=1)
        s.dot(446, y)
        s.gnd(446, y+6)
    s.txt(156, 454, '屏蔽焊尾*', 8, NAVY, 'r')
    s.wire([(169, 451), (235, 451)])
    s.gnd(235, 451, 'GND')
    s.para(42, 487, 466, '* 按正式 SFCM 焊盘图识别独立屏蔽焊尾并接 GND。矩阵的 72 个 GND 均接板地。', lines=2)
    s.para(42, 534, 466,
           'J5–J8 候选 Samtec 185-J-P-EP-ST-EL-01。外壳接 GND，中心针为信号。PCB launch 与仪表端接以各自参考面校验。', lines=3)
    s.para(42, 592, 466,
           'J5/J6 带 OE 输出直流，原表为 2.8–3.2 V。先校验仪表端口可承受直流或使用合格的隔直附件。'
           '回环时 P 接 P、N 接 N，隔直安排在 OE 输入侧，每支仅保留一次并计入线缆或仪表的隔直。', lines=4)
    s.para(42, 669, 466,
           'C1/C2 默认不装。确认 OE 内部偏置、隔直位置及电容型号后成对装配。差分幅度、衰减和夹具损耗在 OE 参考面复核。', WARN, lines=3)

    # 用逻辑坐标索引全阵列，P/N 及网名均来自项目 OE 表。
    mx, my, cw, rh, hh = 540, 183, 72, 19, 17
    for i, col in enumerate('ABCDEFGH'):
        s.txt(mx+26+(i+0.5)*cw, my+12, col, 9, BLUE, 'c')
    for idx, row in enumerate(range(1, 26)):
        y = my+hh+idx*rh
        s.txt(mx+20, y+13, str(row), 8, GRAY, 'r')
        for i, col in enumerate('ABCDEFGH'):
            pin = f'{col}{row}'
            net = HS[pin]
            x = mx+26+i*cw
            fill = TEAL if pin in ACTIVE else (PALE if net == 'GND' else colors.white)
            s.rect(x, y, cw, rh, fill, GRID, 0.42)
            s.txt(x+cw/2, y+12.3, net, 8.4, NAVY if pin in ACTIVE else GRAY, 'c')
    s.para(540, 687, W-582,
           '浅绿色 4 针接 A1 电路。GND 共 72 针全部接板地。其余 124 信号针在本版均 NC，表内保留原模块网名。'
           '矩阵按逻辑坐标排列。载板焊盘的方向与 Pin 1 以正式 SFCM 图和实物复核。', lines=3)
    s.para(42, 737, W-84,
           'Samtec -T 的 A14=3RX0p、E14=3TX6p，方向与本 OE 一致。-R 在相同坐标处方向相反。A1 是实际 OE 的通道名称，载板按本图四针接线。', WARN, lines=2)
    s.end_page('依据  OE Figure 12 / Table 8 高速逻辑转录与 v0.7 A1 环出表 ｜ Samtec CPX r2.1.2 Figures 4 / 6 / 8 ｜ Samtec 185 系列')


def sheet_management(s):
    s.page_top(3, 'J2 低速座与管理电路', '按实际 OE 的 J/K/M/N 逻辑针号画出全部 40 针   |   J2A–D 为同一个物理连接器')
    s.section(42, 150, 672, 'J2A 控制针与 J4 外置管理接口')
    s.section(731, 150, W-773, 'J2B–D 电源针与地')
    left = 188
    s.rect(47, 187, left-47, 434, PALE, NAVY)
    s.txt(117, 179, 'J2A  SEAF8 候选', 10, NAVY, 'c')
    s.rect(541, 187, 133, 434, PALE, NAVY)
    s.txt(607, 179, 'J4  HTST-107-01-L-D', 9.5, NAVY, 'c')
    for i, (pin, header, signal) in enumerate(MGMT, 1):
        y = 214 + (i-1)*32
        s.txt(left-8, y+3.2, LS[pin], 9, NAVY, 'r')
        s.txt(left+8, y-6.5, pin, 8.5, BLUE)
        s.txt(541-7, y-6.5, str(header), 8.5, BLUE, 'r')
        s.txt(550, y+3.2, f'HOST_{signal}', 8.4)
        s.gap(365, y, left, 541, f'R{i+10}', '0 Ω / DNP')
        oe_net = f'OE_{signal}'
        s.txt(232, y-6, oe_net, 8.2, GRAY)
    for i, pin in enumerate(('J3', 'J4')):
        y = 484+i*32
        s.txt(left-8, y+3, LS[pin], 9, NAVY, 'r')
        s.txt(left+8, y-6, pin, 8.5, BLUE)
        s.wire([(left, y), (241, y)])
        s.nc(241, y)
        s.txt(256, y+3, 'NC', 8.5, WARN)
    for i, pin in enumerate(MANAGEMENT_GROUNDS):
        y = 470+i*24
        s.wire([(674, y), (701, y)])
        s.txt(669, y+2.8, 'GND', 8.5, NAVY, 'r')
        s.txt(679, y-5, str(pin), 8, BLUE)
        if i:
            s.wire([(701, y-24), (701, y)])
            s.dot(701, y)
    s.gnd(701, 590)
    s.para(42, 640, 672,
           'R11–R18 默认不装。外置适配器负责所需电平转换、I²C 上拉与 RSTN/INTN 电气匹配。'
           '确认电平、地址、SCL 速率、SPI_CS 定义、INTN 输出级与复位释放条件后，同步配置适配器和装配位。'
           'OE 断电期间，适配器输出保持高阻以避免反向供电。J2.J7 原表 SPI_MOSO 对应 SPI_MISO。', lines=4)
    s.para(42, 714, 672,
           'Ccin/Ccout 按可选接口 NC。J4 仅提供信号与 GND。I²C_SDA 双向，INTN 与 SPI_MISO 由 OE 输出；'
           'I²C_SCL、RSTN、SPI_MOSI、SPI_CLK 送入 OE。', lines=3)

    for col_i, col in enumerate('KMN'):
        x = 731+col_i*139
        s.txt(x+35, 179, f'J2{"BCD"[col_i]}  {col} 列', 9.7, NAVY, 'c')
        s.rect(x, 187, 53, 342, PALE, NAVY)
        for row in range(1, 11):
            y = 204+32*row-16
            pin = f'{col}{row}'
            net = LS[pin]
            s.txt(x+43, y+3, pin, 9, NAVY, 'r')
            if net == 'NA':
                s.wire([(x+53, y), (x+76, y)])
                s.nc(x+76, y)
                s.txt(x+83, y+3, 'NA / NC', 8.1, WARN)
            else:
                s.wire([(x+53, y), (x+127, y)])
                s.txt(x+59, y-6, net, 8.0, BLUE)
    s.para(731, 551, W-773,
           'VCC_3P3 ×8、VCC_4P2 ×3、VCC_1P2 ×1、VCC_6 ×2 逐针并到对应电源网络，详见 04。GND ×12 全接板地。', lines=3)
    s.para(731, 615, W-773,
           'M1/M2/M9/N10 在项目针表中均为 NA，本板保留 NC。LPMODE 与两路反馈的数量已对账，具体对应关系未确认。', WARN, lines=4)
    s.para(731, 683, W-773,
           'J/K/M/N 坐标按实际 OE 引脚表。J2 载板焊盘号与逻辑针号的逐针对应待实物和正式配合图确认。', WARN, lines=4)
    s.end_page('依据  OE Table 7 信号定义、Figure 12 / Table 8 低速逻辑转录 ｜ Samtec CPX r2.1.2 Figure 9 仅用于对照')


def sheet_power(s):
    s.page_top(4, '外置四轨电源输入', 'J3 专用电源线束  |  四路独立可编程、同参考地  |  OE 默认断电')
    s.section(42, 150, 755, '输入、隔离位和模块端测试点')
    s.section(830, 150, W-872, '电源输入条件')
    s.rect(49, 184, 143, 457, PALE, NAVY)
    s.txt(120, 176, 'J3  Molex 39281083', 10, NAVY, 'c')
    s.txt(120, 642-8, 'Mini-Fit Jr.  8 针', 8.5, GRAY, 'c')
    for i, (pin, raw, rail, nominal, amps) in enumerate(RAILS, 1):
        y = 212 + (i-1)*92
        s.txt(183, y+3, nominal, 9.5, NAVY, 'r')
        s.txt(198, y-7, str(pin), 8.5, BLUE)
        s.gap(351, y, 192, 779, f'LK{i}', '高电流装配位 / DNP')
        s.txt(231, y-7, raw, 9, BLUE)
        s.txt(763, y-8, rail, 10, BLUE, 'r')
        s.txt(784, y+3, '03', 8.5, GRAY)
        s.wire([(528, y), (528, y-19)])
        s.dot(528, y)
        s.dot(528, y-19, True)
        s.txt(528, y-27, f'TP{i}', 8.5, NAVY, 'c')
        s.dot(616, y)
        s.capacitor(616, y+19, y, y+34, f'C{i+2}  DNP / TBD', True)
        s.gnd(616, y+34)
    for i in range(4):
        y = 538+i*24
        s.txt(183, y+3, 'GND', 9, NAVY, 'r')
        s.txt(198, y-6, str(i+5), 8.5, BLUE)
        s.wire([(192, y), (282, y)])
        if i:
            s.wire([(282, y-24), (282, y)])
            s.dot(282, y)
    s.wire([(282, 610), (462, 610)])
    s.dot(282, 610)
    s.dot(462, 610, True)
    s.txt(462, 598, 'TP5  GND', 9, NAVY, 'c')
    s.gnd(282, 610, 'GND')
    s.para(42, 661, 755,
           'LK1–LK4 默认断开。闭合件按分轨电流、压降和温升选型。TP1–TP4 与 TP5 用于核对 OE 端电压和纹波；'
           'C3–C6 为各轨预留去耦位，须按模块与电源环路确认容值。线束按 J3 的 1/5、2/6、3/7、4/8 成对接各轨和回流，四路回流在板上共地。', lines=4)
    s.para(42, 731, 755,
           '底座线束采用本图针序。上电前逐针比对线束两端，检查开路和短路，确认插头方向和供电模式。', WARN, lines=2)

    x0 = 830
    limits = ('3.135–3.465', '3.9–5.0*', '1.08–1.32', '4.0–7.0')
    headings = [('标称', 866), ('Imax', 932), ('范围 / V', 1010), ('每接点 / A', 1103)]
    for label, x in headings:
        s.txt(x, 188, label, 9.1, BLUE, 'c')
    for i, (_, _, rail, nominal, amps) in enumerate(RAILS):
        y = 205+i*30
        s.rect(x0, y-6, W-872, 30, PALE if i%2==0 else colors.white)
        count = sum(net == rail for net in LS.values())
        values = (nominal, f'{amps:.1f} A', limits[i], f'{amps/count:.2f} ({count} 针)')
        for (_, x), value in zip(headings, values):
            s.txt(x, y+13, value, 9, NAVY, 'c')
    s.para(x0, 331, W-872,
           '* 4.2 V 轨的上限在 Table 9 为 5.0 V、Table 2 为 5.5 V。此处列两表共有区间，最终限值待厂家确认。', WARN)
    s.para(x0, 397, W-872,
           'Samtec CPX §5.3 给出约 0.9 A/针 @ 70 °C。4.2 V 轨均分已达 0.90 A/针，须用确切配对件核对多针不均流和温升。', WARN)
    s.para(x0, 464, W-872,
           '四轨按模块级最大电流核算，标称合计容量 30.42 W。限流值须结合实际浪涌、线束和接点降额设定。', lines=4)
    s.section(x0, 544, W-872, '上电放行')
    s.para(x0, 562, W-872,
           '外置电源执行逐轨限流、上/下电顺序和异常关断。OE 的时序、斜率、纹波、复位释放条件须确认后编程。'
           '外置控制器在确认四轨状态前维持经验证的复位状态。资料未齐时保持 LK1–LK4 断开。', WARN, lines=6)
    s.para(x0, 680, W-872,
           '3.3/4.2/6 V 的手册记录为噪声 <5 mV，测法待确认；1.2 V 的噪声限值待补。', lines=4)
    s.end_page('依据  项目 OE Table 2 / 7 / 9 电源转录 ｜ Samtec CPX r2.1.2 §5.3 ｜ Molex 39281083 产品图')


def main():
    validate_inputs()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sch = Schematic()
    for draw in (sheet_interfaces, sheet_rf, sheet_management, sheet_power):
        draw(sch)
    sch.c.save()

    with fitz.open(OUT) as document:
        assert len(document) == 4
        strings = [page.get_text() for page in document]
        assert not any('\ufffd' in text or '\x00' in text for text in strings)
        assert all(needle in strings[1] for needle in ('A14','A15','E14','E15', *[net for net, _ in ACTIVE.values()]))
        assert all(pin in strings[2] for pin in LS)
        assert all(rail in strings[2] and rail in strings[3] for _, _, rail, _, _ in RAILS)
        assert all('暂缓投板与上电' in text for text in strings)
    print(OUT)


if __name__ == '__main__':
    main()
