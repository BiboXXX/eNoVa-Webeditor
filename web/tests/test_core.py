import base64
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from lxml import etree
import pytest

from enova_web import core

EXAMPLE = core.ROOT / 'demo-output/xjustiz_nachricht_beispiel_ersuchenSachentscheidung_mehrfach.xml'
PROPERTY = core.ROOT / 'demo-output/xjustiz_nachricht-Test2.xml'


def doc(path=EXAMPLE):
    return core.Document(xml_base64=base64.b64encode(path.read_bytes()).decode())


def answer():
    return core.Answer(**doc().model_dump(), file_number='AZ-Web-81', sender_name='Beispielbehörde',
        contact={'first_name': 'Mara', 'last_name': 'Beispiel', 'email': 'mara@example.invalid'},
        decisions=[{'request_code': '011', 'decision_code': '019'}, {'request_code': '012', 'decision_code': '021'}])


def test_inspect_incoming_and_notary_references():
    data = core.inspect(doc())
    assert len(data['requests']) == 3
    assert 'Müller' in data['preview']
    assert 'UVZ-4697' in data['preview']
    assert '{{xpath:' not in data['preview']
    assert '{{#each' not in data['preview']
    assert 'Content-Security-Policy' in data['preview']


def test_one_request_list_after_removing_two():
    root = core.document(doc())
    requests = root.xpath('tns:fachdaten/tns:auswahl_GegenstandDerNachricht/tns:ersuchenSachentscheidung', namespaces=core.NS)
    for node in requests[1:]:
        node.getparent().remove(node)
    assert core.render('Input.htm', root).count('<li>') == 1


def test_html_values_are_escaped():
    root = core.document(doc())
    node = root.xpath('//tns:nachname', namespaces=core.NS)[0]
    node.text = '<img src=x onerror=alert(1)>'
    rendered = core.render('Input.htm', root)
    assert '&lt;img src=x onerror=alert(1)&gt;' in rendered
    assert '<img src=x' not in rendered


def test_transform_preserves_order_removes_requests_and_adds_contact():
    payload = answer()
    payload.decisions.reverse()
    root = core.document(payload)
    old = etree.tostring(root)
    result = core.transform(root, payload)
    assert etree.tostring(root) == old
    assert result.xpath('//tns:sachentscheidung/tns:sachentscheidung/code/text()', namespaces=core.NS) == ['021', '019']
    assert not result.xpath('//tns:ersuchenSachentscheidung', namespaces=core.NS)
    assert 'Mara' in etree.tostring(result, encoding='unicode')
    assert result.xpath('string(tns:nachrichtenkopf/tns:absender/tns:aktenzeichen)', namespaces=core.NS) == 'AZ-Web-81'
    assert not result.xpath('//tns:datei[tns:bestandteil/code="003"]', namespaces=core.NS)
    preview = core.render('Output.htm', result)
    assert 'Mara' in preview and 'Beispiel' in preview and 'AZ-Web-81' in preview


def test_unknown_or_wrong_decision_is_rejected():
    payload = answer()
    payload.decisions[0].decision_code = '999'
    with pytest.raises(core.Problem):
        core.validate_answers(payload)
    payload = answer()
    payload.decisions.append(payload.decisions[0])
    with pytest.raises(core.Problem):
        core.validate_answers(payload)


def test_added_question_and_deleted_questions():
    payload = answer()
    payload.decisions = [core.Decision(request_code='024', decision_code='038')]
    result = core.transform(core.document(payload), payload)
    assert result.xpath('//tns:sachentscheidung/tns:sachentscheidung/code/text()', namespaces=core.NS) == ['038']
    assert '(024)' in result.xpath('string(//tns:hinweise_sonstige)', namespaces=core.NS)


def test_owner_and_legal_representative_are_addressees():
    payload = answer()
    result = core.transform(core.document(doc(PROPERTY)), payload)
    for decision in result.xpath('//tns:auswahl_GegenstandDerNachricht/tns:sachentscheidung', namespaces=core.NS):
        assert decision.xpath('tns:adressatDerSachentscheidung/tns:ref.rollennummer/text()', namespaces=core.NS) == ['3', '4']


def test_property_blocks_and_partial_birth_dates():
    root = core.document(doc(PROPERTY))
    for node, text in zip(root.xpath('//tns:geburtsdatum', namespaces=core.NS), ['1965', '1978-09']):
        node.text = text
    rendered = core.render('Input.htm', root)
    assert 'Geboren am 1965' in rendered
    assert 'Geboren am 1978-09' in rendered
    assert rendered.count('<div class="grundstueck-block">') == 7
    assert 'Erbbaurecht' in rendered and 'Nutzungsrecht' in rendered


def test_split_keeps_only_selected_parcel_without_changing_original():
    root = core.document(doc(PROPERTY))
    original = etree.tostring(root)
    copies = core.split(root)
    assert len(copies) == len(core.parcels(root)) > 1
    assert all(len(core.parcels(copy)) == 1 for copy in copies)
    assert etree.tostring(root) == original


@pytest.mark.parametrize('xml', [b'<!DOCTYPE test [<!ENTITY x SYSTEM "file:///etc/passwd">]><test>&x;</test>',
    b'<!DOCTYPE test SYSTEM "https://example.com/evil"><test/>', b'<broken>', b'<wrong/>'])
def test_untrusted_or_invalid_xml_rejected(xml):
    with pytest.raises(core.Problem):
        core.document(core.Document(xml_base64=base64.b64encode(xml).decode()))


def test_utf16_doctype_rejected():
    xml = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE test><test/>'.encode('utf-16')
    with pytest.raises(core.Problem):
        core.parse(xml)


def test_size_limit_and_bad_base64():
    with pytest.raises(core.Problem):
        core.parse(b'x' * (core.MAX_XML + 1))
    with pytest.raises(core.Problem):
        core.document(core.Document(xml_base64='not base64!'))


def test_zip_and_line_endings():
    data = core.xml_bytes(core.document(doc()))
    assert b'\r\n' in data and b'\n' not in data.replace(b'\r\n', b'')
    with ZipFile(BytesIO(core.archive([('test.xml', data)]))) as archive:
        assert archive.read('test.xml') == data
