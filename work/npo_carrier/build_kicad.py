"""从 OE 逻辑针表生成可编辑 KiCad 工程，保留未确认的封装。"""
from dataclasses import dataclass
import json
from pathlib import Path
from shutil import copyfile
from uuid import NAMESPACE_URL, uuid5

from build_schematic import ROOT, HS, LS, RF, MGMT, MANAGEMENT_GROUNDS, RAILS, validate_inputs

PROJECT = 'NPO_Carrier'
LIB = 'NPO_Carrier'
REVISION = 'R3'
DATE = '2026-11-26'
OUT = ROOT / 'output' / 'schematic' / f'NPO_Carrier_{REVISION}'
VERSION = 20250114
G = 2.54
INTERSHEET_REFS = '${INTERSHEET_REFS}'
SFCM_MPN = 'SFCM-DP-08-08-01-VT-S'
SEAF8_MPN = 'SEAF8-10-05.0-L-04-3'
BIAS = (
    ('R19', 'I2C_SDA', 'VCC_3P3'),
    ('R20', 'I2C_SCL', 'VCC_3P3'),
    ('R21', 'INTN', 'VCC_3P3'),
    ('R22', 'RSTN', 'VCC_3P3'),
    ('R23', 'RSTN', 'GND'),
)


def q(value):
    return json.dumps(str(value), ensure_ascii=False)


def uid(*keys):
    return str(uuid5(NAMESPACE_URL, 'vu065/npo/carrier/r0/' + '/'.join(map(str, keys))))


def xy(x, y):
    return f'{x:.4f} {y:.4f}'


def p_at(point, angle=0):
    return f'(at {xy(*point)} {angle})'


def effects(size=1.27, *, align='', hide=False):
    opts = (f' (justify {align})' if align else '') + (' (hide yes)' if hide else '')
    return f'(effects (font (size {size} {size})){opts})'


def prop(name, val, point=(0, 0), *, size=1.27, hide=False, align=''):
    return f'(property {q(name)} {q(val)} {p_at(point)} {effects(size, align=align, hide=hide)})'


def polyline(points):
    points_str = ' '.join(f'(xy {xy(x,y)})' for x,y in points)
    return f'(polyline (pts {points_str}) (stroke (width 0.254) (type default)) (fill (type none)))'


@dataclass(frozen=True)
class Pin:
    num: str
    name: str
    x: float
    y: float
    angle: int
    kind: str = 'passive'
    length: float = G

    def lib_record(self):
        return (f'(pin {self.kind} line (at {xy(self.x,-self.y)} {self.angle}) (length {self.length})'
                f' (name {q(self.name)} {effects(1.02)}) (number {q(self.num)} {effects(1.02)}))')


@dataclass(frozen=True)
class Unit:
    pins: tuple
    graphics: tuple


@dataclass(frozen=True)
class Definition:
    name: str
    reference: str
    units: tuple
    footprint: str = ''
    datasheet: str = ''
    description: str = ''
    show_pins: bool = True
    in_bom: bool = True
    on_board: bool = True
    manufacturer: str = ''
    mpn: str = ''

    def order_fields(self):
        if not self.mpn:
            return []
        return [prop('Manufacturer', self.manufacturer, hide=True), prop('MPN', self.mpn, hide=True)]

    def encode(self, cached):
        prefix = f'{LIB}:' if cached else ''
        parts = [f'(symbol {q(prefix+self.name)}',
                 '(pin_names (offset 0.762))' if self.show_pins else '(pin_numbers hide) (pin_names (offset 0) hide)',
                 f'(exclude_from_sim no) (in_bom {"yes" if self.in_bom else "no"}) '
                 f'(on_board {"yes" if self.on_board else "no"})',
                 prop('Reference', self.reference, (0, 5.08)), prop('Value', self.mpn or self.name, (0, -5.08)),
                 prop('Footprint', self.footprint, hide=True), prop('Datasheet', self.datasheet, hide=True),
                 prop('Description', self.description, hide=True), *self.order_fields()]
        for unit_num, unit in enumerate(self.units, 1):
            parts.append(f'(symbol {q(f"{self.name}_{unit_num}_1")}')
            parts.extend(unit.graphics)
            parts.extend(pin.lib_record() for pin in unit.pins)
            parts.append(')')
        return '\n'.join([*parts, ')'])


def connector(rows, *, side, width, pitch=G, first_y=0):
    """rows 的空槽仅用于排版，实际连接器引脚始终有独立端点。"""
    half = width/2
    sign = 1 if side == 'right' else -1
    bottom = first_y + (len(rows)-1)*pitch + G
    body = (f'(rectangle (start {xy(-half,-first_y+G)}) (end {xy(half,-bottom)})'
            ' (stroke (width 0.254) (type default)) (fill (type background)))')
    pins = tuple(Pin(str(row[0]), row[1], sign*(half+G), first_y+i*pitch,
                     180 if sign==1 else 0, row[2] if len(row)>2 else 'passive')
                 for i,row in enumerate(rows) if row)
    return Unit(pins, (body,))


def two_pin(name, reference, *, footprint='', shape='resistor', description='', datasheet='',
            manufacturer='', mpn=''):
    pins = (Pin('1', '~', -2*G, 0, 0, length=G), Pin('2', '~', 2*G, 0, 180, length=G))
    if shape == 'capacitor':
        graphics = (polyline([(-G,0),(-0.76,0)]), polyline([(0.76,0),(G,0)]),
                    polyline([(-0.76,1.78),(-0.76,-1.78)]), polyline([(0.76,1.78),(0.76,-1.78)]))
    else:
        graphics = (polyline([(-G,-1.016),(G,-1.016),(G,1.016),(-G,1.016),(-G,-1.016)]),)
    return Definition(name, reference, (Unit(pins,graphics),), footprint, datasheet, description, False,
                      manufacturer=manufacturer, mpn=mpn)


def source_definitions():
    units = [connector([(pin,HS[pin]) for pin,_,_ in RF], side='right', width=27.94, pitch=12.7)]
    units += [connector([(pin,net) for pin,net in HS.items() if pin.startswith(column) and pin not in ACTIVE_PINS],
                        side='right', width=25.4)
              for column in 'ABCDEFGH']
    ls_units = (connector([(p,n) for p,n in LS.items() if p.startswith('J')], side='right', width=27.94, pitch=10.16),
                *(connector([(p,n,'power_in' if n.startswith('VCC_') else 'passive')
                             for p,n in LS.items() if p.startswith(c)], side='right', width=22.86)
                  for c in 'KMN'))
    mgmt_names = {dst: f'HOST_{name}' for _,dst,name in MGMT}
    power_pins = [(pin, raw) for pin,raw,*_ in RAILS] + [(pin,'GND') for pin in range(5,9)]
    mgmt_pins = [(i,mgmt_names.get(i,'GND')) for i in range(1,15)]
    rf_pins = (Pin('1','~',-2*G,0,0), Pin('2','~',0,2*G,90))
    rf_graphics = (polyline([(-G,0),(0,0)]), polyline([(0,-1.65),(0,-G)]),
                   '(circle (center 0 0) (radius 1.65) (stroke (width 0.254) (type default)) (fill (type none)))',
                   '(circle (center 0 0) (radius 0.62) (stroke (width 0.2) (type default)) (fill (type outline)))')
    tp = Unit((Pin('1','~',0,0,90,length=1.778),),
              ('(circle (center 0 2.54) (radius 0.762) (stroke (width 0.254) (type default)) (fill (type none)))',))
    flag = Unit((Pin('1','~',0,0,90,'power_out',G),),
                (polyline([(0,G),(1.02,3.18),(0,3.81),(-1.02,3.18),(0,G)]),))
    symbols = [
        Definition('SFCM_OE_200', 'J', tuple(units),
                   datasheet=f'https://www.samtec.com/products/{SFCM_MPN.lower()}',
                   description='OE Figure 11/12 的 200 个逻辑接点。实际模块 SFCF 型号和键位待核对。',
                   manufacturer='Samtec', mpn=SFCM_MPN),
        Definition('SEAF_OE_40', 'J', ls_units,
                   datasheet='https://suddendocs.samtec.com/prints/seaf8-xx-05.0-xxx-xx-x-x-xx-footprint.pdf',
                   description='OE Table 8 的 J/K/M/N 逻辑针号。配对件与 A/B/C/D 实物映射待确认。',
                   manufacturer='Samtec', mpn=SEAF8_MPN),
        Definition('MiniFit_39281083','J',(connector(power_pins,side='right',width=22.86,pitch=10.16),),
                   'Connector_Molex:Molex_Mini-Fit_Jr_5566-08A_2x04_P4.20mm_Vertical',
                   'https://www.molex.com/en-us/products/part-detail/0039281083',
                   description='四轨专用线束入口。', manufacturer='Molex', mpn='0039281083'),
        Definition('HTST_107_01_L_D','J',(connector(mgmt_pins,side='left',width=33.02,pitch=7.62),),
                   'Connector_IDC:IDC-Header_2x07_P2.54mm_Vertical',
                   'https://www.samtec.com/products/htst-107-01-l-d',
                   description='外置管理适配器接口。', manufacturer='Samtec', mpn='HTST-107-01-L-D'),
        Definition('Coax_185_EL','J',(Unit(rf_pins,rf_graphics),),
                   datasheet='https://suddendocs.samtec.com/prints/185-j-p-ep-st-el-01-x-mkt.pdf',
                   description='50 Ω 同轴插座。1 为中心，2 为外壳。',show_pins=False,
                   manufacturer='Samtec', mpn='185-J-P-EP-ST-EL-01'),
        two_pin('AC_Coupling_RF', 'C', shape='capacitor',
                footprint='Capacitor_SMD:C_0201_0603Metric',
                description='100 nF / 16 V / 0201，A1 样机隔直基准。须验证实际通道带宽和插损。',
                manufacturer='Murata', mpn='GRM033Z71C104KE14D'),
        two_pin('Power_Bypass','C',shape='capacitor',
                description='10 µF / 25 V / X7R / 1206。浪涌和外置电源稳定性确认后可装。',
                manufacturer='Murata', mpn='GRM31CR71E106KA12L'),
        two_pin('Config_0R','R',footprint='Resistor_SMD:R_0603_1608Metric',
                description='管理信号使能跳线。', manufacturer='Panasonic', mpn='ERJ3GEY0R00V'),
        two_pin('Optional_Bias','R',footprint='Resistor_SMD:R_0603_1608Metric',
                description='10 kΩ 候选偏置。按端口电压域、输出级、上升时间及掉电行为确认。',
                manufacturer='Panasonic', mpn='ERJ3EKF1002V'),
        two_pin('Rail_Link_2512','LK',footprint='NPO_Carrier:Vishay_WSL2512_Jumper',
                description='分轨电源断点默认 DNP。供电条件确认后装配。',
                datasheet='https://www.vishay.com/docs/30192/wsl-9.pdf',
                manufacturer='Vishay', mpn='WSL251200000ZEA9'),
        Definition('TestPoint','TP',(tp,),show_pins=False, description='实体测试端子。',
                   datasheet='https://www.keyelco.com/category.cfm/Test-Points-Surface-Mount/Miniature/id/742',
                   manufacturer='Keystone Electronics', mpn='5019'),
        Definition('External_Power_Flag','#FLG',(flag,),show_pins=False,in_bom=False,on_board=False),
    ]
    return {d.name:d for d in symbols}


ACTIVE_PINS = {pin for pin,_,_ in RF}
DEFS = source_definitions()


class Sheet:
    def __init__(self, key, title, *, page='A3'):
        self.key, self.title, self.page = key,title,page
        self.uuid = uid(key, 'sheet')
        self.path = f'/{ROOT_UUID}' if key == PROJECT else f'/{ROOT_UUID}/{uid(key,"parent-symbol")}'
        self.records, self.uses = [], set()
        self.index = 0
        self.points = {}

    def id(self, tag):
        self.index += 1
        return uid(self.key,tag,self.index)

    def note(self, text, x, y, *, size=1.52):
        self.records.append(f'(text {q(text)} {p_at((x,y))} {effects(size,align="left top")} (uuid {self.id("note")}))')

    def part(self, ref, variant, point, *, unit=1, val=None, dnp=False, spec='', header=None):
        lib = DEFS[variant]
        self.uses.add(variant)
        x,y = point
        header = header or (x,y-(8 if lib.show_pins else 5.08))
        ref_at = (header[0],header[1]-2.54)
        self.records.append('\n'.join([
            f'(symbol (lib_id {q(LIB+":"+variant)}) {p_at(point)} (unit {unit})',
            f'(exclude_from_sim no) (in_bom {"yes" if lib.in_bom else "no"}) (on_board {"yes" if lib.on_board else "no"})'
            f' (dnp {"yes" if dnp else "no"})',
            f'(uuid {uid("instance",ref,unit)})',
            prop('Reference',ref,ref_at, hide=ref.startswith('#')),
            prop('Value', val or lib.mpn or variant, header, size=1.10, hide=variant=='External_Power_Flag'),
            prop('Footprint',lib.footprint,point,hide=True),
            prop('Datasheet',lib.datasheet,point,hide=True),
            prop('Description',lib.description,point,hide=True),
            *lib.order_fields(),
            *([prop('装配备注',spec,point,hide=True)] if spec else []),
            *[f'(pin {q(p.num)} (uuid {uid("pin",ref,p.num)}))' for p in lib.units[unit-1].pins],
            f'(instances (project {q(PROJECT)} (path {q(self.path)} (reference {q(ref)}) (unit {unit}))))',
            ')']))
        pins = {p.num:(round(x+p.x,4),round(y+p.y,4)) for p in lib.units[unit-1].pins}
        for num, end in pins.items():
            assert end not in self.points, (self.key,ref,num,end)
            self.points[end] = (ref,num)
        return pins

    def wire(self, a, b):
        assert a!=b and (a[0]==b[0] or a[1]==b[1]), (self.key,a,b)
        self.records.append(f'(wire (pts (xy {xy(*a)}) (xy {xy(*b)}))'
                            f' (stroke (width 0) (type default)) (uuid {self.id("wire")}))')

    def named_wire(self, a, b, name):
        point = (round(a[0]+12.7,4), a[1])
        assert a[0] < point[0] < b[0]
        self.wire(a,point)
        self.wire(point,b)
        self.label(name,point)

    def label(self, name, point, *, glob=False, align='left'):
        angle = 0 if align=='left' else 180
        if glob:
            self.records.append(f'(global_label {q(name)} (shape passive) {p_at(point,angle)}'
                f' {effects(1.06,align=align)} (uuid {self.id("glabel")})'
                f' {prop("Intersheetrefs", INTERSHEET_REFS, point, hide=True)})')
        else:
            self.records.append(f'(label {q(name)} {p_at(point,angle)} {effects(1.06,align=align+" bottom")} (uuid {self.id("label")}))')

    def stub(self, point, name, *, length=10.16, glob=False):
        other = (round(point[0]+length,4),point[1])
        self.wire(point,other)
        self.label(name, other, glob=glob, align='right' if length<0 and glob else 'left')

    def nc(self, pt):
        self.records.append(f'(no_connect (at {xy(*pt)}) (uuid {self.id("nc")}))')

    def subsheet(self, key, name, x, y, page):
        sid = uid(key,'parent-symbol')
        self.records.append('\n'.join([
            f'(sheet (at {xy(x,y)}) (size 105.41 21.59) (fields_autoplaced yes)',
            f'(stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) (uuid {sid})',
            prop('Sheetname',name,(x,y-1.27), align='left bottom'),
            prop('Sheetfile',f'{key}.kicad_sch',(x,y+22.86),align='left top'),
            f'(instances (project {q(PROJECT)} (path {q("/"+ROOT_UUID)} (page {q(page)}))))',
            ')']))

    def write(self):
        header = [f'(kicad_sch (version {VERSION}) (generator "eeschema") (generator_version "9.0")',
                  f'(uuid {self.uuid})',f'(paper {q(self.page)})',
                  f'(title_block (title {q(self.title)}) (date {q(DATE)}) (rev {q(REVISION)}) (company "VUProject")'
                  f' (comment 1 "原理图交付 / 调试条件见设计说明"))',
                  '(lib_symbols', *[DEFS[name].encode(True) for name in sorted(self.uses)], ')']
        tail = ['(sheet_instances (path "/" (page "1")))'] if self.key==PROJECT else []
        out = OUT / f'{self.key}.kicad_sch'
        out.write_text('\n'.join([*header,*self.records,*tail,')','']),encoding='utf-8')


ROOT_UUID = uid(PROJECT,'sheet')


def overview():
    s=Sheet(PROJECT,'NPO 底座板 / 工程首页')
    s.note('NPO 底座板  /  A1 调试载板',35.56,24.13,size=3.05)
    s.note('R3  原理图交付  /  被动治具、外置四轨、A1 单通道',35.56,39.37,size=2.03)
    for i, (key, title) in enumerate([
        ('RF','A1 高速环出'),
        ('RF_Contacts','SFCM 其余触点'),
        ('Management','低速管理'),
        ('Power','四轨输入与 SEAF 电源脚'),
    ],2):
        s.subsheet(key,title,35.56,58.42+(i-2)*43.18,str(i))
    lines = [
        ('连接器视图与方向', [
            f'J1 {SFCM_MPN} / J2 {SEAF8_MPN}',
            'OE Figure 11 图示顶视：高速 A1 在左上，低速 J1 在左上。',
            'Samtec CPX Fig. 4 载板视图（高速在上）：高速 A1 在右下，低速 A01 在右。',
            'CPX Fig. 8 的 -T 逻辑排列：A–D 为 HRX（OE 输出），E–H 为 HTX（OE 输入）。',
            'CPX Fig. 9 的 A/B/C/D 对应 OE J/K/M/N，同号比对。实物方向与映射待验。',
            '以 OE Figure 12 / Table 8 定义逻辑网。Table 8 的 N1/N2 为 6 V。',
        ]),
        ('电源与管理', [
            'J3 为专用四轨线束，禁止接通用 PC 电源。OE 采用 3.3 / 4.2 / 1.2 / 6 V。',
            '时序、限流、异常关断由外置电源实现。LK1–LK4 默认断开。',
            '管理跳线和板上偏置默认 DNP。OE 掉电时外置适配器接口须为高阻。',
        ]),
        ('A1 与调试', [
            'HRX 侧 C7/C8 默认装，HTX 侧 C1/C2 默认 DNP。每侧各 100 nF / 支。',
            '实物配对、供电、IO 和 A1 的未闭合项及验证条件见 R3 设计说明。',
        ]),
    ]
    y=55.88
    for title,notes in lines:
        s.note(title,165.10,y,size=2.03)
        for i,line in enumerate(notes):
            s.note(line,165.10,y+10.16+i*7.62)
        y+=20.32+len(notes)*7.62
    return s


def rf():
    s=Sheet('RF','A1 高速环出')
    s.note('A1  /  实际 OE Figure 12',45.72,24.13,size=2.54)
    s.note('P/N 同序。A14/A15 为 OE 输出，E14/E15 为 OE 输入。',45.72,34.29)
    j=s.part('J1','SFCM_OE_200',(76.20,66.04),spec='实际模块配对件及键位待确认。')
    for i,(pin,ref,port) in enumerate(RF):
        start=j[pin]
        end=s.part(ref,'Coax_185_EL',(234.95,start[1]),val='1.85 mm 边缘压接',
                   spec=f'A1 {port}，1 为中心，2 为外壳。',header=(258.445,start[1]))
        net = HS[pin][:-1]+'_'+port[-1]
        is_input = i >= 2
        cap_ref = f'C{i-1}' if is_input else f'C{i+7}'
        cap_note = ('确认 HTX 偏置和通道后成对装配。' if is_input
                    else 'HRX 直流隔离，默认成对装配。带宽和插损待实测。')
        cap=s.part(cap_ref, 'AC_Coupling_RF', (152.40,start[1]),
                   val='100 nF', dnp=is_input, spec=cap_note)
        s.named_wire(start,cap['1'],net)
        s.named_wire(cap['2'],end['1'],f'RF_{port}')
        s.stub(end['2'],'GND', glob=True)
    s.note('OE Table 6 列 2.8–3.2 V 输出 DC。C7/C8 默认装配，隔离 J5/J6 与 OE 输出间的稳态直流。',45.72,135.89)
    s.note('C1/C2 按单一 100 nF 备料且默认 DNP。确认 HTX 偏置、驱动电平和通道后成对装配。',45.72,144.78)
    s.note('OUT 和 IN 各有一级电容；两侧都装并回接时，每根回环导体串两只。外接线 P→P、N→N。',45.72,153.67)
    s.note('隔直对幅度的影响计入 A1 全路径损耗。3.52 dB 为 v0.7 名义总衰减目标，须以实测校准。',45.72,162.56)
    s.note('J1 剩余 196 个逻辑接点见专页。',45.72,180.34)
    return s


def rf_contacts():
    s=Sheet('RF_Contacts','J1 SFCM 其余逻辑接点')
    s.note('J1  /  72 个 GND 全接地，124 个未用高速接点为 NC；A1 四个接点见高速环出页。',25.4,24.13,size=2.03)
    s.note('编号与信号方向按 OE Figure 12。键位与实物编号须在插接前核对。',25.4,32.385)
    for i,column in enumerate('ABCDEFGH'):
        col,row=i%4,i//4
        pins=s.part('J1','SFCM_OE_200',(48.26+col*95.25,57.15+row*87.63),unit=i+2,
                    spec='实际模块配对件及键位待确认。')
        s.note(f'OE 列 {column}',72.39+col*95.25,49.53+row*87.63)
        for pin,pt in pins.items():
            if HS[pin]=='GND':
                s.stub(pt,'GND',length=7.62,glob=True)
            else:
                s.nc(pt)
    return s


def management():
    s=Sheet('Management','J2 管理信号 / J4 外部适配器')
    s.note('J2 管理信号  /  按 OE Table 8',48.26,24.13,size=2.54)
    j=s.part('J2','SEAF_OE_40',(73.66,59.69),spec='已选底座订货号。模块端 lead style 和载板焊盘映射待确认。')
    h=s.part('J4','HTST_107_01_L_D',(259.08,54.61),val='IDC 2×7 管理口',
             spec='接外置电平适配和复位驱动。OE 断电时保持高阻。')
    for i,(pin,header,net) in enumerate(MGMT,11):
        a=j[pin]
        b=h[str(header)]
        r=s.part(f'R{i}','Config_0R',(152.40,a[1]),val='0 Ω',dnp=True,
                 spec=f'{net}，相关电气条件确认后才连接外置适配器。')
        s.named_wire(a,r['1'],'OE_'+net)
        s.stub(r['2'],'HOST_'+net)
        s.stub(b,'HOST_'+net,length=-22.86)
    for pin in ('J3','J4'):
        s.nc(j[pin])
    for pin in MANAGEMENT_GROUNDS:
        s.stub(h[str(pin)],'GND',length=-22.86,glob=True)
    s.note('OE 侧偏置 / 默认 DNP',294.64,39.37,size=2.03)
    for i, (ref, net, bias_rail) in enumerate(BIAS):
        bias = s.part(ref,'Optional_Bias',(345.44,59.69+i*15.24),val='10 kΩ',dnp=True,
                      spec=f'{net} 至 {bias_rail}。确认电平后才可装配。'
                           + (' R22 与 R23 互斥。' if net=='RSTN' else ''))
        s.stub(bias['1'],'OE_'+net,length=-30.48)
        s.stub(bias['2'],bias_rail,length=12.7,glob=True)
    s.note('R11–R23 默认 DNP。J4 适配器按已确认接口电气条件配置驱动、电平转换及所需偏置。',48.26,175.26)
    s.note('OE 断电时外置适配器须高阻。RSTN 按已确认时序拉低，满足释放条件后拉高。',48.26,184.15)
    s.note('R22 上拉对应复位释放，R23 下拉对应复位置位。两者互斥；出厂均不装，板上无固定复位态。',48.26,193.04)
    s.note('3.3 V 上拉须逐路核对电平与容限；INTN 须先查输出级。10 kΩ 为偏置候选。',48.26,201.93)
    s.note('Table 8 的 SPI_MOSO 按 Table 7 的 SPI_MISO 对应，SPI 启用前确认。Ccin、Ccout 置 NC。',48.26,210.82)
    return s


def power():
    s=Sheet('Power','J3 四轨外置供电 / J2 电源触点')
    s.note('外置可编程四轨  /  线束和返回地',31.75,24.13,size=2.54)
    h=s.part('J3','MiniFit_39281083',(53.34,58.42),val='Mini-Fit Jr. 2×4',
             spec='专用四轨线束入口。核对线序后接入外置电源。')
    for i,(pin,raw,rail,nominal,amps) in enumerate(RAILS,1):
        a=h[str(pin)]
        lk=s.part(f'LK{i}','Rail_Link_2512',(114.30,a[1]),val='0 Ω 分轨跳线',dnp=True,
                  spec=f'{rail} 默认断开；外置供电条件确认后才能安装。')
        s.named_wire(a,lk['1'],raw)
        b=(137.16,a[1])
        s.wire(lk['2'],b)
        s.label(rail,b,glob=True)
        s.part(f'#FLG0{i}','External_Power_Flag',b)
        s.note(f'{nominal} / {amps:.1f} A 最大负载',161.29,a[1])
        c=s.part(f'C{i+2}','Power_Bypass',(76.20,166.37+(i-1)*15.24),val='10 µF / 25 V',dnp=True,
                 spec=f'{rail} 去耦。确认 OE 去耦、浪涌和电源环路后再装。')
        s.stub(c['1'],rail,length=-19.05,glob=True)
        s.stub(c['2'],'GND',glob=True)
        tp=s.part(f'TP{i}','TestPoint',(148.59,c['1'][1]),val='测试端子',spec=f'{rail} 测量。')
        s.stub(tp['1'],rail,glob=True)
    for pin in range(5,9):
        s.stub(h[str(pin)],'GND',glob=True)
    tp=s.part('TP5','TestPoint',(148.59,227.33),val='测试端子',spec='公共参考地。')
    s.stub(tp['1'],'GND',glob=True)
    s.note('线束 1/5、2/6、3/7、4/8 分别为各轨和回流，同参考地。',31.75,242.57)
    s.note('LK1–LK4 默认断开。J3 外接电源须实现时序、限流与故障关断。',31.75,250.19)
    for i,column in enumerate('KMN',2):
        x=215.90+(i-2)*58.42
        pins=s.part('J2','SEAF_OE_40',(x,58.42),unit=i,
                    spec='已选底座订货号。模块端 lead style 和载板焊盘映射待确认。')
        s.note(f'OE 列 {column}',x+12.7,49.53,size=1.27)
        for pin,pt in pins.items():
            if LS[pin]=='NA':
                s.nc(pt)
            else:
                s.stub(pt,LS[pin],length=6.35,glob=True)
    for i,text in enumerate([
        'OE Table 9 的 Imax：3.3 V / 5.2 A，4.2 V / 2.7 A，1.2 V / 0.1 A，6 V / 0.3 A。',
        '4.2 V 三个接点均分达 0.90 A/针；正式配对件须复核降额、不均流及温升。',
        '4.2 V 轨按 Table 9 的 3.9–5.0 V 工作窗口。Table 1 绝对最大值为 5.5 V。',
        'NA 四针维持 NC，Table 8 未逐针给出 LPMODE 或反馈归属。',
        'C3–C6 每轨 10 µF，默认 DNP，待去耦、浪涌和外置电源环路确认。',
        '本板的断点为装配跳线。时序、限流及保护功能均在外置电源。',
    ]):
        s.note(text,206.375,120.65+9.525*i)
    return s


def main():
    validate_inputs()
    OUT.mkdir(parents=True,exist_ok=True)
    footprint = Path(LIB+'.pretty') / 'Vishay_WSL2512_Jumper.kicad_mod'
    (OUT / footprint.parent).mkdir(exist_ok=True)
    copyfile(OUT.with_name(PROJECT+'_R2') / footprint, OUT / footprint)
    for sheet in (overview(),rf(),rf_contacts(),management(),power()):
        sheet.write()
    symbol_lib=['(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")',
                *[defn.encode(False) for defn in DEFS.values()],')','']
    (OUT/f'{LIB}.kicad_sym').write_text('\n'.join(symbol_lib),encoding='utf-8')
    env_path='$'+'{KIPRJMOD}/'
    (OUT/'sym-lib-table').write_text(f'(sym_lib_table (version 7) (lib (name "{LIB}") (type "KiCad")'
                                    f' (uri "{env_path}{LIB}.kicad_sym") (options "") (descr "NPO 载板符号")) )\n',
                                    encoding='utf-8')
    (OUT/'fp-lib-table').write_text(f'(fp_lib_table (version 7) (lib (name "{LIB}") (type "KiCad")'
                                   f' (uri "{env_path}{LIB}.pretty") (options "") (descr "NPO 载板封装")) )\n',
                                   encoding='utf-8')
    (OUT/f'{PROJECT}.kicad_pro').write_text(json.dumps({'meta':{'filename':f'{PROJECT}.kicad_pro','version':1}},
                                                        indent=2)+'\n',encoding='utf-8')
    print(OUT)


if __name__=='__main__':
    main()
