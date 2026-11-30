"""导出 R4、核对所有位号与网表，并验证解压后的实际交付件。"""
from collections import Counter
import csv
import json
import os
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
import xml.etree.ElementTree as ET

import fitz

from build_r4 import OUT, main as build
from check_r3 import check_oe_pins, parse_nets


WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[1]
RUNTIME = WORK/'kicad-runtime'
PDF = 'NPO_Carrier_R4.pdf'
BOM = 'NPO_Carrier_R4_BOM.csv'
EXT = {f'LK{i}' for i in range(1,5)}
ACTIVE_LINKS = {f'LK{i}' for i in range(5,9)}
DOCS = tuple(f'FMC_NPO_底座板原理图_R4_{s}.md' for s in ('设计说明','审核意见'))


def cli(project, *args):
    env = os.environ.copy()
    env.update(KICAD_CONFIG_HOME=str(WORK/'kicad-config'),
               KICAD_DOCUMENTS_HOME=str(WORK/'kicad-documents'),
               KICAD9_SYMBOL_DIR=str(RUNTIME/'share/kicad/symbols'))
    cmd = [str(RUNTIME/'bin/kicad-cli.exe'), 'sch', *map(str,args),
           str(project/'NPO_Carrier.kicad_sch')]
    result = subprocess.run(cmd, cwd=project,env=env,capture_output=True,text=True,
                            encoding='utf-8',errors='replace')
    print(result.stdout,end='')
    if result.returncode:
        raise RuntimeError(result.stdout+result.stderr)


def build_exports():
    build()
    cli(OUT,'erc','--format','json','--exit-code-violations','-o',WORK/'r4-erc.json')
    cli(OUT,'export','netlist','--format','kicadxml','-o',WORK/'r4-netlist.xml')
    cli(OUT,'export','bom','--fields','Reference,Value,Manufacturer,MPN,${DNP},装配备注',
        '--labels','RefDes,Value,Manufacturer,MPN,DNP,备注','-o',OUT/BOM)
    cli(OUT,'export','pdf','--default-font','Microsoft YaHei','--no-background-color','-o',OUT/PDF)
    base_refs = set(components(ET.parse(WORK/'r3-netlist.xml')))
    with (OUT/BOM).open(encoding='utf-8-sig',newline='') as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    modes = ['外置四轨','板载台架','板载接OE']
    for row in rows:
        ref = row['RefDes']
        assert row['DNP'] in ('','DNP')
        installed = row['DNP']==''
        row['DNP'] = 'NO' if installed else 'YES'
        board = (installed and ref!='J3') or ref not in base_refs
        row.update(zip(modes,('装' if installed or ref in EXT else 'DNP',
                              '装' if board and ref not in ACTIVE_LINKS else 'DNP',
                              '装' if board and ref!='J12' else 'DNP')))
    with (OUT/BOM).open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.DictWriter(handle,fieldnames=[*fields,*modes])
        writer.writeheader()
        writer.writerows(rows)
    with fitz.open(OUT/PDF) as doc:
        for i,page in enumerate(doc,1):
            page.get_pixmap(matrix=fitz.Matrix(1.15,1.15),alpha=False).save(WORK/f'r4-page-{i}.png')


def components(netlist):
    return {x.attrib['ref']:x for x in netlist.findall('./components/comp')}


def fields(element):
    return (element.findtext('value'),
            *(element.findtext(f'./fields/field[@name="{k}"]') for k in ('Manufacturer','MPN','装配备注')),
            element.find('./property[@name="dnp"]') is not None)


def check_sources(netlist, package):
    base = ET.parse(WORK/'r3-netlist.xml')
    base_parts = components(base)
    parts = components(netlist)
    assert len(parts)==117 and len(base_parts)==38
    assert all(fields(parts[r])==fields(c) for r,c in base_parts.items())
    base_nets,p3 = parse_nets(base)
    nets,pins = parse_nets(netlist)
    assert len(nets)==206
    check_oe_pins(pins)
    assert all(pins[p][0].rsplit('/',1)[-1]==n.rsplit('/',1)[-1] and pins[p][1:]==(func,kind)
               for p,(n,func,kind) in p3.items())
    assert {frozenset(x for x in nodes if x in p3) for nodes in nets.values() if nodes.intersection(p3)} == {
        frozenset(nodes) for nodes in base_nets.values()}

    def n(ref,pin):
        return pins[ref,str(pin)][0]

    repeated = {'PM_SCL':(5,'R61',3),'PM_SDA':(4,'R62',5),'PM_ALERT_N':(3,'R63',7)}
    for name,(port,pullup,header) in repeated.items():
        full_name = n('J11',header)
        assert full_name.endswith('/'+name)
        assert nets[full_name]=={(f'U{i}',str(port)) for i in range(5,9)} | {(pullup,'2'),('J11',str(header))}
        assert n(pullup,1)=='PM_3P3'
    assert n('J11',1)=='PM_3P3'
    addresses = []
    for i,rail in enumerate(('3P3','4P2','1P2','6')):
        m,l,sh = f'U{i+5}',f'LK{i+5}',f'R{65+i}'
        regulator = f'U{i+1}'
        ext = f'LK{i+1}'
        raw,sense,target = f'BK_{rail}_RAW',f'BK_{rail}_SENSE',f'VCC_{rail}'
        assert n(regulator,16 if i==0 else 5)==f'EN_{rail}'
        assert n('J10',(1,3,4,5)[i])==f'EN_{rail}'
        pull_down = ('R32','R43','R47','R51')[i]
        assert n(pull_down,1)==f'EN_{rail}' and n(pull_down,2)=='GND'
        assert n(f'L{i+1}',2)==n(m,10)==n(sh,1)==raw
        assert n(m,8)==n(m,9)==n(sh,2)==n(l,1)==sense
        assert n('J12',i+1)==sense and n('J12',i+5)=='GND'
        assert n(l,2)==n(ext,2)==target and n(ext,1)==f'/外置四轨与 SEAF 电源脚/EXT_{rail}'
        assert n(m,6)=='PM_3P3' and n(m,7)=='GND'
        assert n(m,1) in {'GND','PM_3P3'} and n(m,2) in {'GND','PM_3P3'}
        addresses.append(0x40+4*(n(m,1)=='PM_3P3')+(n(m,2)=='PM_3P3'))
    assert addresses==[0x40,0x41,0x44,0x45]
    assert n('J12',9)==n('J12',10)=='GND'
    assert n('F1',1).endswith('/12V_RAW') and n('J9',1)==n('F1',1)
    assert n('F1',2)=='BUCK_12V' and n('J9',2)=='GND'
    assert n('Q1',1)==n('Q1',5)==n('Q1',6)==n('L1',1)==n('U1',11)
    assert n('Q1',7)==n('Q1',8)=='BUCK_12V' and n('Q1',3)=='GND'
    assert n('Q1',2)==n('U1',12) and n('Q1',4)==n('U1',8)

    with (package/BOM).open(encoding='utf-8-sig',newline='') as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows)==len(parts) and {r['RefDes'] for r in rows}==parts.keys()
    assert Counter(r['DNP'] for r in rows)=={'YES':102,'NO':15}
    for row in rows:
        ref = row['RefDes']
        data = tuple(row[k] for k in ('Value','Manufacturer','MPN','备注'))
        assert all(data) and (*data,row['DNP']=='YES')==fields(parts[ref]),row
    for mode,fitted in (('外置四轨',EXT),('板载台架',set()),('板载接OE',ACTIVE_LINKS)):
        assert {r['RefDes'] for r in rows if r[mode]=='装' and r['RefDes'] in EXT|ACTIVE_LINKS}==fitted
        assert sum(r[mode]=='装' for r in rows)=={'外置四轨':19,'板载台架':89,'板载接OE':92}[mode]
        assert next(r[mode] for r in rows if r['RefDes']=='J12')==('装' if mode=='板载台架' else 'DNP')
    return len(nets),len(parts)


def verify(project, net, erc):
    report = json.loads(erc.read_text(encoding='utf-8'))
    assert len(report['sheets'])==8 and all(not s['violations'] for s in report['sheets'])
    nets,parts = check_sources(ET.parse(net),project)
    with fitz.open(project/PDF) as doc:
        assert len(doc)==8
        assert all('Rev: R4' in page.get_text() and f'Id: {i}/8' in page.get_text()
                   for i,page in enumerate(doc,1))
    print(f'ERC 0 / {nets} nets / {parts} BOM rows / 240 pin maps / PDF 8 pages')


def pack():
    verify(OUT,WORK/'r4-netlist.xml',WORK/'r4-erc.json')
    for name in DOCS:
        copyfile(ROOT/'docs'/name,OUT/name)
    files = sorted(p for p in OUT.rglob('*') if p.is_file())
    assert len(files)==18, files
    archive = OUT.with_suffix('.zip')
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for file in files:
            z.write(file,file.relative_to(OUT.parent).as_posix())
    with TemporaryDirectory(prefix='verify-r4-',dir=WORK) as d:
        scratch = Path(d)
        with ZipFile(archive) as z:
            assert z.testzip() is None
            assert set(z.namelist())=={f.relative_to(OUT.parent).as_posix() for f in files}
            z.extractall(scratch)
        project = scratch/OUT.name
        net,erc = scratch/'r4.xml',scratch/'r4-erc.json'
        cli(project,'erc','--format','json','--exit-code-violations','-o',erc)
        cli(project,'export','netlist','--format','kicadxml','-o',net)
        verify(project,net,erc)
    print(archive)
