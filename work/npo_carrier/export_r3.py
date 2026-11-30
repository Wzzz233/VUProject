"""从同一 KiCad 源图导出 R3 原理图、BOM、网表和 ERC。"""
import csv
import os
from pathlib import Path
import subprocess

import fitz


WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[1]
OUT = ROOT / 'output/schematic/NPO_Carrier_R3'
RUNTIME = WORK / 'kicad-runtime'


def main():
    env = os.environ.copy()
    env.update(
        KICAD_CONFIG_HOME=str(WORK / 'kicad-config'),
        KICAD_DOCUMENTS_HOME=str(WORK / 'kicad-documents'),
        KICAD9_SYMBOL_DIR=str(RUNTIME / 'share/kicad/symbols'),
    )
    schematic = OUT / 'NPO_Carrier.kicad_sch'
    pdf = OUT / 'NPO_Carrier_R3.pdf'
    bom = OUT / 'NPO_Carrier_R3_BOM.csv'
    cli = RUNTIME / 'bin/kicad-cli.exe'
    commands = (
        ('erc', '--format', 'json', '--exit-code-violations', '-o', WORK / 'r3-erc.json'),
        ('export', 'netlist', '--format', 'kicadxml', '-o', WORK / 'r3-netlist.xml'),
        ('export', 'bom', '--fields', 'Reference,Value,Manufacturer,MPN,${DNP},装配备注',
         '--labels', 'RefDes,Value,Manufacturer,MPN,DNP,备注', '-o', bom),
        ('export', 'pdf', '--default-font', 'Microsoft YaHei', '--no-background-color', '-o', pdf),
    )
    for args in commands:
        result = subprocess.run(
            [str(cli), 'sch', *map(str, args), str(schematic)], env=env,
            capture_output=True, text=True, encoding='utf-8', errors='replace',
        )
        print(result.stdout, end='')
        if result.returncode:
            raise RuntimeError(result.stderr)
    with bom.open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    for row in rows:
        assert row['DNP'] in ('DNP', ''), row
        row['DNP'] = 'YES' if row['DNP'] == 'DNP' else 'NO'
    with bom.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with fitz.open(pdf) as doc:
        assert len(doc) == 5
        for i, page in enumerate(doc, 1):
            page.get_pixmap(matrix=fitz.Matrix(1.3, 1.3), alpha=False).save(WORK / f'r3-page-{i}.png')


if __name__ == '__main__':
    main()
