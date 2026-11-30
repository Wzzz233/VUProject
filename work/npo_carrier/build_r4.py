"""把队友 v0.1 的四路 Buck 与 INA226 拓扑并入 R3 原理图。"""
from dataclasses import replace
from shutil import copyfile

import build_kicad as base
from build_kicad import Definition, Pin, Sheet, Unit, connector, polyline, two_pin, xy


base.REVISION = 'R4'
base.DATE = '2026-11-27'
base.OUT = base.OUT.with_name('NPO_Carrier_R4')
OUT = base.OUT
GND = 'GND'
VIN = 'BUCK_12V'
MON = 'PM_3P3'
ISL = 'https://www.renesas.com/en/document/dst/isl8117-datasheet'
TPS = 'https://www.ti.com/lit/ds/symlink/tps56339.pdf'
INA = 'https://www.ti.com/lit/ds/symlink/ina226.pdf'
COIL = 'https://www.coilcraft.com/en-us/products/power/shielded-inductors/'


def device(name, ref, left, right, manufacturer, mpn, datasheet, *, width=25.4, pitch=5.08, desc=''):
    pins = []
    for sign, side in ((-1, left), (1, right)):
        pins.extend(Pin(str(num), label, sign*(width/2+2.54), i*pitch,
                        0 if sign<0 else 180, kind)
                    for i,(num,label,kind) in enumerate(side))
    size = (max(len(left),len(right))-1)*pitch+2.54
    body = (f'(rectangle (start {xy(-width/2,2.54)}) (end {xy(width/2,-size)}) '
            '(stroke (width 0.254) (type default)) (fill (type background)))')
    return Definition(name, ref, (Unit(tuple(pins),(body,)),), datasheet=datasheet,
                      description=desc,manufacturer=manufacturer,mpn=mpn)


def passive_pins(rows):
    return [(n,label,'passive') for n,label in rows]


def install_definitions():
    defs = base.DEFS
    for name, ref, label, mpn, width, pins, maker in (
        ('Active_12V','J','12 V','0039281023',17.78,['12V_RAW','GND'],'Molex'),
        ('Active_EN','J','时序接口','HTST-103-01-L-D',20.32,
         ['EN_3P3','GND','EN_4P2','EN_1P2','EN_6','PG_3P3'],'Samtec'),
        ('Active_Monitor','J','监测接口','HTST-104-01-L-D',20.32,
         ['PM_3P3','GND','PM_SCL','GND','PM_SDA','GND','PM_ALERT_N','GND'],'Samtec'),
        ('Active_Load','J','假负载输出','0039281103',20.32,
         ['OUT_3P3','OUT_4P2','OUT_1P2','OUT_6','GND','GND','GND','GND','GND','GND'],'Molex'),
    ):
        url = (f'https://www.samtec.com/products/{mpn.lower()}' if maker=='Samtec' else
               f'https://www.molex.com/en-us/products/part-detail/{mpn}')
        defs[name] = Definition(name,ref,(connector(list(enumerate(pins,1)),side='right',
                                                   width=width,pitch=3.81 if name=='Active_Load' else 5.08),),
                                datasheet=url,description=label,manufacturer=maker,mpn=mpn)
    defs['ISL8117'] = device(
        'ISL8117','U',[(14,'VIN','power_in'),(16,'EN','input'),(4,'RT','passive'),
                      (5,'SS/TRK','passive'),(6,'FB','input'),(15,'EXTBIAS','power_in'),
                      (2,'MOD/SYNC','input'),(17,'SGND/EP','power_in'),(7,'PGND','power_in')],
        [(13,'BOOT','passive'),(12,'UGATE','output'),(11,'PHASE','passive'),(10,'ISEN','input'),
         (9,'VCC5V','power_out'),(8,'LGATE/OCS','output'),(3,'PGOOD','open_collector'),
         (1,'CLKOUT','output')],'Renesas','ISL8117FRZ',ISL,width=30.48)
    defs['TPS56339'] = device(
        'TPS56339','U',[(3,'VIN','power_in'),(5,'EN','input'),(1,'GND','power_in')],
        [(6,'BOOT','passive'),(2,'SW','passive'),(4,'FB','input')],
        'Texas Instruments','TPS56339DDCR',TPS)
    defs['Dual_FET'] = device(
        'Dual_FET','Q',passive_pins([(2,'G1'),(4,'G2'),(3,'S2')]),
        passive_pins([(7,'D1'),(8,'D1'),(1,'S1'),(5,'D2'),(6,'D2')]),
        'Nexperia','BUK9K17-60EX','https://www.nexperia.com/product/BUK9K17-60E',
        desc='双 N 沟道。Q1A 高边 D1→VIN、S1→SW。Q1B 低边 D2→SW、S2→GND。')
    defs['INA226'] = device(
        'INA226','U',[(10,'IN+','input'),(9,'IN−','input'),(8,'VBUS','input'),
                     (6,'VS','power_in'),(7,'GND','power_in')],
        [(5,'SCL','input'),(4,'SDA','bidirectional'),(3,'ALERT','open_collector'),
         (1,'A1','input'),(2,'A0','input')],'Texas Instruments','INA226AIDGSR',INA)
    specs = {
        'F5A': ('F','fuse','Littelfuse','0451005.MRL','5 A / 125 V','https://www.littelfuse.com/products/fuses-overcurrent-protection/fuses/surface-mount-fuses/451'),
        'L3u3': ('L','inductor','Coilcraft','XAL7030-332MEC','3.3 µH',COIL),
        'L6u8': ('L','inductor','Coilcraft','XAL7030-682MEC','6.8 µH',COIL),
        'L1u8': ('L','inductor','Coilcraft','XGL6060-182MEC','1.8 µH',COIL),
        'C22u': ('C','capacitor','Murata','GRM32ER71E226KE15L','22 µF / 25 V',''),
        'C10u': ('C','capacitor','Murata','GRM31CR71E106KA12L','10 µF / 25 V',''),
        'C0u22': ('C','capacitor','Murata','GRM188R71E224KA88D','220 nF / 25 V',''),
        'C100n': ('C','capacitor','Murata','GRM188R71H104KA93D','100 nF / 50 V',''),
        'C47n': ('C','capacitor','Murata','GRM188R71H473KA61D','47 nF / 50 V',''),
        'C220p': ('C','capacitor','Murata','GRM1885C1H221JA01D','220 pF / 50 V',''),
        'C100u': ('C','polar','Panasonic','EEHZA1E101XP','100 µF / 25 V',''),
        'Shunt10m': ('R','resistor','Vishay','WSL2512R0100FEA','10 mΩ',
                     'https://www.vishay.com/docs/30100/wsl.pdf'),
    }
    for ohms,value,code in (
        ('2','2 Ω','2R'),('5r1','5.1 Ω','5R1'),('30','30 Ω','30R'),
        ('3k','3 kΩ','3K'),('4k7','4.7 kΩ','4K7'),('10k','10 kΩ','10K'),
        ('11k','11 kΩ','11K'),('49k9','49.9 kΩ','49K9'),('76k8','76.8 kΩ','76K8'),
        ('42k2','42.2 kΩ','42K2'),('64k9','64.9 kΩ','64K9'),('4k99','4.99 kΩ','4K99'),
    ):
        specs['R'+ohms] = ('R','resistor','Yageo',f'RC0603FR-07{code}L',value,'')
    for key,(ref,shape,maker,mpn,value,url) in specs.items():
        d = two_pin(key,ref,shape='capacitor' if shape in ('capacitor','polar') else 'resistor',
                    description=value,datasheet=url,manufacturer=maker,mpn=mpn)
        if shape=='polar':
            unit = d.units[0]
            plus = (polyline([(-3.30,1.90),(-2.05,1.90)]),
                    polyline([(-2.675,1.275),(-2.675,2.525)]))
            d = replace(d,units=(Unit(unit.pins,unit.graphics+plus),))
        elif shape=='inductor':
            unit = d.units[0]
            coils = tuple(f'(arc (start {xy(i*1.27,0)}) (mid {xy(i*1.27+0.635,0.635)}) '
                          f'(end {xy((i+1)*1.27,0)}) (stroke (width 0.254) (type default)) '
                          '(fill (type none)))' for i in range(-2,2))
            d = replace(d,units=(Unit(unit.pins,coils),))
        elif shape=='fuse':
            unit = d.units[0]
            d = replace(d,units=(Unit(unit.pins,unit.graphics+(polyline([(-2.54,0),(2.54,0)]),)),))
        defs[key] = d


class ActiveSheet(Sheet):
    """主动供电块默认整组不装。"""
    def part(self, ref, variant, point, *, dnp=True, spec='', **kwargs):
        return super().part(ref,variant,point,dnp=dnp,
                            spec=spec or '板载供电选件，首件默认不装。',**kwargs)

    def component(self, ref, variant, nets, x, y, *, value=None, spec=''):
        pins = self.part(ref,variant,(x,y),val=value or base.DEFS[variant].description,spec=spec)
        assert set(pins)=={'1','2'}
        for pin,name,sign in zip(('1','2'),nets,(-1,1)):
            self.connect(pins[pin],name,sign)

    def connect(self, point, name, sign):
        bus = name in GLOBALS or name.startswith(('BK_','EN_','EXT_','VCC_'))
        edge = (round(point[0]+17.78*sign,4),point[1])
        self.wire(point,edge)
        self.label(name,edge,glob=bus,
                   align='right' if bus and sign<0 else 'left')

    def ic(self, ref, key, x, y, nets, *, value=None, spec=''):
        definition = base.DEFS[key]
        points = self.part(ref,key,(x,y),val=value,spec=spec)
        assert points.keys()=={str(n) for n in nets}, (ref,points,nets)
        unit = definition.units[0]
        for pin in unit.pins:
            point = points[pin.num]
            net = nets[int(pin.num)]
            if net:
                self.connect(point,net,1 if pin.x>0 else -1)
            else:
                self.nc(point)

    def test(self, ref, x, y, net):
        pin = self.part(ref,'TestPoint',(x,y),val=net,spec=f'{net} 调试测点。')['1']
        self.connect(pin,net,1)

    def flag(self, x, y, net, number):
        p = self.part(f'#FLG1{number:02d}','External_Power_Flag',(x,y),dnp=False)['1']
        self.connect(p,net,1)


GLOBALS = {GND,VIN,MON,'PG_3P3'}


def overview():
    s = Sheet(base.PROJECT,'NPO 底座板 / R4 工程首页')
    s.note('NPO 底座板  /  A1 调试载板',25.4,20.32,size=3.05)
    s.note('R4  /  外置四轨首件 + 可选 12 V 板载供电与监测',25.4,34.29,size=2.03)
    for i,(key,title) in enumerate((
        ('RF','A1 高速环出'),('RF_Contacts','SFCM 其余触点'),
        ('Management','低速管理'),('Power','外置四轨与 SEAF 电源脚'),
        ('Buck33','板载 12 V 输入 / 3.3 V'),('BuckAux','板载 4.2 V / 1.2 V / 6 V'),
        ('Monitor','四轨采样与供电选择'),
    )):
        s.subsheet(key,title,25.4+114.3*(i//4),55.88+41.91*(i%4),str(i+2))
    for i,line in enumerate((
        '出厂 LK1–LK8 全开，Buck 与 INA226 选件 DNP。',
        '外置模式只装 LK1–LK4，接 J3 四轨。',
        '板载模式只装 LK5–LK8，接 J9 12 V 与 J10 时序。',
        '两组跳线禁止同时装，切换须断电。',
        'J11 是监测专口，J4 是 OE 控制口。',
        'A14/A15 为 HRX，E14/E15 为 HTX，P/N 同序。',
        'OE Fig. 11 顶视高低速首针均在左上。',
        'CPX Fig. 4 载板视图高速 A1 右下，低速 A01 右。',
        'A–D 输出 / E–H 输入，按 CPX -T 逻辑排列。',
        '低速物理 A/B/C/D 对照 OE J/K/M/N，须实物复核。',
        '连接器、电源和 A1 的放行项见设计说明。',
    )):
        s.note(line,260.35,58.42+10.16*i,size=1.70)
    return s


def buck33():
    s = ActiveSheet('Buck33','板载 12 V 输入和 3.3 V 降压')
    s.note('板载供电选件  /  12 V 输入与 3.3 V 降压',25.4,20.32,size=2.54)
    s.note('全页默认 DNP。保持 LK5–LK8 断开，先以限流 12 V 和假负载验证。',25.4,30.48)
    s.ic('J9','Active_12V',33.02,54.61,{1:'12V_RAW',2:GND},value='12 V IN')
    s.component('F1','F5A',('12V_RAW',VIN),101.60,54.61,spec='12 V 输入保险丝，按浪涌和 I²t 校验。')
    s.flag(149.86,54.61,VIN,1)
    s.flag(149.86,66.04,GND,4)
    s.ic('J10','Active_EN',33.02,97.79,
         dict(enumerate(('EN_3P3',GND,'EN_4P2','EN_1P2','EN_6','PG_3P3'),1)),value='时序接口 2×3')
    s.ic('U1','ISL8117',163.83,100.33,{
        1:None,2:GND,3:'PG_3P3',4:'RT33',5:'SS33',6:'FB33',7:GND,8:'LG33',9:'DRV5',
        10:'ISEN33',11:'SW33',12:'UG33',13:'BOOT33',14:'VIN33',15:GND,16:'EN_3P3',17:GND,
    })
    s.ic('Q1','Dual_FET',270.51,110.49,
         {1:'SW33',2:'UG33',3:GND,4:'LG33',5:'SW33',6:'SW33',7:VIN,8:VIN})
    s.component('L1','L3u3',('SW33','BK_3P3_RAW'),355.60,110.49)
    s.test('TP10',351.79,127,'BK_3P3_RAW')
    xvals=(48.26,134.62,220.98,307.34)
    data = (
        ('C11','C22u',(VIN,GND)),('C12','C22u',(VIN,GND)),('R31','R2',(VIN,'VIN33')),
        ('C13','C100n',('VIN33',GND)),('R32','R10k',('EN_3P3',GND)),
        ('R33','R76k8',('RT33',GND)),('C14','C47n',('SS33',GND)),('R34','R3k',('SW33','ISEN33')),
        ('R35','R10k',('LG33',GND)),('C15','C10u',('DRV5',GND)),('R36','R5r1',('BOOT33','BT33')),
        ('C16','C0u22',('BT33','SW33')),('R37','R49k9',('BK_3P3_RAW','FB33')),
        ('R38','R11k',('FB33',GND)),('C17','C220p',('BK_3P3_RAW','FB33')),
        ('C18','C100u',('BK_3P3_RAW',GND)),('C19','C100u',('BK_3P3_RAW',GND)),
    )
    for i,(ref,key,nets) in enumerate(data):
        s.component(ref,key,nets,xvals[i%4],163.83+(i//4)*15.24)
    s.flag(361.95,163.83,'VIN33',2)
    s.note('J10 EN 为 3.3 V 推挽，高有效。上电前保持低，断开控制器时由 10 kΩ 下拉。',25.4,248.92)
    s.note('PG_3P3 开漏，由时序控制器上拉。PG 门限仍需用 OE 工作电压窗口复核。',25.4,257.81)
    return s


def aux():
    s = ActiveSheet('BuckAux','板载 4.2 V / 1.2 V / 6 V 降压')
    s.note('板载供电选件  /  三路独立使能',25.4,20.32,size=2.54)
    for row,(rail,nom,amps,rkey,lkey) in enumerate((
        ('4P2','4.2 V','2.7 A','R42k2','L6u8'),
        ('1P2','1.2 V','0.1 A','R4k99','L1u8'),
        ('6','6.0 V','0.3 A','R64k9','L6u8'),
    )):
        y=58.42+72.39*row
        fb,sw,boot,bt=(f'{a}{rail}' for a in ('FB','SW','BOOT','BT'))
        raw,enable=f'BK_{rail}_RAW',f'EN_{rail}'
        r=41+4*row
        c=21+4*row
        s.note(f'{nom}  /  OE Imax {amps}  /  默认整组 DNP',25.4,y-20.32,size=1.78)
        s.ic(f'U{row+2}','TPS56339',55.88,y,{1:GND,2:sw,3:VIN,4:fb,5:enable,6:boot})
        for i,(ref,key,nets) in enumerate((
            (f'L{row+2}',lkey,(sw,raw)),(f'R{r}',rkey,(raw,fb)),(f'R{r+1}','R10k',(fb,GND)),
            (f'R{r+2}','R10k',(enable,GND)),(f'C{c}','C22u',(VIN,GND)),
            (f'C{c+1}','C22u',(raw,GND)),(f'C{c+2}','C22u',(raw,GND)),
            (f'R{r+3}','R30',(boot,bt)),(f'C{c+3}','C100n',(bt,sw)),
        )):
            s.component(ref,key,nets,(130.81,217.17,303.53)[i%3],y+16.51*(i//3))
    s.note('4.2 V 与 6 V 的板载支路为固定标称试验版。需要调压时用 J3 外置模式。',25.4,250.19)
    s.note('按 TI 的有效输出容量与环路要求核对 L、C。4.2 V / 2.7 A 需做温升与瞬态测试。',25.4,259.08)
    return s


def monitor():
    s = ActiveSheet('Monitor','四轨电流监测 / 板载供电断点')
    s.note('四轨监测  /  板载供电选件',25.4,20.32,size=2.54)
    s.ic('J11','Active_Monitor',33.02,50.80,
         dict(enumerate((MON,GND,'PM_SCL',GND,'PM_SDA',GND,'PM_ALERT_N',GND),1)),value='监测接口 2×4')
    s.flag(78.74,101.60,MON,3)
    for i,net in enumerate(('PM_SCL','PM_SDA','PM_ALERT_N')):
        s.component(f'R{61+i}','R4k7',(MON,net),44.45,127+15.24*i)
    s.ic('J12','Active_Load',33.02,181.61,
         dict(enumerate(('BK_3P3_SENSE','BK_4P2_SENSE','BK_1P2_SENSE','BK_6_SENSE',
                         GND,GND,GND,GND,GND,GND),1)),value='假负载输出 2×5',
         spec='板载台架专用输出，勿外加电源。接 OE 的装配保持 DNP。')
    for i,rail in enumerate(('3P3','4P2','1P2','6')):
        x=142.24+153.67*(i%2)
        y=54.61+90.17*(i//2)
        raw,sense=f'BK_{rail}_RAW',f'BK_{rail}_SENSE'
        addr1,addr0=(MON if i&2 else GND),(MON if i&1 else GND)
        address=(0x40,0x41,0x44,0x45)[i]
        s.note(f'VCC_{rail}  /  INA226 0x{address:02X}',x-22.86,y-13.97,size=1.78)
        s.ic(f'U{5+i}','INA226',x,y,
             {10:raw,9:sense,8:sense,6:MON,7:GND,5:'PM_SCL',4:'PM_SDA',3:'PM_ALERT_N',
              1:addr1,2:addr0},spec=f'板载支路监测，I²C 七位地址 0x{address:02X}。')
        s.component(f'R{65+i}','Shunt10m',(raw,sense),x,y+33.02,
                    spec='10 mΩ 高侧分流，两端分别给 IN+ / IN−。')
        s.component(f'LK{5+i}','Rail_Link_2512',(sense,f'VCC_{rail}'),x,y+48.26,
                    value='0 Ω 板载跳线',spec=f'板载供电 {rail}；外置模式保持断开。')
        s.component(f'C{41+i}','C100n',(MON,GND),x+76.2,y+33.02)
        s.test(f'TP{6+i}',x+76.2,y+48.26,sense)
    s.note('J11.1 由监测适配器提供 3.3 V。监测总线与 J4 的 OE I²C 分开。',25.4,226.06)
    s.note('J12 只接假负载，TP6–TP9 用于测压。PM_ALERT_N 为四路开漏线与。',25.4,234.95)
    s.note('LK1–LK4 外置，LK5–LK8 板载。两组禁止同时装，切换前断电。',25.4,243.84)
    s.note('10 mΩ 分流：5.2 A 下降约 52 mV，约 0.27 W。其余各轨按实际负载复核。',25.4,250.19)
    return s


def power_with_selector_note():
    s=base.power()
    changes = {
        'C3–C6 每轨 10 µF，默认 DNP，待去耦、浪涌和外置电源环路确认。':
            'C3–C6 每轨 10 µF，默认 DNP，核对所选电源环路与 OE 浪涌后再装。',
        '本板的断点为装配跳线。时序、限流及保护功能均在外置电源。':
            '外置模式用 LK1–LK4；板载模式用 LK5–LK8。两组跳线禁止同时装。',
    }
    for i,record in enumerate(s.records):
        for old,new in changes.items():
            record=record.replace(old,new)
        s.records[i]=record
    return s


def main():
    base.validate_inputs()
    install_definitions()
    OUT.mkdir(parents=True,exist_ok=True)
    r3=OUT.with_name('NPO_Carrier_R3')
    for name in ('sym-lib-table','fp-lib-table','NPO_Carrier.kicad_pro',
                 'NPO_Carrier.pretty/Vishay_WSL2512_Jumper.kicad_mod'):
        path=OUT/name
        path.parent.mkdir(exist_ok=True)
        copyfile(r3/name,path)
    for sheet in (overview(),base.rf(),base.rf_contacts(),base.management(),
                  power_with_selector_note(),buck33(),aux(),monitor()):
        sheet.write()
    lines=['(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")']
    lines.extend(d.encode(False) for d in base.DEFS.values())
    (OUT/'NPO_Carrier.kicad_sym').write_text('\n'.join([*lines,')','']),encoding='utf-8')
    print(OUT)


if __name__=='__main__':
    main()
