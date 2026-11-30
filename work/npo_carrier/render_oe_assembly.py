"""Render the D0 board with the nominal OE package and six schematic pigtails."""
from pathlib import Path
from math import cos, hypot, sin, tau
import os
import re
from shutil import copyfile
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

from render_pcb_d0_3d import (
    BLOCK, KICAD, MODELS, PCB, REVIEW_BOARD, VRML_MM, WORK, box, shape, values,
)


NAME = 'NPO_Carrier_R4_PCB_D0_OE_Assembly'
OUT = PCB/NAME
BOARD = OUT/(NAME+'.kicad_pcb')
MODEL = 'OE_module_and_optical_pigtails_preview.wrl'
CASE = (.39,.45,.52)
LID = (.59,.63,.68)
DARK = (.14,.17,.20)
DATA = (.035,.51,.66)
DATA_TAIL = (.048,.24,.36)
CW = (.83,.48,.10)
CW_TAIL = (.68,.38,.09)

# Figure 6 order is retained. Tail lengths are deliberately compressed for the view.
FANOUT = (
    (-3.8,-23.5,-64,'data'),(-2.3,-11.5,-64,'data'),
    (-.8,.5,-56,'cw'),(2.0,12.5,-56,'cw'),
    (3.5,24.5,-64,'data'),(5.0,36.5,-64,'data'),
)


def ribbon(root_x,plug_x,plug_y,kind):
    along = 40
    sides = 12
    width = (1.03 if kind=='data' else .68)
    thickness = (.57 if kind=='data' else .48)
    vertices = []
    for row in range(along+1):
        t = row/along
        smooth = t*t*(3-2*t)
        x = root_x+(plug_x-root_x)*smooth
        y = -20.2+(plug_y+20.2)*t
        z = 13.95+(3.65-13.95)*smooth
        dx = (plug_x-root_x)*6*t*(1-t)
        dy = plug_y+20.2
        norm = hypot(dx,dy)
        for i in range(sides):
            polar = tau*i/sides
            lat = width*cos(polar)
            vertices.append((x-lat*dy/norm,y+lat*dx/norm,z+thickness*sin(polar)))
    end = along*sides
    faces = [list(reversed(range(sides))),list(range(end,end+sides))]
    for row in range(along):
        a,b = row*sides,(row+1)*sides
        for i in range(sides):
            nxt = (i+1)%sides
            faces.append([a+i,a+nxt,b+nxt,b+i])
    coordinates = ', '.join(values(xyz,VRML_MM) for xyz in vertices)
    indices = ', '.join(' '.join(map(str,face))+' -1' for face in faces)
    mesh = (f'IndexedFaceSet {{ coord Coordinate {{ point [ {coordinates} ] }} '
            f'coordIndex [ {indices} ] creaseAngle 0.58 }}')
    return shape(mesh,(0,0,0),DATA_TAIL if kind=='data' else CW_TAIL)


def plug(x,y,kind):
    tint = DATA if kind=='data' else CW
    # Simplified shell, boot and mating face. Dimensions are illustrative.
    return [
        box((x,y+.30,3.65),(3.1,3.7,2.60),DARK),
        box((x,y-4.50,3.65),(7.50,7.6,4.75),tint),
        box((x,y-8.60,3.65),(6.60,2.4,4.0),tint),
        box((x,y-9.87,3.65),(5.20,.22,3.05),DARK),
        box((x,y-10.00,3.65),(3.77,.14,1.50),(.80,.82,.82)),
        box((x,y-5.55,6.14),(3.80,2.7,.28),tint),
    ]


def model():
    # Local origin is J1 on the D0 board. VRML -Y is board +Y (optical tail exit).
    # The board-level-to-module-substrate datum is 10.10 mm in OE Figure 7.
    shapes = [
        box((0,0,8.55),(13.7,15.5,3.3),DARK),
        box((0,-16.447,7.25),(13.05,5.20,5.75),DARK),
        box((0,-5.55,10.70),(15.50,27.60,1.20),(.09,.31,.23)),
        box((0,-5.55,15.99),(15.50,27.60,9.38),CASE,metal=True),
        box((0,-5.55,20.89),(15.24,27.36,.42),LID,metal=True),
        box((-2.33,-19.71,13.95),(4.33,1.58,1.85),DARK),
        box((3.5,-19.71,13.95),(4.25,1.58,1.85),DARK),
        box((0,-2,21.12),(8,13.30,.04),(.32,.38,.45)),
    ]
    for start_x,end_x,end_y,kind in FANOUT:
        shapes.append(ribbon(start_x,end_x,end_y,kind))
        shapes.extend(plug(end_x,end_y,kind))
    return '#VRML V2.0 utf8\n'+'\n'.join(shapes)+'\n'


def prepare():
    models = OUT/'models'
    models.mkdir(parents=True,exist_ok=True)
    for native in MODELS.iterdir():
        if native.is_file():
            copyfile(native,models/native.name)
    (models/MODEL).write_text(model(),encoding='utf-8')
    board = REVIEW_BOARD.read_text(encoding='utf-8')
    source = f'\t\t(model "${{KIPRJMOD}}/models/{MODEL}"\n'
    source += ('\t\t\t(offset (xyz 0 0 0))\n\t\t\t(scale (xyz 1 1 1))\n'
               '\t\t\t(rotate (xyz 0 0 0))\n\t\t)\n')
    edited = 0

    def append(match):
        nonlocal edited
        block = match[0]
        if '(property "Reference" "J1"' in block:
            edited+=1
            return block[:-2]+source+'\t)'
        return block

    new_board = BLOCK.sub(append,board)
    assert edited==1 and new_board.replace(source,'',1)==board
    BOARD.write_text(new_board,encoding='utf-8')
    (OUT/(NAME+'.kicad_pro')).write_text(
        '{"meta":{"filename":"'+NAME+'.kicad_pro","version":1}}\n',encoding='utf-8'
    )


def render():
    env = os.environ.copy()
    env.update(KICAD_CONFIG_HOME=str(WORK/'peer_v01/config'),
               KICAD_DOCUMENTS_HOME=str(WORK/'peer_v01/documents'))
    for suffix,rot,zoom in (('.png','337,10,14','0.70'),('_ports.png','350,0,0','0.73')):
        output = PCB/(NAME+suffix)
        cmd = [str(KICAD/'bin/kicad-cli.exe'),'pcb','render','--side','top','--quality','high',
               '--background','opaque','--width','1760','--height','1420','--rotate',rot,
               '--zoom',zoom,'--floor','--light-top','0.65','--light-camera','0.45',
               '--light-side','0.42','-o',str(output),str(BOARD)]
        result = subprocess.run(cmd, cwd=OUT,env=env,capture_output=True,text=True,
                                encoding='utf-8',errors='replace')
        if result.returncode:
            raise RuntimeError(result.stdout+result.stderr)
        assert output.is_file(),output
        print(output,flush=True)


def archive():
    files = sorted(p for p in OUT.rglob('*') if p.is_file() and p.suffix in
                   ('.wrl','.kicad_pcb','.kicad_pro','.step','.md'))
    archive = PCB/(NAME+'.zip')
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for file in files:
            z.write(file,file.relative_to(PCB).as_posix())
    with ZipFile(archive) as z:
        assert len(files)==12 and z.testzip() is None
        assert all(z.read(p.relative_to(PCB).as_posix())==p.read_bytes() for p in files)
    print(archive)


if __name__=='__main__':
    prepare()
    render()
