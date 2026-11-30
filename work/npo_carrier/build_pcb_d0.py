"""Generate the editable, provisional R4 external-supply placement board."""
import csv
from pathlib import Path
import re
from shutil import copyfile
import xml.etree.ElementTree as ET

import pcbnew as pcb


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'output/schematic/NPO_Carrier_R4'
OUT = ROOT/'output/pcb/NPO_Carrier_R4_PCB_D0'
LOCAL_LIB = 'R4_PCB_D0'
PRETTY = OUT/(LOCAL_LIB+'.pretty')
STOCK = Path('C:/Program Files/KiCad/10.0/share/kicad/footprints')
WIDTH, HEIGHT = 96.0, 77.0
OFFSET = (40, 40)
CPX_POSITION = (24, 31)
SEAF_DELTA = 24.717-8.270
BOARD = OUT/'NPO_Carrier.kicad_pcb'
STOCK_CAP = 'Capacitor_SMD:C_1206_3216Metric'
STOCK_TP = 'TestPoint:TestPoint_Keystone_5019_Miniature'

MECHANICAL = {
    'J1': 'SFCM_08x08_MECH_ONLY',
    'J2': 'SEAF8_10x4_MECH_ONLY',
    **{f'J{i}': 'Samtec_185_EL_RESERVE_NO_COPPER' for i in range(5,9)},
}
EDGE_PORTS = {'J7': ('IN P', 16), 'J8': ('IN N', 32),
              'J5': ('OUT P', 48), 'J6': ('OUT N', 64)}


def xy(x, y):
    return pcb.VECTOR2I(pcb.FromMM(x),pcb.FromMM(y))


def absxy(x, y):
    return xy(x+OFFSET[0],y+OFFSET[1])


def placeholder(name, bounds, desc, *, edge_shell=False):
    x0,y0,x1,y1 = bounds
    if edge_shell:
        markers = ''' (fp_rect (start -5.2 -6.35) (end 0 6.35)
   (stroke (width 0.16) (type dash)) (fill none) (layer "Dwgs.User"))
 (fp_line (start 0 0) (end 1.5 0) (stroke (width 0.16) (type solid)) (layer "F.Fab"))
'''
    else:
        markers = ''' (fp_line (start -0.9 0) (end 0.9 0) (stroke (width 0.12) (type solid)) (layer "F.Fab"))
 (fp_line (start 0 -0.9) (end 0 0.9) (stroke (width 0.12) (type solid)) (layer "F.Fab"))
'''
    s = f'''(footprint "{name}"
 (version 20241229) (generator "pcbnew") (layer "F.Cu")
 (descr "{desc}") (attr smd)
 (property "Reference" "REF**" (at 0 {y0-0.9}) (layer "F.SilkS")
   (effects (font (size 0.9 0.9) (thickness 0.14))))
 (property "Value" "{name}" (at 0 {y1+1.6}) (layer "F.Fab")
   (effects (font (size 0.75 0.75) (thickness 0.12)) (hide yes)))
 (fp_rect (start {x0} {y0}) (end {x1} {y1})
   (stroke (width 0.16) (type solid)) (fill none) (layer "F.Fab"))
{markers.rstrip()}
)
'''
    (PRETTY/(name+'.kicad_mod')).write_text(s,encoding='utf-8')


def prepare_project(components, fit):
    PRETTY.mkdir(parents=True,exist_ok=True)
    placeholder(MECHANICAL['J1'],(-7.35,-8.23,7.35,8.23),'DEMO body only, no CPX pads')
    placeholder(MECHANICAL['J2'],(-6.92,-2.90,6.92,2.90),'DEMO body envelope only; verify actual mating')
    placeholder(MECHANICAL['J5'],(0.20,-6.35,8.5,6.35),
                'Inside clamp area and dashed outside shell, illustrative, no RF launch',edge_shell=True)
    assignments = {}
    for ref in fit:
        if ref in MECHANICAL:
            assignments[ref] = f'{LOCAL_LIB}:{MECHANICAL[ref]}'
            continue
        original = components[ref].findtext('footprint')
        if ref.startswith('TP'):
            original = STOCK_TP
        elif ref in ('C3','C4','C5','C6'):
            original = STOCK_CAP
        lib,name = original.split(':')
        directory = SOURCE/'NPO_Carrier.pretty' if lib=='NPO_Carrier' else STOCK/(lib+'.pretty')
        source = directory/(name+'.kicad_mod')
        copyfile(source,PRETTY/source.name)
        assignments[ref] = f'{LOCAL_LIB}:{name}'
    for file in sorted(SOURCE.glob('*.kicad_sch')):
        txt = file.read_text(encoding='utf-8')
        def symbol(match):
            instance = match[0]
            ref = re.search(r'^[(]property "Reference" "([^"]+)"',instance,re.M)[1]
            if ref in assignments:
                instance = re.sub(r'^[(]property "Footprint" "[^"]*"',f'(property "Footprint" "{assignments[ref]}"',
                                  instance,count=1,flags=re.M)
                if ref in EXT_JUMPERS:
                    instance = instance.replace('(dnp yes)','(dnp no)',1)
            elif ref in components:
                instance = instance.replace('(on_board yes)','(on_board no)',1)
                instance = re.sub(r'^[(]property "Footprint" "[^"]*"', '(property "Footprint" ""',
                                  instance,count=1,flags=re.M)
            return instance
        updated = re.sub(r'^[(]symbol [(]lib_id.*?^[)]$',symbol,txt,flags=re.M|re.S)
        if file.name=='NPO_Carrier.kicad_sch':
            updated = updated.replace('R4  /  外置四轨首件 + 可选 12 V 板载供电与监测',
                                       'R4 PCB D0  /  外置四轨布局初稿')
            for old,new in (
                ('出厂 LK1–LK8 全开，Buck 与 INA226 选件 DNP。','本 PCB 副本采用 R4 外置四轨装配。'),
                ('板载模式只装 LK5–LK8，接 J9 12 V 与 J10 时序。','板载 Buck 与 INA226 仅保留源图，排除于 D0 PCB。'),
                ('两组跳线禁止同时装，切换须断电。','J1 / J2 与 J5–J8 在 PCB 内为机械占位。'),
                ('J11 是监测专口，J4 是 OE 控制口。','J4 连接 OE 管理适配器。'),
            ):
                updated = updated.replace(old,new)
        # The external-mode instance properties are the only schematic electrical-drawing changes.
        (OUT/file.name).write_text(updated,encoding='utf-8')
    for filename in ('NPO_Carrier.kicad_sym','NPO_Carrier.kicad_pro','sym-lib-table'):
        copyfile(SOURCE/filename,OUT/filename)
    (OUT/'fp-lib-table').write_text(
        '(fp_lib_table (version 7) (lib (name "'+LOCAL_LIB+'") (type "KiCad") '
        '(uri "${KIPRJMOD}/'+LOCAL_LIB+'.pretty") (options "") (descr "R4 D0 footprint set")))\n',
        encoding='utf-8',
    )
    return assignments


EXT_JUMPERS = {f'LK{i}' for i in range(1,5)}


def rect(board, bounds, layer):
    obj = pcb.PCB_SHAPE(board)
    obj.SetShape(pcb.SHAPE_T_RECT)
    obj.SetStart(absxy(*bounds[:2]))
    obj.SetEnd(absxy(*bounds[2:]))
    obj.SetLayer(layer)
    obj.SetWidth(pcb.FromMM(0.12))
    board.Add(obj)


def circle(board, location, radius):
    obj = pcb.PCB_SHAPE(board)
    obj.SetShape(pcb.SHAPE_T_CIRCLE)
    obj.SetStart(absxy(*location))
    obj.SetEnd(absxy(location[0]+radius,location[1]))
    obj.SetLayer(pcb.Dwgs_User)
    obj.SetWidth(pcb.FromMM(0.15))
    board.Add(obj)


def note(board,value,point,size=0.95,layer=pcb.Dwgs_User):
    t = pcb.PCB_TEXT(board)
    t.SetText(value)
    t.SetTextSize(xy(size,size))
    t.SetTextThickness(pcb.FromMM(size*0.15))
    t.SetHorizJustify(pcb.GR_TEXT_H_ALIGN_LEFT)
    t.SetLayer(layer)
    t.SetPosition(absxy(*point))
    board.Add(t)


def placement():
    locations = {
        'J1': (*CPX_POSITION,0),'J2':(CPX_POSITION[0],CPX_POSITION[1]+SEAF_DELTA,0),
        'J3': (74,20,0),'J4': (77,46,0),
        **{ref:(0,y,0) for ref,(_,y) in EDGE_PORTS.items()},
        'C1':(13.5,26.5,0),'C2':(13.5,28.5,0),'C7':(13.5,38,0),'C8':(13.5,40,0),
    }
    for i in range(4):
        locations[f'LK{i+1}'] = (74+4.2*i,9+2*(i%2),90)
        locations[f'C{i+3}'] = (44,37+5*i,0)
    for i in range(5):
        locations[f'TP{i+1}'] = (51,37+5*i,0)
        locations[f'R{i+19}'] = (69,44+4.5*i,0)
    for i in range(8):
        locations[f'R{i+11}'] = (58+5*(i//4),44+4.5*(i%4),0)
    return locations


def build_board(components, pads_to_net, assignments, fit):
    pos=placement()
    assert pos.keys()==assignments.keys()
    board=pcb.BOARD()
    board.SetFileName(str(BOARD))
    board.SetCopperLayerCount(6)
    board.GetDesignSettings().SetBoardThickness(pcb.FromMM(1.6))
    rect(board,(0,0,WIDTH,HEIGHT),pcb.Edge_Cuts)
    rect(board,(16.25,22.75,31.75,50.35),pcb.Dwgs_User)
    rect(board,(15,50.35,33,HEIGHT),pcb.Dwgs_User)
    for loc in ((6,5),(91,5),(6,73),(91,73)):
        circle(board,loc,1.6)
    note(board,'R4 PCB D0 - LAYOUT ONLY - DO NOT FABRICATE',(17,4),1.15,pcb.F_SilkS)
    note(board,'A1 top-layer routing study',(10,13),0.8)
    note(board,'OE envelope / DEMO datum',(17,21),0.78)
    note(board,'SFCM: 200-pin copper pending',(32,28.0),0.74)
    note(board,'SEAF8 pad map',(32,45.5),0.74)
    note(board,'Optical exit reserve',(16,73),0.8)
    note(board,'J3 input and rail links',(72,2.3),0.82)
    note(board,'OE rail caps / sense points',(41,33),0.80)
    note(board,'OE management / bias',(57,39),0.80)
    note(board,'Drawn holes are position studies',(70,72),0.72)
    for ref,(role,y) in EDGE_PORTS.items():
        note(board,f'{ref}  {role}',(1,y-7.4),0.83)
    note(board,'Coax shells extend past the left edge',(37,10),0.87)
    note(board,'Dashed: outside shell | Solid: PCB clamp area',(37,12.1),0.76)
    net_objects={}
    footprints={}
    for ref in pos:
        x,y,rot=pos[ref]
        fp=pcb.FootprintLoad(str(PRETTY),assignments[ref].split(':',1)[1])
        assert fp is not None,ref
        fp.SetFPIDAsString(assignments[ref])
        fp.SetReference(ref)
        fp.SetValue(components[ref].findtext('value'))
        fp.SetPosition(absxy(x,y))
        fp.SetOrientationDegrees(rot)
        fp.SetDNP(ref not in fit)
        for key in ('Manufacturer','MPN','装配备注','Datasheet','Description'):
            value=components[ref].findtext(f'./fields/field[@name="{key}"]')
            if value:
                fp.SetField(key,value)
                fp.GetField(key).SetVisible(False)
        if ref in ('C1','C2','C7','C8'):
            fp.SetLocalClearance(pcb.FromMM(0.18))
        path=components[ref].find('sheetpath').get('tstamps').rstrip('/')
        unit_uuids=components[ref].findtext('tstamps').split()
        fp.SetPath(pcb.KIID_PATH(f'{path}/{unit_uuids[0]}'))
        fp.Value().SetVisible(False)
        if ref in EDGE_PORTS:
            fp.Reference().SetVisible(False)
        elif ref in MECHANICAL:
            fp.Reference().SetLayer(pcb.Dwgs_User)
            fp.Reference().SetPosition(absxy(x+1.5,y-1.3))
        elif ref.startswith(('TP','LK','R','C')):
            fp.Reference().SetTextSize(xy(.85,.85))
            if ref.startswith('LK'):
                fp.Reference().SetLayer(pcb.Dwgs_User)
                fp.Reference().SetTextAngleDegrees(0)
                fp.Reference().SetPosition(absxy(x,y-4.5))
        board.Add(fp)
        footprints[ref]=fp
        copper_pads=set()
        for pad in fp.Pads():
            pin=pad.GetNumber()
            if not pin:
                continue
            copper_pads.add(pin)
            name=pads_to_net[(ref,pin)]
            if name not in net_objects:
                info=pcb.NETINFO_ITEM(board,name)
                board.Add(info)
                net_objects[name]=info
            pad.SetNet(net_objects[name])
        expected={pin for part,pin in pads_to_net if part==ref}
        assert copper_pads==(set() if ref in MECHANICAL else expected),(ref,copper_pads,expected)
    for i,width in enumerate((1.6,1.3,.40,.60),1):
        source=next(pad for pad in footprints['J3'].Pads() if pad.GetNumber()==str(i))
        link=next(pad for pad in footprints[f'LK{i}'].Pads() if pad.GetNumber()=='1')
        assert source.GetNetname()==link.GetNetname()
        a,b=source.GetPosition(),link.GetPosition()
        assert a.x==b.x and b.y<a.y
        trace=pcb.PCB_TRACK(board)
        trace.SetStart(a)
        trace.SetEnd(b)
        trace.SetWidth(pcb.FromMM(width))
        trace.SetLayer(pcb.F_Cu)
        trace.SetNet(net_objects[source.GetNetname()])
        board.Add(trace)
    assert pcb.SaveBoard(str(BOARD),board)


def main():
    net=ET.parse(ROOT/'work/npo_carrier/r4-netlist.xml')
    components={item.get('ref'):item for item in net.findall('./components/comp')}
    pads_to_net={(node.get('ref'),node.get('pin')):n.get('name')
                 for n in net.findall('./nets/net') for node in n.findall('node')}
    retained={ref for ref,c in components.items()
              if c.find('./property[@name="Sheetfile"]').get('value') in
              ('RF.kicad_sch','RF_Contacts.kicad_sch','Management.kicad_sch','Power.kicad_sch')}
    with (SOURCE/'NPO_Carrier_R4_BOM.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    fit={row['RefDes'] for row in rows if row['外置四轨']=='装'}
    assert len(retained)==38 and len(fit)==19 and fit<=retained
    assignments=prepare_project(components,retained)
    build_board(components,pads_to_net,assignments,fit)
    print(BOARD)


if __name__=='__main__':
    main()
