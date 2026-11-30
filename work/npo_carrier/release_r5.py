"""导出、逐针复核并打包 NPO Carrier R5 原理图交接工程。"""
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import re
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
import zlib

import fitz
import olefile

import build_kicad as r3
import build_r5 as r5
from check_r3 import parse_nets

WORK = Path(__file__).resolve().parent
RUNTIME = WORK/'kicad-runtime'
ROOT = r3.ROOT
OUT = r5.OUT
PROJECT = r5.PROJECT
PDF = f'{PROJECT}.pdf'
NETLIST = f'{PROJECT}.net.xml'
ERC = f'{PROJECT}_ERC.json'
BOM = f'{PROJECT}_BOM.csv'
DESIGN = 'FMC_NPO_底座板原理图_R5_设计说明.md'
J1_REVIEW = 'FMC_NPO_R5_J1_SFCM资料核对.md'
J1_CAD_NAME = f'NR-{r3.SFCM_MPN}'
J1_CAD = ROOT/'docs'/f'{J1_CAD_NAME}.IntLib'
J1_PRINT = ROOT/'docs/SFCM-XX-XX-XX-XX-VT-X-XX-footprint.pdf'
J1_PRELIMINARY = 'J1_PRELIMINARY.pretty'
J1_STEP_MODEL = b'SFCM-XX-XX-XX-XX-VT-X-X-XX-ASM_08x08'
STEP_ASSEMBLY = ROOT/'docs/CPX DEMO Application ASM.STEP'
REFERENCE_FILES = (
    ROOT/'docs/CPX DEMO Application ASM.STEP',
    ROOT/'docs/Samtec_CPX_Specification_r2.1.2(1).pdf',
    ROOT/'tmp/samtec/seaf8-xx-05.0-xxx-xx-x-x-xx-footprint.pdf',
    J1_PRINT,
    J1_CAD,
)
EXPECTED_DNP = ({f'R{i}' for i in range(11,37)} | {f'LK{i}' for i in range(1,5)}
                | {f'C{i}' for i in range(1,7)})
TBD_PARTS = {'C1','C2','C7','C8','R19','R20','R21','R22','R23','R35','R36'}
PLACEHOLDERS = {'J1':r3.SFCM_MPN,'J2':r3.SEAF8_MPN,**{f'J{i}':r5.COAX for i in range(5,9)}}
CSV_LABELS = ('RefDes','Value','MPN','Footprint','默认装配','关联 OID','封装状态','备注')


def run_kicad(project, *args):
    env = os.environ.copy()
    env.update(KICAD_CONFIG_HOME=str(WORK/'kicad-config'),
               KICAD_DOCUMENTS_HOME=str(WORK/'kicad-documents'),
               KICAD9_SYMBOL_DIR=str(RUNTIME/'share/kicad/symbols'))
    result = subprocess.run([str(RUNTIME/'bin/kicad-cli.exe'),*map(str,args)],
                            cwd=project,env=env,capture_output=True,text=True,
                            encoding='utf-8',errors='replace')
    if result.returncode:
        raise RuntimeError(result.stdout+result.stderr)
    print(result.stdout,end='')


def cli(project, *args):
    run_kicad(project,'sch',*args,project/f'{PROJECT}.kicad_sch')


def j1_reference_pads(module):
    rows = re.findall(r'\(pad "([^"]+)" smd \w+\s+\(at ([-.\d]+) ([-.\d]+)',module)
    counts = Counter(pin for pin,_,_ in rows)
    extras = {p for group in ('AB','CD','EF','GH') for p in (f'{group}{i}' for i in range(1,10))}
    extras |= {f'{group}{i}' for group in ('BC','DE','FG') for i in (1,2)}
    extras |= {'P1','P2','P3','P4'}
    assert set(counts) == r3.HS.keys() | extras
    assert counts=={**dict.fromkeys(counts,1),'P1':2}
    coords = {pin:(float(x),float(y)) for pin,x,y in rows}
    for row,y in zip('ABCDEFGH',(6.315,4.485,2.715,0.885,-0.885,-2.715,-4.485,-6.315)):
        assert all(coords[f'{row}{i}']==(6.0-(i-1)*0.5,y) for i in range(1,26))
    return set(counts)


def step_has_j1_model():
    """IntLib carries no 3D body; the socket solid lives in the CPX assembly."""
    tail = b''
    with STEP_ASSEMBLY.open('rb') as handle:
        while chunk := handle.read(1 << 20):
            if J1_STEP_MODEL in tail + chunk:
                return True
            tail = chunk[-(len(J1_STEP_MODEL) - 1):]
    return False


def import_j1_reference(refs):
    """从原始 Altium 库逐针核对并导出独立的原型参考封装。"""
    with fitz.open(J1_PRINT) as pdf:
        first = ' '.join(pdf[0].get_text().split())
        assert len(pdf)==7 and 'NOT RELEASED FOR PRODUCTION' in first
        assert 'SFCM-DP-08-08-01-VT-X-XX' in pdf[3].get_text()
        assert '4MIL STENCIL LAYOUT' in pdf[6].get_text()
    with TemporaryDirectory(prefix='r5-j1-import-',dir=WORK) as name:
        work = Path(name)
        with olefile.OleFileIO(J1_CAD) as lib:
            extracted = {}
            for kind in ('PCBLib','SchLib'):
                data = lib.openstream([kind,f'0.{kind.lower()}']).read()
                assert data[0] == 2
                extracted[kind] = work/f'{J1_CAD_NAME}.{kind}'
                extracted[kind].write_bytes(zlib.decompress(data[1:]))
        with olefile.OleFileIO(extracted['PCBLib']) as lib:
            for kind in ('Models','ModelsNoEmbed'):
                assert lib.openstream(['Library',kind,'Header']).read()==b'\0'*4
        assert step_has_j1_model()
        converted = work/J1_PRELIMINARY
        symbol = work/'vendor.kicad_sym'
        run_kicad(work,'fp','upgrade','--force','-o',converted,extracted['PCBLib'])
        run_kicad(work,'sym','upgrade','--force','-o',symbol,extracted['SchLib'])
        footprint = converted/f'{J1_CAD_NAME}.kicad_mod'
        data = footprint.read_text(encoding='utf-8')
        assert '(model ' not in data
        pins = re.findall(r'\(number "([^"]+)"',symbol.read_text(encoding='utf-8'))
        assert len(pins)==len(set(pins))==246 and set(pins)==j1_reference_pads(data)
        # 提示随独立封装保留，铜、阻焊和钢网几何沿用转换结果。
        data = data.replace('(layer "F.Cu")',
            '(layer "F.Cu")\n\t(descr "Samtec Rev.10 prototype reference. NOT RELEASED FOR PRODUCTION.")',1)
        target = refs/J1_PRELIMINARY/footprint.name
        target.parent.mkdir(exist_ok=True)
        target.write_text(data,encoding='utf-8')


def export_bom():
    fields = ('Reference','Value','MPN','Footprint','${DNP}','OID','封装状态','装配备注')
    source = WORK/'r5-bom-native.csv'
    cli(OUT,'export','bom','--fields',','.join(fields),'--labels',','.join(CSV_LABELS),'-o',source)
    with source.open(encoding='utf-8-sig',newline='') as handle:
        reader = csv.DictReader(handle)
        assert tuple(reader.fieldnames) == CSV_LABELS
        rows = list(reader)
    for row in rows:
        ref = row['RefDes']
        dnp = row['默认装配']
        assert dnp in ('','DNP')
        row['默认装配'] = ('DNP' if dnp else 'PCB 测试焊盘' if ref.startswith('TP')
                       else '装配（MPN 待定）' if ref in {'C7','C8'} else '装配')
        if not row['封装状态']:
            row['封装状态'] = ('0201 候选 / OID-2 待冻结' if ref in {'C1','C2','C7','C8'}
                           else '项目库已提供')
    with (OUT/BOM).open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=CSV_LABELS)
        writer.writeheader()
        writer.writerows(rows)


def export_reports(project, netlist, erc):
    cli(project,'erc','--format','json','--exit-code-violations','-o',erc)
    cli(project,'export','netlist','--format','kicadxml','-o',netlist)


def expect_pin_tables(pins):
    rf_names = {pin:r3.HS[pin][:-1]+'_'+port[-1] for pin,_,port in r3.RF}
    controls = {pin:'OE_'+signal for pin,_,signal in r5.MGMT}
    for ref,table in (('J1',r3.HS),('J2',r3.LS)):
        assert {pin for part,pin in pins if part==ref} == table.keys()
        for pin,fn in table.items():
            net,pin_function,pin_type = pins[ref,pin]
            assert fn==pin_function, (ref,pin,fn,pin_function)
            if ref=='J1' and pin in rf_names:
                assert net.endswith('/'+rf_names[pin]), (pin,net)
            elif ref=='J2' and pin in controls:
                assert net.endswith('/'+controls[pin]), (pin,net)
            elif ref=='J2' and pin in r5.NA:
                assert net.endswith('/OE_NA_'+pin) and pin_type=='passive', (pin,net,pin_type)
            elif fn=='GND' or fn.startswith('VCC_'):
                assert net==fn, (ref,pin,net)
            else:
                assert net.startswith('unconnected-') and 'no_connect' in pin_type, (ref,pin,net,pin_type)


def expect_connections(nets, pins):
    def name(ref, pin):
        return pins[ref,str(pin)][0]

    for (pin,jack,port),cap in zip(r3.RF,('C7','C8','C1','C2')):
        assert nets[name('J1',pin)] == {('J1',pin),(cap,'1')}
        assert name(jack,1).endswith('/RF_'+port)
        assert nets[name(jack,1)] == {(cap,'2'),(jack,'1')}
        assert name(jack,2)=='GND'
    for i,(pin,raw,rail,_,_) in enumerate(r3.RAILS,1):
        lk,cap = f'LK{i}',f'C{i+2}'
        raw_net = name('J3',pin)
        assert raw_net.endswith('/'+raw)
        assert nets[raw_net] == {('J3',str(pin)),(lk,'1'),(f'TP{i+5}','1')}
        expect = {(lk,'2'),(cap,'1'),(f'TP{i}','1'),(f'TP{i+9}','1')}
        expect |= {('J2',p) for p,s in r3.LS.items() if s==rail}
        expect |= {('R24','1')} if rail=='VCC_3P3' else {('R25','1')} if rail=='VCC_1P2' else set()
        assert nets[rail]==expect,(rail,nets[rail]^expect)
        assert name(cap,2)==name('J3',pin+4)=='GND'
    assert name('TP5',1)=='GND'

    esd = {host:(f'U{i}',str(p))
           for i,group in enumerate(r5.ESD_GROUPS,1) for host,p in zip(group,r5.ESD_CHANNELS)}
    biases = {'J1':{'R19'},'J2':{'R20'},'J6':{'R21'},'J5':{'R22','R23'},'J9':{'R35','R36'}}
    for index,(oe,host,_) in enumerate(r5.MGMT,11):
        r = f'R{index}'
        assert nets[name('J2',oe)] == {('J2',oe),(r,'1')} | {(b,'1') for b in biases.get(oe,())}
        assert name('J4',host).endswith('/'+r5.HOST[host])
        assert nets[name('J4',host)] == {('J4',str(host)),(r,'2'),esd[host]}
    assert all(name('J4',pin)=='GND' for pin in r5.J4_GNDS)
    assert name('J4',13).endswith('/HOST_VIO_EXT')
    assert nets[name('J4',13)] == {('J4','13'),('R26','1')}
    via_vio = {f'R{i}' for i in range(19,23)} | {'R24','R25','R26','R27','R29','R31','R33','R35'}
    assert nets['VIO_PU'] == {(r,'2') for r in via_vio}
    assert all(name(r,2)=='GND' for r in ('R23','R28','R30','R32','R34','R36'))
    for i,pin in enumerate(r5.NA):
        expected = {('J2',pin),(f'R{27+2*i}','1'),(f'R{28+2*i}','1'),(f'TP{14+i}','1')}
        assert nets[name('J2',pin)]==expected, (pin,expected)
    for ref in ('U1','U2'):
        assert all(name(ref,p)=='GND' for p in r5.ESD_GROUND)
        assert all(pins[ref,str(p)][2]=='no_connect' for p in r5.ESD_NC)
    expected_nc = {(ref,pin) for ref,table in (('J1',r3.HS),('J2',r3.LS))
                   for pin in table if ((ref=='J1' and table[pin]!='GND' and pin not in r3.ACTIVE_PINS)
                                        or (ref=='J2' and pin in {'J3','J4'}))}
    expected_nc |= {(u,str(p)) for u in ('U1','U2') for p in r5.ESD_NC}
    assert {(ref,pin) for (ref,pin),(name,_,kind) in pins.items() if 'no_connect' in kind} == expected_nc
    assert {next(iter(nodes)) for nodes in nets.values() if len(nodes)==1} == expected_nc


def expect_bom(project, parts, part_pins):
    with (project/BOM).open(encoding='utf-8-sig',newline='') as handle:
        reader = csv.DictReader(handle)
        assert tuple(reader.fieldnames)==CSV_LABELS
        rows = list(reader)
    assert len(rows)==len(parts)==65 and {row['RefDes'] for row in rows} == parts.keys()
    for row in rows:
        ref = row['RefDes']
        part = parts[ref]
        field = {f.get('name'):f.text for f in part.findall('./fields/field')}
        assert all(row[key].strip() for key in CSV_LABELS if key!='关联 OID'), row
        assert row['Value']==part.findtext('value')
        assert row['Footprint']==part.findtext('footprint')
        assert row['MPN']==field['MPN'] and row['备注']==field['装配备注']
        assert row['关联 OID']==(field.get('OID') or '')
        dnp = part.find('./property[@name="dnp"]') is not None
        assert dnp==(ref in EXPECTED_DNP)==(row['默认装配']=='DNP')
        assert (row['MPN']=='TBD_MPN')==(ref in TBD_PARTS)
        assert (ref in PLACEHOLDERS)==row['Footprint'].startswith(f'{r5.PENDING}:')
        library,footprint = row['Footprint'].split(':')
        mod = (project/f'{library}.pretty'/f'{footprint}.kicad_mod').read_text(encoding='utf-8')
        if ref in PLACEHOLDERS:
            assert footprint==PLACEHOLDERS[ref] and row['关联 OID']=='OID-5'
            assert '(pad ' not in mod and 'NO PADS' in mod and 'TBD' in row['封装状态']
        else:
            pads = set(re.findall(r'\(pad "([^"]+)"',mod))
            assert pads==part_pins[ref], (ref,footprint,pads,part_pins[ref])
    assert Counter(row['默认装配'] for row in rows)=={
        'DNP':36,'PCB 测试焊盘':17,'装配':10,'装配（MPN 待定）':2}
    assert {row['RefDes'] for row in rows if row['默认装配']=='装配（MPN 待定）'}=={'C7','C8'}
    assert parts['U1'].findtext('footprint') == parts['U2'].findtext('footprint') == f'{r5.LIB}:{r5.ESD_FOOTPRINT}'
    for i in range(1,5):
        assert parts[f'LK{i}'].findtext('./fields/field[@name="MPN"]')=='WSL251200000ZEA9'


def verify(project, net, erc):
    report = json.loads(erc.read_text(encoding='utf-8'))
    assert report['kicad_version'].startswith('9.0.'), report.keys()
    assert len(report['sheets'])==5 and all(not s['violations'] for s in report['sheets'])
    tree = ET.parse(net)
    parts = {p.get('ref'):p for p in tree.findall('./components/comp')}
    groups = {'J':range(1,9),'C':range(1,9),'R':range(11,37),'LK':range(1,5),'U':range(1,3),'TP':range(1,18)}
    assert parts.keys()=={prefix+str(i) for prefix,seq in groups.items() for i in seq}
    assert all(part.findtext('footprint','').strip() for part in parts.values())
    nets,pins = parse_nets(tree)
    assert len(nets)==173
    part_pins = {}
    for ref,part in parts.items():
        library = part.find('libsource').get('part')
        pin_nodes = tree.findall(f'./libparts/libpart[@part="{library}"]/pins/pin')
        part_pins[ref] = {pin.get('num') for pin in pin_nodes}
        assert part_pins[ref] == {p for r,p in pins if r==ref},ref
    expect_pin_tables(pins)
    expect_connections(nets,pins)
    expect_bom(project,parts,part_pins)
    reference = project/'references'/J1_PRELIMINARY/f'{J1_CAD_NAME}.kicad_mod'
    data = reference.read_text(encoding='utf-8')
    assert 'NOT RELEASED FOR PRODUCTION' in data and j1_reference_pads(data) >= part_pins['J1']
    assert not list(project.rglob('*.kicad_pcb'))
    with fitz.open(project/PDF) as doc:
        assert len(doc)==5
        assert all('Rev: R5' in page.get_text() and f'Id: {i}/5' in page.get_text()
                   for i,page in enumerate(doc,1))
        assert all(f'[OID-{i}]' in doc[0].get_text() for i in range(1,6))
    return len(nets),len(parts)


def digest(file):
    with file.open('rb') as handle:
        return hashlib.file_digest(handle,'sha256').hexdigest()


def release():
    r5.main()
    refs = OUT/'references'
    refs.mkdir(exist_ok=True)
    for file in REFERENCE_FILES:
        copyfile(file,refs/file.name)
        assert digest(file)==digest(refs/file.name)
    import_j1_reference(refs)
    copyfile(ROOT/'docs'/DESIGN,OUT/DESIGN)
    copyfile(ROOT/'docs'/J1_REVIEW,OUT/J1_REVIEW)
    export_reports(OUT,OUT/NETLIST,OUT/ERC)
    cli(OUT,'export','pdf','--default-font','Microsoft YaHei','--no-background-color','-o',OUT/PDF)
    export_bom()
    nets,parts = verify(OUT,OUT/NETLIST,OUT/ERC)

    with TemporaryDirectory(prefix='verify-r5-',dir=WORK) as path:
        scratch = Path(path)
        archive = OUT.with_suffix('.zip')
        qa = OUT/'R5_验证记录.md'
        qa.write_text(
            '# R5 交接核查\n\n'
            f'- KiCad 9.0.8 原理图 ERC 0 error / 0 warning，{nets} 个网络，五页 PDF。\n'
            f'- {parts} 个 BOM 位号，36 个 DNP，17 个裸铜测试点。空封装 0，待正式绘图索引 6 个。\n'
            '- J1 200 针、J2 40 针与逻辑针表逐针相符。134 个单节点为有意 NC，其他网络至少两端。\n'
            '- J1 Rev.10 原型参考核对 246 个焊盘号，其中 200 个对应原理图，46 个为附加号。量产封装仍待签核。\n'
            '- J1 IntLib 无内嵌 3D；插座实体在 CPX DEMO 装配体（SFCM 08x08），独立单件待 Samtec 提供。\n'
            '- A1、四轨、上下游测试点、三选一 VIO_PU、J9、四个 NA 和八路 ESD 均核对独立网表端点。\n'
            '- 从 ZIP 解包后再次导出 ERC 与网表，通过相同核查。OID-1 至 OID-5 仍按设计说明关闭。\n\n'
            '## 机械参考 SHA-256\n\n' + '\n'.join(
                f'- `{digest(refs/file.name)}`  `references/{file.name}`' for file in REFERENCE_FILES)
            + '\n',encoding='utf-8')
        files = sorted(file for file in OUT.rglob('*') if file.is_file())
        candidate = scratch/archive.name
        with ZipFile(candidate,'w',compression=ZIP_DEFLATED,compresslevel=6) as bundle:
            for file in files:
                bundle.write(file,file.relative_to(OUT.parent).as_posix())
        with ZipFile(candidate) as bundle:
            assert bundle.testzip() is None
            assert set(bundle.namelist())=={file.relative_to(OUT.parent).as_posix() for file in files}
            bundle.extractall(scratch)
        unpacked = scratch/PROJECT
        net,erc = scratch/NETLIST,scratch/ERC
        export_reports(unpacked,net,erc)
        assert parse_nets(ET.parse(net))==parse_nets(ET.parse(OUT/NETLIST))
        assert verify(unpacked,net,erc)==(nets,parts)
        candidate.replace(archive)
    print(f'{nets} nets / {parts} BOM rows / 240 CPX pins / ERC 0 / PDF 5 pages')
    print(archive)


if __name__=='__main__':
    release()
