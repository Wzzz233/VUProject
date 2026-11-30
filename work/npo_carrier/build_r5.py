"""从 R3 符号与页框生成独立的 R5 外置四轨原理图。"""
from contextlib import contextmanager
from dataclasses import replace
import json
from pathlib import Path
from shutil import copyfile

import build_kicad as r3
from build_kicad import Definition, RAILS, connector, effects, p_at, prop, q, xy

PROJECT = 'NPO_Carrier_R5'
OUT = r3.OUT.with_name(PROJECT)
LIB = r3.LIB
PRETTY = f'{LIB}.pretty'
RUNTIME_FOOTPRINTS = Path(__file__).parent/'kicad-runtime/share/kicad/footprints'
ESD_FOOTPRINT = 'TI_DQA0010A'
ESD_DATASHEET = 'https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf'
COAX = '185-J-P-EP-ST-EL-01'
PENDING = 'TBD_PENDING_DRAWING'
MGMT = tuple((pin, h, 'I2C_CS_OR_SPI_CS' if pin == 'J9' else name)
             for pin, h, name in r3.MGMT)
HOST = dict((h, 'HOST_' + name) for _, h, name in MGMT)
HOST[13] = 'HOST_VIO_EXT'
J4_GNDS = (2, 4, 11, 12, 14)
NA = ('M1', 'M2', 'M9', 'N10')
ESD_GROUPS = ((1, 3, 5, 6), (7, 8, 9, 10))
ESD_CHANNELS = (1, 2, 4, 5)
ESD_GROUND = (3, 8)
ESD_NC = (6, 7, 9, 10)
J1_SPEC = 'OE Fig. 12 定义逻辑针号。Samtec Rev.10 八排原型图已到，量产封装与实配由 [OID-5] 签核。'
OEM = 'PhotonicX 苏州  联系人另附'
SAMTEC = 'Samtec 联系人另附 / 实物核对'
STANDARD_FOOTPRINTS = {
    'Capacitor_SMD': ('C_0201_0603Metric','C_1206_3216Metric'),
    'Connector_IDC': ('IDC-Header_2x07_P2.54mm_Vertical',),
    'Connector_Molex': ('Molex_Mini-Fit_Jr_5566-08A_2x04_P4.20mm_Vertical',),
    'Resistor_SMD': ('R_0603_1608Metric',),
    'TestPoint': ('TestPoint_Pad_D1.5mm',),
}


def definitions():
    defs = r3.source_definitions()
    for symbol, drawing in (
        ('SFCM_OE_200', r3.SFCM_MPN), ('SEAF_OE_40', r3.SEAF8_MPN), ('Coax_185_EL', COAX),
    ):
        defs[symbol] = replace(defs[symbol], footprint=f'{PENDING}:{drawing}')
    ls = defs['SEAF_OE_40']
    defs['SEAF_OE_40'] = replace(ls, units=(ls.units[0],*(
        connector([(pin,net,'power_in' if net.startswith('VCC_') else 'passive')
                   for pin,net in r3.LS.items() if pin.startswith(column)],
                  side='right',width=22.86,pitch=3.81) for column in 'KMN')))
    defs['HTST_107_01_L_D'] = replace(
        defs['HTST_107_01_L_D'],
        units=(connector([(pin, HOST.get(pin, 'GND')) for pin in range(1, 15)],
                         side='left', width=33.02, pitch=7.62),),
        description='J4.13 为独立可选外部参考电压输入，J4.14 为参考地。')
    defs['AC_Coupling_RF'] = replace(
        defs['AC_Coupling_RF'], mpn='TBD_MPN', manufacturer='TBD',
        description='宽带 RF 隔直候选，需冻结器件、落板焊盘与 S 参数。')
    defs['Power_Bypass'] = replace(defs['Power_Bypass'], footprint='Capacitor_SMD:C_1206_3216Metric')
    defs['Optional_Bias'] = replace(
        defs['Optional_Bias'], mpn='TBD_MPN', manufacturer='TBD',
        description='按电平、输出级、允许偏置和上升时间选择。')
    defs['TestPoint'] = replace(
        defs['TestPoint'], footprint='TestPoint:TestPoint_Pad_D1.5mm',
        mpn='N/A_PCB_FEATURE', manufacturer='PCB',
        description='PCB 裸铜测试焊盘，开阻焊并留探针空间，无贴装料。', datasheet='')
    defs['ESD_TPD4E05U06'] = Definition(
        'ESD_TPD4E05U06', 'U',
        (connector([(pin, 'GND' if pin in ESD_GROUND else 'NC' if pin in ESD_NC else f'IO{pin}',
                     'no_connect' if pin in ESD_NC else 'passive')
                    for pin in range(1, 11)], side='right', width=12.7, pitch=3.81),),
        footprint=f'{LIB}:{ESD_FOOTPRINT}', datasheet=ESD_DATASHEET,
        description='TI 四路对地 ESD 阵列，DQA-10，0.5 pF 典型，VRWM 5.5 V。',
        manufacturer='Texas Instruments', mpn='TPD4E05U06DQAR')
    return defs


@contextmanager
def r5_context():
    changes = dict(PROJECT=PROJECT, OUT=OUT, REVISION='R5', DATE='2026-11-30',
                   ROOT_UUID=r3.uid(PROJECT, 'sheet'), DEFS=definitions(), Sheet=Sheet)
    saved = {key: getattr(r3, key) for key in changes}
    vars(r3).update(changes)
    try:
        yield
    finally:
        vars(r3).update(saved)


class Sheet(r3.Sheet):
    def note(self, text, x, y, *, size=1.52, red=False):
        if not red:
            super().note(text, x, y, size=size)
            return
        font = f'(effects (font (size {size} {size}) (bold yes) (color 155 28 27 1)) (justify left top))'
        self.records.append(f'(text {q(text)} {p_at((x,y))} {font} (uuid {self.id("note")}))')

    def box(self, x, y, right, bottom):
        self.records.append(
            f'(rectangle (start {xy(x,y)}) (end {xy(right,bottom)})'
            f' (stroke (width 0.254) (type solid)) (fill (type none)) (uuid {self.id("box")}))')

    def part(self, ref, variant, point, *, oid='', **kwargs):
        if ref=='J1':
            kwargs['spec'] = J1_SPEC
        pins = super().part(ref, variant, point, **kwargs)
        fp = r3.DEFS[variant].footprint
        if fp.startswith(f'{PENDING}:'):
            oid = oid or 'OID-5'
        if oid or fp.startswith(f'{PENDING}:'):
            fields = [prop('OID', oid, point, hide=True)] if oid else []
            if fp.startswith(f'{PENDING}:'):
                status = ('TBD / Rev.10 原型资料已到，待量产签核' if ref=='J1'
                          else 'TBD / 待官方图纸与实物确认')
                fields.append(prop('封装状态', status, point, hide=True))
            self.records[-1] = self.records[-1][:-1] + '\n'.join(fields) + '\n)'
        return pins


def overview():
    s = Sheet(PROJECT, 'NPO 底座板 / R5 原理图与 PCB 交接')
    s.note('NPO 底座板 / A1 单通道',25.4,20.32,size=3.55)
    s.note('R5  外置四轨直流与 CW 激光源 / 原理图及 BOM 交接',25.4,34.29,size=2.03)
    for page,(key,title) in enumerate((
        ('RF','A1 高速环出'), ('RF_Contacts','SFCM 其余触点'),
        ('Management','控制接口与兼容选接'), ('Power','电源与未定义触点'),
    ),2):
        s.subsheet(key,title,25.4,55.88+(page-2)*37.465,str(page))
    s.note('接口方向 / OE Fig. 11、12 与 Table 8',25.4,203.2,size=1.82)
    s.note('OE 图示顶视时，高速 A1、低速 J1 均在左上。',25.4,213.36,size=1.32)
    s.note('Samtec Fig. 4 载板视图高速在上，A1 在右下。',25.4,220.98,size=1.32)
    s.note('实物键位及 J/K/M/N 对 A/B/C/D 按 [OID-5] 核对。',25.4,228.60,size=1.32)
    s.note('A–D 排为 HRX（OE 输出），E–H 排为 HTX（OE 输入）。',25.4,236.22,size=1.32)
    s.note('6 V 接 J2.N1/N2，四轨接口及线序见 Power 页。',25.4,243.84,size=1.32)

    s.box(142.24,48.26,399.0,142.24)
    s.note('Open Items（发包 / 投板前闭环清单）',148.59,52.07,size=2.05)
    lines = (
        ('[OID-1] 控制口电平 / 输出级（1.2 / 1.8 / 3.3 V）', 'J4.13、VIO_PU、R19–R26。上拉选源、驱动与掉电行为'),
        ('[OID-2] HTX 内部隔直与偏置、宽带隔直选型', 'C1/C2、C7/C8。带宽、P/N 匹配、插损及装配模式'),
        ('[OID-3] 四个 NA（LPMODE ×2 / FB ×2）、J9（I2C_CS / SPI_CS）与允许偏置',
         'J2.M1/M2/M9/N10、J2.J9、R17、R27–R36、TP14–TP17'),
        ('[OID-4] 四轨上电顺序、4.2 V 安全上限、I2C 模式 1.2 V 需要性', 'J3、LK1–LK4、C3–C6。5.0 V 工作上限 / 5.5 V 绝对最大'),
        ('[OID-5] J1 Rev.10 原型图已到，量产及实配待签；J2 叠高、Pin 1、逐针映射',
         'J1/J2/J5–J8。SEAM8 -S05.0：10 mm；-S02.0：7 mm'),
    )
    for i,(heading, detail) in enumerate(lines):
        y = 63.5 + 14.22*i
        s.note(heading,148.59,y,size=1.49)
        s.note(detail,148.59,y+5.9,size=1.28)
        s.note(OEM if i<4 else SAMTEC,315.0,y+5.9,size=1.25)

    s.box(142.24,146.05,399.0,249.0)
    s.note('给外包 PCB 团队的布板约束',148.59,149.86,size=2.05)
    notes = (
        'J1 至隔直位 92 Ω ±5% 差分（Samtec F-226 / OE Table 5、6），电容至 J5–J8 50 Ω 单端。',
        'P/N 对内等长 ≤ 0.1 mm，总走线尽量 < 10 mm。连续地参考，严禁跨分割。',
        '同轴焊盘和高速过孔评估反焊盘；据叠层、残桩与 SI 决定必要背钻。',
        '3.3 V 5.2 A、4.2 V 2.7 A 大面积铜皮均匀扇出，严禁逐针串联，4.2 V 三针约 0.90 A/针。',
        '机械资料见 references/，含 CPX DEMO Application ASM.STEP、Samtec 规范与 SEAF8 官方图。',
        '模块下方给 6 根带状光纤留出线和弯曲空间，上方预留冷板与固定结构装配空间。',
        'A1 外回环总衰减约 3.52 dB（HRX 300–600 → HTX 200–400 mVppd）。',
        '线缆、衰减器与两侧载板路径合并计入，实测确认 HTX 端幅度，避免过驱。',
    )
    for i,line in enumerate(notes):
        s.note(line,148.59,159.0+i*7.6,size=1.44)
    s.note('警告  Samtec CPX 规范第 5 页等仅作机械尺寸与配合参考。',148.59,222.25,size=1.67,red=True)
    s.note('严禁照抄其第 8 页电气表（1 / 1.8 / 2.5 / 5 / 12 V）。',148.59,231.14,size=1.67,red=True)
    s.note('本 OE 四轨为 1.2 / 3.3 / 4.2 / 6.0 V，按 OE Table 8/9。',148.59,239.9,size=1.56,red=True)
    return s


def rf():
    s = Sheet('RF','A1 高速环出 / 宽带隔直')
    s.note('A1 高速环出 / OE Fig. 12',38.1,23.0,size=2.54)
    s.note('A14/A15 为 OE 输出，E14/E15 为 OE 输入。P→P、N→N。',38.1,34.29)
    j = s.part('J1','SFCM_OE_200',(67.31,66.04),oid='OID-5')
    for (pin,ref,port),cap_ref in zip(r3.RF,('C7','C8','C1','C2')):
        point = j[pin]
        rx = port.startswith('OUT')
        end = s.part(ref,'Coax_185_EL',(237.49,point[1]),val='1.85 mm 边缘同轴座',
                     header=(265.43,point[1]),oid='OID-5',
                     spec=f'A1 {port}；1 为中心，2 为外壳。按板叠层优化 50 Ω launch。')
        cap = s.part(cap_ref,'AC_Coupling_RF',(151.13,point[1]),val='宽带 DC-block [TBD]',
                     dnp=not rx,oid='OID-2',
                     spec=('默认成对装宽带隔直，MPN 未冻结。' if rx else
                           '默认 DNP；确认 HTX 内部无隔直后成对装电容，否则确认外部偏置后成对装 0 Ω。'))
        s.named_wire(point,cap['1'],r3.HS[pin][:-1]+'_'+port[-1])
        s.named_wire(cap['2'],end['1'],f'RF_{port}')
        s.stub(end['2'],'GND',glob=True)
    s.box(35.56,132.08,387.35,213.36)
    s.note('[OID-2]  宽带隔直装配与验证',41.91,137.16,size=2.03)
    for i,line in enumerate((
        'C7/C8 默认贴宽带隔直，隔离 OE Table 6 的 2.8–3.2 V 输出 DC。C1/C2 默认 DNP。',
        'HTX 确认内部无隔直才成对装电容；内部已有隔直时，确认共模与驱动条件后成对装 0 Ω。',
        'C1/C2/C7/C8 的 MPN 为 TBD_MPN。正式贴片 BOM 须冻结 >26 GHz 低 ESL 宽带隔直料。',
        '10 nF / 1 nF、0201 是评估候选。另按目标符号率核对基线漂移、BOM、S 参数和板上焊盘。',
        'R3 原 GRM033Z71C104KE14D 为普通 0201 100 nF。若 ESL 约 0.3 nH，26.5 GHz 约 50 Ω。',
        '该 ESL 为风险估算，器件实值需 S 参数或测量。两侧均装电容时，每条回环导体各串两只。',
        'A1 回环的 3.52 dB 为整条通路名义目标，测量 TP1a 对应输入幅度并计入两侧板损。',
    )):
        s.note(line,41.91,149.86+i*7.94,size=1.52)
    s.note('J1 其余 196 个逻辑触点见 RF_Contacts。',38.1,222.25)
    return s


def management():
    s = Sheet('Management','J2 / J4 管理接口、ESD 与 VIO_PU')
    s.note('J2 / J4 管理接口',25.4,20.32,size=2.54)
    s.note('R11–R26 默认 DNP，主机按已确认电平驱动，OE 掉电时保持高阻。',25.4,30.48)
    j = s.part('J2','SEAF_OE_40',(50.8,45.72),oid='OID-5',
               spec='OE Table 8 逻辑针号；物理映射见 [OID-5]。')
    h = s.part('J4','HTST_107_01_L_D',(254.0,45.72),val='IDC 2×7 管理口',
               oid='OID-1 / OID-3',spec='13 脚 VIO_EXT（可选输入），14 脚 GND；与 R3/R4 线束区分。')
    for index,(pin, host, signal) in enumerate(MGMT,11):
        point = j[pin]
        oid = 'OID-3' if pin=='J9' else 'OID-1'
        r = s.part(f'R{index}','Config_0R',(140.97,point[1]),val='0 Ω [TBD]',dnp=True,oid=oid,
                   spec=('J9 功能与偏置确认后启用；SPI 如需阻尼评估 22–33 Ω。' if pin=='J9' else
                         '接口电气确认后启用。' + (' SPI 如需阻尼评估 22–33 Ω。' if index>=15 else '')))
        s.named_wire(point,r['1'],'OE_'+signal)
        s.stub(r['2'],HOST[host],length=8.89)
        s.stub(h[str(host)],HOST[host],length=-48.26)
    for pin in ('J3','J4'):
        s.nc(j[pin])
    for pin in J4_GNDS:
        s.stub(h[str(pin)],'GND',length=-12.7,glob=True)
    s.stub(h['13'],HOST[13],length=-48.26)

    s.note('OE 侧偏置 / DNP',279.4,30.48,size=1.92)
    routes = (*((ref,net,'VIO_PU' if rail!='GND' else rail,'OID-1') for ref,net,rail in r3.BIAS),
              ('R35','I2C_CS_OR_SPI_CS','VIO_PU','OID-3'),
              ('R36','I2C_CS_OR_SPI_CS','GND','OID-3'))
    for i,(ref,net,rail,oid) in enumerate(routes):
        part = s.part(ref,'Optional_Bias',(355.6,48.26+i*12.7),val='偏置 [TBD]',dnp=True,oid=oid,
                      spec=f'OE_{net} 至 {rail}。允许的上下拉、电平、阻值与互斥关系确认后装配。')
        s.stub(part['1'],'OE_'+net,length=-60.96)
        s.stub(part['2'],rail,length=10.16,glob=True)

    s.box(24.13,151.13,186.69,216.0)
    s.note('[OID-1]  VIO_PU 选源 / 三选一',29.21,154.94,size=1.92)
    for i,rail in enumerate(('VCC_3P3','VCC_1P2',HOST[13]),24):
        part = s.part(f'R{i}','Config_0R',(105.41,168.91+(i-24)*13.97),val='0 Ω [TBD]',
                      dnp=True,oid='OID-1',spec=f'VIO_PU 选 {rail}。R24/R25/R26 三选一；默认全 DNP。')
        s.stub(part['1'],rail,length=-33.02,glob=(rail!=HOST[13]))
        s.stub(part['2'],'VIO_PU',length=12.7,glob=True)
    s.note('R26 由 J4.13 送入外部参考电源（例如 1.8 V），J4.14 共地。',29.21,207.01,size=1.30)

    s.note('J4 外侧 ESD / 靠近入口就地回地',201.93,151.13,size=1.92)
    for i,group in enumerate(ESD_GROUPS,1):
        part = s.part(f'U{i}','ESD_TPD4E05U06',(212.09+(i-1)*104.14,167.64),
                      spec='5.5 V VRWM，0.5 pF 典型。保护主机侧控制线，紧靠 J4，短回 GND。')
        for p,host in zip(ESD_CHANNELS,group):
            s.stub(part[str(p)],HOST[host],length=5.08)
        for p in ESD_GROUND:
            s.stub(part[str(p)],'GND',length=5.08,glob=True)
        for p in ESD_NC:
            s.nc(part[str(p)])
    for i,line in enumerate((
        '[OID-3] Table 7 列 I2C_CS（I2C Select）；Table 8 / Fig. 10 的 J9 标 SPI_CS。R17/R35/R36 默认 DNP。',
        '[OID-1] I2C 400 kHz 可评估 R19/R20 4.7 kΩ，按总电容、上升时间和灌电流定值；INTN 先确认输出级。',
        'SPI 若需阻尼，R15–R18 的 0 Ω 可评估替换为 22–33 Ω。Table 8 的 SPI_MOSO 对应 SPI_MISO，启用前复核。',
        'R22 上拉和 R23 下拉互斥；RSTN 默认无板上固定态。R35/R36 互斥，J9 定义闭合后才改变 BOM。',
        'J2.J3/J4（Ccin/Ccout）维持 NC。J4.13 原为 GND，换用 R5 专用线束；VIO_EXT 默认不送电。',
    )):
        s.note(line,25.4,221.0+i*7.45,size=1.43)
    return s


def power():
    s = Sheet('Power','J3 四轨输入 / J2 电源与待定义触点')
    s.note('外置四轨 / 专用线束与多针回流',25.4,20.32,size=2.54)
    h = s.part('J3','MiniFit_39281083',(49.53,44.45),val='Mini-Fit Jr. 2×4',oid='OID-4',
               spec='专用带锁线束。1/2/3/4 各为 +3.3/+4.2/+1.2/+6.0 V，5/6/7/8 为 GND。')
    for i,(pin,raw,rail,nominal,amps) in enumerate(RAILS,1):
        point = h[str(pin)]
        lk = s.part(f'LK{i}','Rail_Link_2512',(121.92,point[1]),val='2512 0 Ω',dnp=True,oid='OID-4',
                    spec=f'{rail} 默认断开，供电条件闭合后按逐轨验证流程装配。')
        s.named_wire(point,lk['1'],raw)
        end = (142.24,point[1])
        s.wire(lk['2'],end)
        s.label(rail,end,glob=True)
        s.part(f'#FLG0{i}','External_Power_Flag',end)
        s.note(f'+{nominal} / {amps:.1f} A Imax',161.0,point[1]-1.27,size=1.40)
        y = 149.86+(i-1)*13.97
        cap = s.part(f'C{i+2}','Power_Bypass',(59.69,y),val='10 µF 候选 [TBD]',dnp=True,oid='OID-4',
                     spec=f'{rail}；10 µF / 25 V / X7R 候选。去耦、浪涌和源稳定性确认后可装。')
        s.stub(cap['1'],rail,length=-10.16,glob=True)
        s.stub(cap['2'],'GND',length=5.08,glob=True)
        for ref,x,net,note in (
            (i,96.52,rail,'负载端电压'), (i+5,127.0,raw,'跳线输入侧'), (i+9,160.02,rail,'跳线输出侧'),
        ):
            t = s.part(f'TP{ref}','TestPoint',(x,y),val='PCB 测试点',
                       spec=f'{net} 裸铜探针点；{note}。')
            s.stub(t['1'],net,length=5.08,glob=(net==rail))
    for pin in range(5,9):
        s.stub(h[str(pin)],'GND',glob=True)
    s.note('轨去耦、测试点与跳线两侧电压',25.4,133.35,size=1.86)
    s.note('LK1–LK4 与 C3–C6 默认 DNP。',104.14,133.35,size=1.30)
    ground = s.part('TP5','TestPoint',(171.45,205.74),val='PCB 测试点',spec='公共 GND 探针点。')
    s.stub(ground['1'],'GND',length=5.08,glob=True)

    jspec = 'OE Table 8 逻辑针号；物理映射见 [OID-5]。'
    for i,column in enumerate('KMN',2):
        x = 214.63+(i-2)*63.50
        pins = s.part('J2','SEAF_OE_40',(x,45.72),unit=i,oid='OID-5',spec=jspec)
        s.note(f'OE 列 {column}',x+13.97,36.83,size=1.27)
        for pin,point in pins.items():
            net = r3.LS[pin]
            s.stub(point,f'OE_NA_{pin}' if pin in NA else net,length=5.08,glob=pin not in NA)
    s.note('[OID-3]  Table 8 未定义四针 / 待确认 LPMODE 与反馈归属',205.74,89.54,size=1.69)
    for i,pin in enumerate(NA):
        y = 109.22+i*24.13
        net = f'OE_NA_{pin}'
        tp = s.part(f'TP{14+i}','TestPoint',(210.82,y),val='PCB 测试点',oid='OID-3',
                    spec=f'J2.{pin} 高阻测量；默认无驱动。')
        s.stub(tp['1'],net,length=8.89)
        for j,(x,bias) in enumerate(((279.4,'VIO_PU'),(355.6,'GND'))):
            res = s.part(f'R{27+2*i+j}','Config_0R',(x,y),val='0 Ω [TBD]',dnp=True,oid='OID-3',
                         spec=f'J2.{pin} 至 {bias}。仅定义为可直接拉高/拉低的输入才装，成对互斥；FB 输出仅高阻测量。')
            s.stub(res['1'],net,length=-19.05)
            s.stub(res['2'],bias,length=6.35,glob=True)
    s.note('Table 7 列 LPMODE ×2 与 VCC_3P3_FB / VCC_Var_FB，Table 8 对应关系未给出。',205.74,194.31,size=1.35)
    s.note('每针默认双 DNP，装配互斥。FB / 输出仅高阻测量，禁止以 0 Ω 强拉未定义针。',205.74,201.93,size=1.35)

    for i,line in enumerate((
        'J3 丝印：1=+3.3 V，2=+4.2 V，3=+1.2 V，4=+6.0 V，5–8=GND/−。线束按 1/5、2/6、3/7、4/8 配对。',
        '插接前逐针测电压、极性和插头朝向。严禁错位压接、反插或接 PC 电源；可按同网改用香蕉头/接线端子。',
        'LK1–LK4 使用 2512 大载流焊接跳线。TP6–TP9 为输入，TP10–TP13 为输出。压降跨对测量。',
        '测实际电流时在外置电源端串表或在断开的跳线处串经校准的分流器。禁止用细排针帽满载。',
        '[OID-4] 外置电源负责时序、限流和故障关断。4.2 V 按 3.9–5.0 V 工作窗口，5.5 V 为绝对最大。',
        '仅 I2C 模式是否须供 1.2 V 待确认；4.2 V 三针均流约 0.90 A/针，复核降额与温升。',
    )):
        s.note(line,25.4,217.17+i*7.3,size=1.39,red=i==1)
    return s


def esd_footprint():
    """TI DQA0010A 4220328/A，两个 GND 焊盘的钢网宽度为 0.36 mm。"""
    lines = [
        f'(footprint "{ESD_FOOTPRINT}" (version 20241229) (generator "pcbnew") (layer "F.Cu")',
        f'  (descr "TI DQA0010A land pattern 4220328/A; {ESD_DATASHEET}") (attr smd)',
        '  (property "Reference" "REF**" (at 0 -2.0) (layer "F.SilkS") (effects (font (size 0.8 0.8))))',
        '  (property "Value" "TI_DQA0010A" (at 0 2.0) (layer "F.Fab") (effects (font (size 0.8 0.8))))',
        '  (fp_rect (start -0.5 -1.25) (end 0.5 1.25) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))',
        '  (fp_rect (start -0.95 -1.55) (end 0.95 1.55) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))',
        '  (fp_circle (center -0.73 -1.45) (end -0.63 -1.45) (stroke (width 0.1) (type solid)) (fill solid) (layer "F.SilkS"))',
    ]
    for pin in range(1,11):
        left = pin<=5
        x,y = (-0.4175,(pin-3)*0.5) if left else (0.4175,(8-pin)*0.5)
        ground = pin in ESD_GROUND
        layers = '"F.Cu" "F.Mask"' if ground else '"F.Cu" "F.Paste" "F.Mask"'
        lines.append(f'  (pad "{pin}" smd roundrect (at {x} {y}) (size 0.565 {0.4 if ground else 0.2})'
                     f' (layers {layers}) (roundrect_rratio {0.125 if ground else 0.25}))')
        if ground:
            lines.append(f'  (pad "" smd roundrect (at {x} {y}) (size 0.565 0.36)'
                         ' (layers "F.Paste") (roundrect_rratio 0.138889))')
    return '\n'.join([*lines,')',''])


def install_footprints():
    """标记库供索引和 ERC 解析，待定连接器不提供可布线焊盘。"""
    link = Path(PRETTY)/'Vishay_WSL2512_Jumper.kicad_mod'
    (OUT/PRETTY).mkdir(parents=True,exist_ok=True)
    copyfile(r3.OUT/link,OUT/link)
    (OUT/PRETTY/f'{ESD_FOOTPRINT}.kicad_mod').write_text(esd_footprint(),encoding='utf-8')
    (OUT/f'{PENDING}.pretty').mkdir(exist_ok=True)
    for name in (r3.SFCM_MPN,r3.SEAF8_MPN,COAX):
        (OUT/f'{PENDING}.pretty'/f'{name}.kicad_mod').write_text(
            f'(footprint "{name}" (version 20241229) (generator "pcbnew") (layer "F.Cu")\n'
            '  (descr "OID-5: INDEX ONLY. No copper pads. Replace after drawing approval.")\n'
            '  (attr exclude_from_pos_files)\n'
            '  (property "Reference" "REF**" (at 0 -2) (layer "F.Fab") (effects (font (size 1 1))))\n'
            '  (fp_text user "TBD / NO PADS / DO NOT FABRICATE" (at 0 0) (layer "Cmts.User")\n'
            '    (effects (font (size 1.5 1.5))))\n)\n',encoding='utf-8')
    for library,names in STANDARD_FOOTPRINTS.items():
        folder = f'{library}.pretty'
        (OUT/folder).mkdir(exist_ok=True)
        for name in names:
            rel = Path(folder)/f'{name}.kicad_mod'
            copyfile(RUNTIME_FOOTPRINTS/rel,OUT/rel)
    base_table = (r3.OUT/'fp-lib-table').read_text(encoding='utf-8').rstrip()
    libraries = dict.fromkeys(STANDARD_FOOTPRINTS,'KiCad 9.0.8 standard footprint')
    libraries[PENDING] = 'OID-5 drawing indices / zero pads'
    entries = [f'  (lib (name "{name}") (type "KiCad") (uri "${{KIPRJMOD}}/{name}.pretty")'
               f' (options "") (descr "{desc}"))' for name,desc in libraries.items()]
    (OUT/'fp-lib-table').write_text('\n'.join([base_table[:-1],*entries,')','']),encoding='utf-8')


def main():
    r3.validate_inputs()
    install_footprints()
    (OUT/f'{PROJECT}.kicad_pro').write_text(json.dumps(
        {'meta':{'filename':f'{PROJECT}.kicad_pro','version':1}},indent=2)+'\n',encoding='utf-8')
    copyfile(r3.OUT/'sym-lib-table',OUT/'sym-lib-table')
    with r5_context():
        contact_sheet = r3.rf_contacts()
        contact_sheet.note('[OID-5] Rev.10 支持原型评估，附加焊盘、量产与实配待签核。',25.4,39.37,size=1.32)
        for sheet in (overview(),rf(),contact_sheet,management(),power()):
            sheet.write()
        lib = ['(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")',
               *[symbol.encode(False) for symbol in r3.DEFS.values()],')','']
        (OUT/f'{LIB}.kicad_sym').write_text('\n'.join(lib),encoding='utf-8')
    print(OUT)


if __name__=='__main__':
    main()
