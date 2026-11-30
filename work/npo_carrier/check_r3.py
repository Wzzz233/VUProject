"""核对 R3 实际 KiCad 导出结果与 OE 针表、R2 网表以及装配清单。"""
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import fitz

from build_schematic import HS, LS, MGMT, RAILS
from export_r3 import OUT, WORK


def parse_nets(netlist):
    nets = {}
    pins = {}
    for net in netlist.findall('./nets/net'):
        name = net.attrib['name']
        nodes = set()
        for node in net.findall('node'):
            pin = node.attrib['ref'], node.attrib['pin']
            assert pin not in pins, pin
            pins[pin] = (name, node.get('pinfunction'), node.get('pintype', ''))
            nodes.add(pin)
        nets[name] = nodes
    return nets, pins


def check_oe_pins(pins):
    rf = {'A14':'HRX_A1_P', 'A15':'HRX_A1_N', 'E14':'HTX_A1_P', 'E15':'HTX_A1_N'}
    mgmt = {pin:name for pin, _, name in MGMT}
    for ref, table in (('J1', HS), ('J2', LS)):
        assert {pin for part, pin in pins if part == ref} == table.keys()
        for pin, signal in table.items():
            net, pin_function, pin_type = pins[ref, pin]
            assert pin_function == signal, (ref, pin, pin_function, signal)
            if ref == 'J1' and pin in rf:
                assert net.endswith('/'+rf[pin]), (pin, net)
            elif ref == 'J2' and pin in mgmt:
                assert net.endswith('/OE_'+mgmt[pin]), (pin, net)
            elif signal == 'GND' or signal.startswith('VCC_'):
                assert net == signal, (ref, pin, net)
            else:
                assert 'unconnected' in net and 'no_connect' in pin_type, (ref, pin, net, pin_type)


def check_changes(r2_nets, r3_nets, pins):
    expected = {net: nodes.copy() for net, nodes in r2_nets.items()}
    for scope, sign, j1_pin, cap, jack in (
        ('HRX', 'P', 'A14', 'C7', 'J5'), ('HRX', 'N', 'A15', 'C8', 'J6'),
        ('HTX', 'P', 'E14', 'C1', 'J7'), ('HTX', 'N', 'E15', 'C2', 'J8'),
    ):
        oe_net = pins['J1', j1_pin][0]
        outside = pins[jack, '1'][0]
        assert oe_net.endswith(f'/{scope}_A1_{sign}')
        assert outside.endswith(f'/RF_{"OUT" if scope=="HRX" else "IN"}_{sign}')
        assert r3_nets[oe_net] == {('J1', j1_pin), (cap, '1')}
        assert r3_nets[outside] == {(jack, '1'), (cap, '2')}
        assert pins[jack, '2'][0] == 'GND'
        if scope == 'HRX':
            expected[oe_net].remove((jack, '1'))
            expected[oe_net].add((cap, '1'))
            expected[outside] = {(cap, '2'), (jack, '1')}
    for part, source, bias_net in (
        ('R19', 'J1', 'VCC_3P3'), ('R20', 'J2', 'VCC_3P3'),
        ('R21', 'J6', 'VCC_3P3'), ('R22', 'J5', 'VCC_3P3'),
        ('R23', 'J5', 'GND'),
    ):
        expected[pins['J2', source][0]].add((part, '1'))
        expected[bias_net].add((part, '2'))
    assert len(r3_nets) == 163
    assert r3_nets == expected, set(r3_nets).symmetric_difference(expected)
    for i, (_, raw, rail, _, _) in enumerate(RAILS, 1):
        assert pins['J3', str(i)][0].endswith('/'+raw)
        assert pins['J3', str(i+4)][0] == 'GND'
        assert pins[f'C{i+2}', '1'][0] == pins[f'TP{i}', '1'][0] == rail
        assert pins[f'C{i+2}', '2'][0] == 'GND'


def check_bom(netlist, package):
    expected_dnp = {f'C{i}' for i in range(1, 7)} | {f'LK{i}' for i in range(1, 5)}
    expected_dnp |= {f'R{i}' for i in range(11, 24)}
    components = {c.attrib['ref']: c for c in netlist.findall('./components/comp')}
    with (package/'NPO_Carrier_R3_BOM.csv').open(encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(components) == 38
    assert {row['RefDes'] for row in rows} == components.keys()
    assert sum(row['DNP']=='NO' for row in rows) == 15
    for row in rows:
        ref = row['RefDes']
        component = components[ref]
        assert row['Value'] == component.findtext('value') and row['Value']
        assert ('/' not in row['Value'] or ref in {'C3','C4','C5','C6'}), row
        assert row['DNP'] == ('YES' if ref in expected_dnp else 'NO'), row
        assert (ref in expected_dnp) == (component.find('./property[@name="dnp"]') is not None)
        for col, prop in [('MPN','MPN'), ('Manufacturer','Manufacturer'), ('备注','装配备注')]:
            assert row[col].strip() and row[col] == component.findtext(f'./fields/field[@name="{prop}"]'), row
    assert {r['Value'] for r in rows if r['RefDes'] in {'C1','C2','C7','C8'}} == {'100 nF'}
    assert {r['MPN'] for r in rows if r['RefDes'] in {'J5','J6','J7','J8'}} == {'185-J-P-EP-ST-EL-01'}


def verify(netlist_file=WORK/'r3-netlist.xml', erc_file=WORK/'r3-erc.json', package=OUT):
    report = json.loads(erc_file.read_text(encoding='utf-8'))
    assert len(report['sheets']) == 5 and all(not sheet['violations'] for sheet in report['sheets'])
    netlist = ET.parse(netlist_file)
    nets, pins = parse_nets(netlist)
    check_oe_pins(pins)
    check_changes(parse_nets(ET.parse(WORK/'r2-netlist.xml'))[0], nets, pins)
    check_bom(netlist, package)
    with fitz.open(package/'NPO_Carrier_R3.pdf') as doc:
        assert len(doc) == 5
        for i, page in enumerate(doc, 1):
            page_text = page.get_text()
            assert 'Rev: R3' in page_text and f'Id: {i}/5' in page_text
    print('ERC 0; 163 nets; 240 CPX pins match; 38 BOM rows (15 fit, 23 DNP); PDF 5 sheets')


if __name__ == '__main__':
    verify()
