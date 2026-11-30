"""Render and validate the D0 review package with KiCad 10."""
import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

import fitz


WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[1]
OUT = ROOT/'output/pcb/NPO_Carrier_R4_PCB_D0'
KICAD = Path('C:/Program Files/KiCad/10.0')
BOARD = OUT/'NPO_Carrier.kicad_pcb'
TYPES = {'.kicad_pcb','.kicad_pro','.kicad_sch','.kicad_mod','.kicad_sym','.png'}


def cli(*args):
    env = os.environ.copy()
    env.update(KICAD_CONFIG_HOME=str(WORK/'peer_v01/config'),
               KICAD_DOCUMENTS_HOME=str(WORK/'peer_v01/documents'),
               KICAD10_SYMBOL_DIR=str(KICAD/'share/kicad/symbols'),
               KICAD10_FOOTPRINT_DIR=str(KICAD/'share/kicad/footprints'))
    result = subprocess.run([str(KICAD/'bin/kicad-cli.exe'),*map(str,args),str(BOARD)],
                            env=env,cwd=OUT,capture_output=True,text=True,encoding='utf-8',errors='replace')
    if result.returncode:
        raise RuntimeError(result.stderr)
    print(result.stdout,flush=True)


def preview():
    drawing = WORK/'d0-top.svg'
    cli('pcb','export','svg','--mode-single','--fit-page-to-board','--exclude-drawing-sheet',
        '--layers','F.Cu,F.Fab,F.SilkS,User.Drawings,Edge.Cuts','-o',drawing)
    svg = re.sub(r'width="[0-9.]+mm" height="[0-9.]+mm" viewBox="[^"]+"',
                 'width="112mm" height="90mm" viewBox="-8 -6 112 90"',drawing.read_text(encoding='utf-8'),count=1)
    for old,new in {'#F2EDA1':'#1D513B','#AFAFAF':'#52709A','#C2C2C2':'#5D707F',
                    '#C83434':'#B9423F','#D0D2CD':'#203040'}.items():
        svg = svg.replace(old,new)
    with fitz.open(stream=svg.encode(),filetype='svg') as doc:
        doc[0].get_pixmap(matrix=fitz.Matrix(5.3,5.3),alpha=False).save(OUT/'NPO_Carrier_R4_PCB_D0_top.png')


def pack():
    report = WORK/'d0-drc.json'
    cli('pcb','drc','--schematic-parity','--format','json','-o',report)
    drc = json.loads(report.read_text(encoding='utf-8'))
    assert not drc['violations'] and len(drc['unconnected_items'])==40 and len(drc['schematic_parity'])==199
    files = sorted(p for p in OUT.rglob('*') if p.is_file() and
                   (p.name in ('fp-lib-table','sym-lib-table','README.md') or p.suffix in TYPES))
    archive = OUT.with_suffix('.zip')
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for file in files:
            z.write(file,file.relative_to(OUT.parent).as_posix())
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(z.read(file.relative_to(OUT.parent).as_posix())==file.read_bytes() for file in files)
    print(archive,len(files),archive.stat().st_size)


if __name__=='__main__':
    preview()
    pack()
