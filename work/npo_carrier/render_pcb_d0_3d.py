"""Create an isolated KiCad 3D review copy of the R4 D0 board."""
from pathlib import Path
from math import cos, sin, tau
import os
import re
from shutil import copyfile
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED


WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[1]
PCB = ROOT/'output/pcb'
SOURCE = PCB/'NPO_Carrier_R4_PCB_D0/NPO_Carrier.kicad_pcb'
NAME = 'NPO_Carrier_R4_PCB_D0_3D'
OUT = PCB/NAME
MODELS = OUT/'models'
REVIEW_BOARD = OUT/(NAME+'.kicad_pcb')
KICAD = Path('C:/Program Files/KiCad/10.0')
STOCK = KICAD/'share/kicad/3dmodels'
VRML_MM = 2.54

GRAY = (.52,.56,.62)
STEEL = (.70,.73,.78)
BLACK = (.12,.14,.17)
GOLD = (.73,.49,.17)
SOCKET = (.27,.24,.38)


def values(numbers,scale=1):
    return ' '.join(f'{value/scale:.5f}' for value in numbers)


def shape(kind,point,color,*,metal=False):
    appearance = ('Appearance { material Material { '
                  f'diffuseColor {values(color)} '
                  f'specularColor {"0.7 0.7 0.7" if metal else "0.15 0.15 0.15"} '
                  f'shininess {0.58 if metal else 0.24} }} }}')
    return (f'Transform {{ translation {values(point,VRML_MM)} children [ '
            f'Shape {{ appearance {appearance} geometry {kind} }} ] }}')


def box(point,size,color,*,metal=False):
    return shape(f'Box {{ size {values(size,VRML_MM)} }}',point,color,metal=metal)


def cylinder(point,radius,length,color,*,axis='x',metal=True):
    count = 36
    coords = []
    for axial in (-length/2,length/2):
        for i in range(count):
            u,v = radius*cos(tau*i/count),radius*sin(tau*i/count)
            coords.append((axial,u,v) if axis=='x' else (u,v,axial))
    faces = [list(reversed(range(count))),list(range(count,2*count))]
    for i in range(count):
        j = (i+1)%count
        faces.append([i,j,count+j,count+i])
    vertices = ', '.join(values(xyz,VRML_MM) for xyz in coords)
    indices = ', '.join(' '.join(map(str,face))+' -1' for face in faces)
    mesh = (f'IndexedFaceSet {{ coord Coordinate {{ point [ {vertices} ] }} '
            f'coordIndex [ {indices} ] creaseAngle 0.32 }}')
    return shape(mesh,point,color,metal=metal)


def model(name,primitives):
    (MODELS/name).write_text('#VRML V2.0 utf8\n'+'\n'.join(primitives)+'\n',encoding='utf-8')
    return name


def build_models():
    MODELS.mkdir(parents=True,exist_ok=True)
    j1 = [box((0,0,2.80),(14.70,16.46,5.60),SOCKET),
          box((0,0,5.95),(13.95,15.70,.70),BLACK)]
    j1.extend(box((0,1.85*(i-3.5),6.60),(12.30,0.76,0.60),(.37,.34,.48)) for i in range(8))
    j2 = [box((0,0,1.80),(13.84,5.8,3.60),SOCKET),
          box((0,0,3.75),(12.9,5.10,.30),BLACK)]
    j2.extend(box((0,d*2.4,4.05),(12.9,.45,.55),SOCKET) for d in (-1,1))
    coax = [
        box((4.35,0,1.17),(8.30,11.40,2.34),STEEL,metal=True),
        box((2.45,0,-2.04),(4.50,10.9,0.62),GRAY,metal=True),
        cylinder((-2.43,0,2.32),3.43,5.16,STEEL),
        cylinder((-4.88,0,2.32),3.56,.60,GRAY),
        cylinder((-5.189,0,2.32),2.52,.04,BLACK,metal=False),
        cylinder((-5.213,0,2.32),.55,.05,GOLD),
    ]
    coax.extend(cylinder((-4.8+i*.62,0,2.32),3.54,.19,GRAY) for i in range(7))
    coax.extend(cylinder((5.5,d*3.8,2.45),1.12,.28,GRAY,axis='z') for d in (-1,1))
    shroud = [
        box((6.30,-2.75,.72),(17.40,10.0,1.44),(.87,.86,.79)),
        box((6.30,1.91,4.85),(17.40,.72,8.7),(.87,.86,.79)),
        box((6.30,-7.41,4.85),(17.40,.72,8.7),(.87,.86,.79)),
        box((-2.04,-2.75,4.85),(.72,8.60,8.7),(.87,.86,.79)),
        box((14.64,-2.75,4.85),(.72,8.60,8.7),(.87,.86,.79)),
    ]
    shroud.extend(box((i*4.2,j,3.40),(.91,.91,5.4),STEEL,metal=True)
                   for i in range(4) for j in (0,-5.5))
    jumper = [box((0,0,.40),(6.35,3.18,.58),(.72,.48,.22),metal=True)]
    jumper.extend(box((x,0,.31),(1.17,3.18,.54),STEEL,metal=True) for x in (-2.59,2.59))
    probe = [
        box((0,0,.16),(3.0,1.6,.30),STEEL,metal=True),
        box((-1.02,0,.58),(.22,.43,.90),STEEL,metal=True),
        box((1.02,0,.58),(.22,.43,.90),STEEL,metal=True),
        box((0,0,.99),(2.17,.43,.26),STEEL,metal=True),
    ]
    return {
        'J1': model('J1_SFCM_envelope.wrl',j1),
        'J2': model('J2_SEAF8_envelope.wrl',j2),
        **dict.fromkeys(('J5','J6','J7','J8'),model('J5-J8_edge_coax_envelope.wrl',coax)),
        'J3': model('J3_mini_fit_shroud_preview.wrl',shroud),
        **{f'LK{i}':model('WSL2512_jumper_preview.wrl',jumper) for i in (1,)},
        **dict.fromkeys(('TP1','TP2','TP3','TP4','TP5'),model('TP1-TP5_loop_preview.wrl',probe)),
    }


BLOCK = re.compile(r'^\t[(]footprint [\s\S]*?^\t[)]$',re.M)
NATIVE_MODEL = re.compile(r'^\t\t[(]model [\s\S]*?^\t\t[)]\n',re.M)


def make_review_board():
    models = build_models()
    models.update({f'LK{i}':models['LK1'] for i in (2,3,4)})
    rendered = []

    def rewrite(match):
        block = match[0]
        ref = re.search(r'[(]property "Reference" "([^"]+)"',block)[1]
        if re.search(r'[(]attr[^)]*\bdnp\b',block):
            return NATIVE_MODEL.sub('',block)
        rendered.append(ref)
        if ref not in models:
            path = re.search(r'[(]model "\$[{]KICAD10_3DMODEL_DIR[}]/([^"]+)"',block)[1]
            assert (STOCK/path).is_file(),(ref,path)
            native = Path(path).name
            copyfile(STOCK/path,MODELS/native)
            return block.replace('${KICAD10_3DMODEL_DIR}/'+path,'${KIPRJMOD}/models/'+native)
        block = NATIVE_MODEL.sub('',block)
        record = (f'\t\t(model "${{KIPRJMOD}}/models/{models[ref]}"\n'
                  '\t\t\t(offset (xyz 0 0 0))\n\t\t\t(scale (xyz 1 1 1))\n'
                  '\t\t\t(rotate (xyz 0 0 0))\n\t\t)\n')
        return block[:-2]+record+'\t)'

    original = SOURCE.read_text(encoding='utf-8')
    converted = BLOCK.sub(rewrite,original)
    assert len(rendered)==19
    assert set(rendered)==set(models)|{'J4','C7','C8'}
    # Preserve board dimensions, pads and traces. Substitute model references in this review copy.
    REVIEW_BOARD.write_text(converted,encoding='utf-8')
    (OUT/(NAME+'.kicad_pro')).write_text(
        '{"meta":{"filename":"'+NAME+'.kicad_pro","version":1}}\n',encoding='utf-8'
    )


def render():
    env = os.environ.copy()
    env.update(KICAD_CONFIG_HOME=str(WORK/'peer_v01/config'),
               KICAD_DOCUMENTS_HOME=str(WORK/'peer_v01/documents'),
               KICAD10_3DMODEL_DIR=str(STOCK))
    out = PCB/(NAME+'.png')
    for path,rotation,zoom in ((out,'328,9,21','0.94'),
                               (PCB/(NAME+'_edge.png'),'316,30,28','0.96')):
        args = [str(KICAD/'bin/kicad-cli.exe'),'pcb','render','--side','top','--quality','high',
                '--background','opaque','--width','1720','--height','1220','--rotate',rotation,
                '--zoom',zoom,'--floor','--light-top','0.68','--light-camera','0.48','--light-side','0.45',
                '-o',str(path),str(REVIEW_BOARD)]
        result = subprocess.run(args,cwd=OUT,env=env,capture_output=True,text=True,
                                encoding='utf-8',errors='replace')
        print(result.stdout,flush=True)
        if result.returncode or not path.is_file():
            raise RuntimeError(result.stderr)


def archive():
    files = sorted([*MODELS.glob('*.wrl'),*MODELS.glob('*.step'),REVIEW_BOARD,OUT/(NAME+'.kicad_pro'),OUT/'README.md'])
    with ZipFile(PCB/(NAME+'.zip'),'w',compression=ZIP_DEFLATED) as z:
        for file in files:
            z.write(file,file.relative_to(PCB).as_posix())
        assert len(files)==11


if __name__=='__main__':
    make_review_board()
    render()
