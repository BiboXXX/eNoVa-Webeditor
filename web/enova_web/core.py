"""Web adapter for upstream templates and XSLT; no Java runtime, no document store."""
import base64
import binascii
import copy
import html
from io import BytesIO
from pathlib import Path
import re
import tempfile
import uuid
from zipfile import ZipFile, ZIP_DEFLATED

from lxml import etree
from pydantic import BaseModel, ConfigDict, Field
from saxonche import PySaxonProcessor

ROOT = Path(__file__).resolve().parents[2]
NS = {'tns': 'http://www.xjustiz.de'}
URI = NS['tns']
MAX_XML = 8 * 1024 * 1024
START = re.compile(r'\{\{#each\s+xpath:(.+?)}}', re.S)
END = '{{/each}}'
VALUE = re.compile(r'\{\{xpath:(.+?)}}', re.S)
CODE = re.compile(r'\{\{codelist:([\w.-]+)\s+xpath:(.+?)}}', re.S)
PREVIEW_CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'"


class Problem(ValueError):
    pass


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Contact(Model):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    title: str = Field(default='', max_length=100)
    email: str = Field(min_length=3, max_length=200, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    phone: str = Field(default='', max_length=100)
    street: str = Field(default='', max_length=100)
    house_number: str = Field(default='', max_length=20)
    postal_code: str = Field(default='', max_length=20)
    city: str = Field(default='', max_length=100)


class Document(Model):
    xml_base64: str = Field(max_length=12 * 1024 * 1024)


class Decision(Model):
    request_code: str = Field(pattern=r'^\d{3}$')
    decision_code: str = Field(pattern=r'^\d{3}$')


class Answer(Document):
    file_number: str = Field(min_length=1, max_length=200)
    sender_name: str = Field(min_length=1, max_length=200)
    contact: Contact
    decisions: list[Decision] = Field(min_length=1, max_length=100)


def parse(data: bytes):
    if not data or len(data) > MAX_XML:
        raise Problem('Die XML-Datei ist leer oder größer als 8 MiB.')
    try:
        tree = etree.fromstring(data, etree.XMLParser(
            resolve_entities=False, load_dtd=False, no_network=True, huge_tree=False))
    except etree.XMLSyntaxError:
        raise Problem('Die XML-Datei ist nicht wohlgeformt.') from None
    if tree.getroottree().docinfo.doctype or any(isinstance(n, etree._Entity) for n in tree.iter()):
        raise Problem('DOCTYPE und XML-Entities werden nicht unterstützt.')
    return tree


def document(payload: Document):
    try:
        data = base64.b64decode(payload.xml_base64, validate=True)
    except (ValueError, binascii.Error):
        raise Problem('Die übertragene Datei ist ungültig.') from None
    root = parse(data)
    if root.tag != f'{{{URI}}}nachricht.enova.entscheidung.2900003':
        raise Problem('Erwartet wird eine XJustiz-eNoVA-Nachricht 2900003.')
    if not root.xpath('tns:fachdaten/tns:auswahl_GegenstandDerNachricht/tns:ersuchenSachentscheidung', namespaces=NS):
        raise Problem('Die Nachricht enthält kein Ersuchen um Sachentscheidung.')
    return root


def value(context, expression):
    result = context.xpath(expression, namespaces=NS)
    if isinstance(result, list):
        if not result:
            return ''
        first = result[0]
        return ''.join(first.itertext()) if isinstance(first, etree._Element) else str(first)
    if isinstance(result, bool):
        return 'true' if result else 'false'
    return str(result)


def properties(path):
    result = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key, text = line.split('=', 1)
            result[key.strip()] = text.strip()
    return result


def catalogs():
    config = properties(ROOT / 'codelists.properties')
    result = {}
    for key, file in config.items():
        if not key.endswith('.file'):
            continue
        name = key[:-5]
        path = (ROOT / 'codelists' / file).resolve()
        if not path.is_relative_to((ROOT / 'codelists').resolve()):
            raise Problem('Ungültiger Codelistenpfad.')
        tree = parse(path.read_bytes())
        mapping = {}
        key_column = config.get(name + '.keyColumn', config['default.keyColumn'])
        value_column = config.get(name + '.valueColumn', config['default.valueColumn'])
        for row in tree.xpath('//*[local-name()="Row"]'):
            columns = {n.get('ColumnRef'): ''.join(n.itertext()).strip() for n in row if isinstance(n.tag, str)}
            if key_column in columns:
                mapping[columns[key_column]] = columns.get(value_column, columns[key_column])
        result[name] = mapping
    return result


def decision_mapping():
    root = parse((ROOT / 'decision-config.xml').read_bytes())
    return {n.get('code'): [d.get('code') for d in n.findall('decision')] for n in root.findall('request')}


def render(template, root):
    lists = catalogs()

    def expand(text, context, depth=0):
        if depth > 30:
            raise Problem('Die Vorlage ist zu tief verschachtelt.')
        result, position = [], 0
        while match := START.search(text, position):
            result.append(text[position:match.start()])
            level, cursor = 1, match.end()
            while level:
                nested, close = START.search(text, cursor), text.find(END, cursor)
                if close < 0:
                    raise Problem('Die Vorlage enthält einen unvollständigen Wiederholungsblock.')
                if nested and nested.start() < close:
                    level += 1
                    cursor = nested.end()
                else:
                    level -= 1
                    cursor = close + len(END)
            nodes = context.xpath(match.group(1).strip(), namespaces=NS)
            result.extend(expand(text[match.end():close], node, depth + 1) for node in nodes)
            position = cursor
        result.append(text[position:])
        text = ''.join(result)
        text = CODE.sub(lambda m: html.escape(lists[m.group(1)].get(
            value(context, m.group(2).strip()).strip(), value(context, m.group(2).strip()).strip()), quote=True), text)
        return VALUE.sub(lambda m: html.escape(value(context, m.group(1).strip()), quote=True), text)

    try:
        result = expand((ROOT / template).read_text(encoding='utf-8'), root)
    except (etree.XPathError, KeyError) as error:
        raise Problem('Eine Vorlage oder Codeliste ist mit dieser Webversion nicht kompatibel.') from error
    policy = '<meta http-equiv="Content-Security-Policy" content="' + html.escape(PREVIEW_CSP, quote=True) + '">'
    return re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + policy, result, count=1, flags=re.I)


def inspect(payload):
    root = document(payload)
    lists = catalogs()
    codes = root.xpath('tns:fachdaten/tns:auswahl_GegenstandDerNachricht/tns:ersuchenSachentscheidung/tns:ersuchenSachentscheidung/code/text()', namespaces=NS)
    return {'preview': render('Input.htm', root), 'requests': [
        {'code': code, 'label': lists['ersuchenSachentscheidung'].get(code, code)} for code in codes],
        'property_count': len(parcels(root)), 'version': root.get('version', ''),
        'file_number': value(root, 'tns:nachrichtenkopf/tns:empfaenger/tns:auswahl_aktenzeichen/tns:aktenzeichen.freitext')}


def validate_answers(answer):
    mappings = decision_mapping()
    seen = set()
    for choice in answer.decisions:
        if choice.request_code in seen:
            raise Problem('Jede Frage darf nur einmal enthalten sein.')
        seen.add(choice.request_code)
        if choice.decision_code not in mappings.get(choice.request_code, []):
            raise Problem('Eine Entscheidung ist für die gewählte Frage nicht zulässig.')


def element(parent, name, text=None, **attributes):
    node = etree.SubElement(parent, f'{{{URI}}}{name}', attributes)
    if text:
        node.text = text
    return node


def contacts(contact):
    root = etree.Element('caseworkers', nsmap={'tns': URI})
    name = f'{contact.first_name} {contact.last_name}'
    entry = etree.SubElement(root, 'entry', name=name)
    person = element(element(entry, 'auswahl_beteiligter'), 'natuerlichePerson')
    full = element(person, 'vollerName')
    element(full, 'vorname', contact.first_name)
    if contact.title:
        element(full, 'titel', contact.title)
    element(full, 'nachname', contact.last_name)
    if any([contact.street, contact.house_number, contact.postal_code, contact.city]):
        if not all([contact.street, contact.postal_code, contact.city]):
            raise Problem('Für eine Anschrift werden Straße, Postleitzahl und Ort benötigt.')
        address = element(person, 'anschrift')
        etree.SubElement(element(address, 'anschriftstyp', listVersionID='3.0'), 'code').text = '003'
        for key, val in [('strasse', contact.street), ('hausnummer', contact.house_number),
                         ('postleitzahl', contact.postal_code), ('ort', contact.city)]:
            if val:
                element(address, key, val)
    for code, text in [('001', contact.email), ('002', contact.phone)]:
        if text:
            telecom = element(person, 'telekommunikation')
            etree.SubElement(element(telecom, 'telekommunikationsart', listVersionID='2.3'), 'code').text = code
            element(telecom, 'verbindung', text)
    return etree.tostring(root, encoding='utf-8'), name


def transform(root, answer, validate=True):
    if validate:
        validate_answers(answer)
    contact_xml, name = contacts(answer.contact)
    labels = catalogs()['ersuchenSachentscheidung']
    with tempfile.TemporaryDirectory(prefix='enova-') as folder:
        folder = Path(folder)
        (folder / 'answer-transform.xsl').write_bytes((ROOT / 'answer-transform.xsl').read_bytes())
        sender = etree.Element('sender')
        etree.SubElement(sender, 'name').text = answer.sender_name
        (folder / 'sender-config.xml').write_bytes(etree.tostring(sender))
        (folder / 'caseworkers.xml').write_bytes(contact_xml)
        attachments = parse((ROOT / 'schriftgutobjekte.xml').read_bytes())
        # A browser download is unsigned. Never claim a nonexistent PKCS#7 signature.
        for file in attachments.xpath('.//tns:datei[tns:bestandteil/code="003"]', namespaces=NS):
            file.getparent().remove(file)
        for identifier in attachments.xpath('.//tns:identifikation/tns:id', namespaces=NS):
            identifier.text = str(uuid.uuid4())
        (folder / 'schriftgutobjekte.xml').write_bytes(etree.tostring(attachments))
        with PySaxonProcessor(license=False) as processor:
            processor.set_configuration_property('http://saxon.sf.net/feature/allowedProtocols', 'file')
            executable = processor.new_xslt30_processor().compile_stylesheet(stylesheet_file=str(folder / 'answer-transform.xsl'))
            parameters = {'fileNumber': answer.file_number, 'messageId': str(uuid.uuid4()),
                          'caseworkerName': name, 'caseworkersFile': (folder / 'caseworkers.xml').as_uri(),
                          'productName': 'eNoVa-Webeditor', 'manufacturerName': 'eNoVa-Webeditor (Web-Fork)', 'version': '0.1.0'}
            for key, text in parameters.items():
                executable.set_parameter(key, processor.make_string_value(text))
            for key, values in [('decisionCodes', [d.decision_code for d in answer.decisions]),
                                ('requestHints', [f'Antwort auf die Frage: {labels.get(d.request_code, d.request_code)} ({d.request_code})' for d in answer.decisions])]:
                data = etree.Element('values')
                for text in values:
                    etree.SubElement(data, 'value').text = text
                xpath = processor.new_xpath_processor()
                xpath.set_context(xdm_item=processor.parse_xml(xml_text=etree.tostring(data, encoding='unicode')))
                executable.set_parameter(key, xpath.evaluate('/values/value/string()'))
            result = executable.transform_to_string(xdm_node=processor.parse_xml(xml_text=etree.tostring(root, encoding='unicode')))
    return parse(result.encode('utf-8'))


def xml_bytes(root):
    return etree.tostring(root, encoding='UTF-8', xml_declaration=True, pretty_print=True).replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')


def parcels(root):
    return root.xpath('tns:fachdaten/tns:beschreibungDesBetroffenenRechts/tns:buchungsstelle/tns:auswahl_buchungsstelle/tns:grundstueck/tns:flurstuecke', namespaces=NS)


def split(root):
    result = []
    for index in range(len(parcels(root))):
        clone = copy.deepcopy(root)
        selected = parcels(clone)[index]
        description = selected.xpath('ancestor::tns:beschreibungDesBetroffenenRechts', namespaces=NS)[0]
        for other in list(description.getparent()):
            if other.tag == f'{{{URI}}}beschreibungDesBetroffenenRechts' and other is not description:
                other.getparent().remove(other)
        for other in parcels(clone):
            if other is not selected:
                other.getparent().remove(other)
        result.append(clone)
    if not result:
        raise Problem('Diese Nachricht enthält keine aufteilbaren Flurstücke.')
    return result


def archive(entries):
    data = BytesIO()
    with ZipFile(data, 'w', compression=ZIP_DEFLATED) as output:
        for name, content in entries:
            output.writestr(name, content)
    return data.getvalue()
