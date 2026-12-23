#!/usr/bin/env python3
"""Writes a message reader's `bind.rt` from its struct definitions and the eRepository.

    python3 -I tools/gen_message.py bind pacs.008 > messages/pacs/pacs.008/reader/src/bind.rt

Each struct of the message crate names its dictionary component in its doc comment, and each field
the element it holds: the dictionary's name in snake case, one of `check_binding.py`'s reviewed
shorter names, or an entry in `OVERRIDES`. What the structs hold of the shared crates' types is read by
`common/elements`.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from check_binding import SHORTER, snake  # noqa: E402

X = '{http://www.omg.org/XMI}'
XSI = '{http://www.w3.org/2001/XMLSchema-instance}type'

MESSAGES = {
    'pacs.008': 'FIToFICustomerCreditTransferV14',
    'pacs.002': 'FIToFIPaymentStatusReportV16',
}
# Crates under `common/` whose structs a message's own hold.
SHARED = {'pacs.002': ['status'], 'pacs.008': ['interbank']}
# Choice variants that aren't named after their element.
VARIANTS = {
    ('DateOrDateTime', 'OnDate'): 'Dt', ('DateOrDateTime', 'AtDateTime'): 'DtTm',
    ('TransactionAmount', 'Instructed'): 'InstdAmt', ('TransactionAmount', 'Equivalent'): 'EqvtAmt',
    ('PartyOrAgent', 'Party'): 'Pty', ('PartyOrAgent', 'Agent'): 'Agt',
    ('MandateData', 'DirectDebit'): 'DrctDbtMndt', ('MandateData', 'CreditTransfer'): 'CdtTrfMndt',
}


def pair(agent):
    """pacs.008's `Link`: an agent and its account, read from two elements."""
    return 'link(l, node, b"%s", b"%sAcct")' % (agent, agent)


# Fields that aren't one element each: (struct, field) to the expression that reads it.
OVERRIDES = {
    'pacs.008': {
        **{('CreditTransfer', 'previous_instructing_%d' % n): pair('PrvsInstgAgt%d' % n) for n in (1, 2, 3)},
        **{('CreditTransfer', 'intermediary_%d' % n): pair('IntrmyAgt%d' % n) for n in (1, 2, 3)},
    },
}
EXTRA = {
    'pacs.008': '''#[total]
fn link<'a>(l: Leaves<'a>, node: usize, agent: &[u8], account: &[u8]) -> Link<'a> {
    Link { agent: optional_agent(l, node, agent), account: optional_account(l.document, node, account) }
}
''',
}
# Shorter names of repeated fields. `bind.rt` reads them by type, with no tag for `check_binding` to see.
LISTS = {
    ('service_levels', 'SvcLvl'), ('charges', 'ChrgsInf'), ('creditor_agent_instructions', 'InstrForCdtrAgt'),
    ('next_agent_instructions', 'InstrForNxtAgt'), ('regulatory', 'RgltryRptg'), ('related_remittance', 'RltdRmtInf'),
    ('reasons', 'StsRsnInf'), ('counts', 'NbOfTxsPerSts'),
}
# The fields of `Message` that the dictionary names otherwise, to the building block's tag.
ROOTS = {
    'pacs.008': {'header': 'GrpHdr', 'transfers': 'CdtTrfTxInf'},
    'pacs.002': {'header': 'GrpHdr', 'original_groups': 'OrgnlGrpInfAndSts', 'transactions': 'TxInfAndSts'},
}
# The component of a struct or enum whose doc comment doesn't name it.
COMPONENTS = {'pacs.008': {'Link': None}}


class Dictionary:
    def __init__(self, message):
        self.unmatched = 0
        tree = ET.parse('reference/eRepository/eRepository.formatted.xml')
        self.by_id = {e.get(X + 'id'): e for e in tree.iter() if e.get(X + 'id')}
        self.message = next(e for e in tree.iter() if e.get('name') == message and e.get('xmlTag'))

    def target(self, element):
        key = element.get('complexType') or element.get('simpleType') or element.get('type')
        return self.by_id[key]

    def elements(self, component):
        out = component.findall('messageElement')
        if component is self.message:
            out = component.findall('messageBuildingBlock')
        return out

    def find(self, component, field, struct):
        # The element of that name, and only without one a shorter name.
        elements = self.elements(component)
        for element in elements:
            if snake(element.get('name')) == field:
                return element
        for element in elements:
            tag = element.get('xmlTag')
            if (field, tag) in SHORTER or (field, tag) in LISTS:
                return element
        print('%s.%s: no element of %s has that name; it has %s' % (
            struct, field, component.get('name'),
            ' '.join(e.get('xmlTag') for e in self.elements(component))), file=sys.stderr)
        self.unmatched += 1
        return self.elements(component)[0]


def parse_source(source):
    """The structs and enums of a message crate: name to (component, members)."""
    structs, enums = {}, {}
    pattern = r'((?:^(?:///[^\n]*|#\[[^\n]*)\n)*)^pub (struct|enum) (\w+)[^{]*\{\n(.*?)^\}'
    for notes, kind, name, body in re.findall(pattern, source, re.M | re.S):
        named = re.search(r'/// `(\w+)`', notes)
        component = named.group(1) if named else None
        lines = [l.strip() for l in body.split('\n') if l.strip() and not l.strip().startswith('//')]
        if kind == 'struct':
            members = [re.match(r'pub (\w+): (.*),$', l).groups() for l in lines]
            structs[name] = (component, members)
        else:
            variants = []
            for line in lines:
                if m := re.match(r'(\w+)\((.*)\),$', line):
                    variants.append((m.group(1), [(None, m.group(2))]))
                elif m := re.match(r'(\w+) \{ (.*) \},$', line):
                    variants.append((m.group(1), [tuple(f.split(': ', 1)) for f in m.group(2).split(', ')]))
                else:
                    raise SystemExit('enum %s: %s' % (name, line))
            enums[name] = (component, variants)
    return structs, enums


def plain(rust):
    """A type without its lifetimes: `Option<Money<'a>>` to `Option<Money>`."""
    return re.sub(r"<'\w>|'\w ", '', rust)


def split(rust):
    """(shape, item): 'one', 'optional' or 'list', and the type of one item."""
    rust = plain(rust)
    if m := re.fullmatch(r'Option<(.*)>', rust):
        return 'optional', m.group(1)
    if m := re.fullmatch(r'&\[(.*)\]', rust):
        if m.group(1) != 'u8':
            return 'list', m.group(1)
    return 'one', rust


# Repeated values that `common/elements` or a short loop collects before the message is built.
# name: (needs, Rust type of an item, lines that build it)
def of_type(name, constant, item):
    return ['let %s_nodes = of_type(types, schema::%s);' % (name, constant),
            'let mut %s = Vec::new();' % name,
            'for &node in &%s_nodes {' % name,
            '    %s.push(%s);' % (name, item),
            '}']


def tagged(name, tag):
    return ['let %s_nodes = tagged(d, b"%s");' % (name, tag),
            'let %s = texts(d, &%s_nodes);' % (name, name)]


class Binder:
    def __init__(self, message, dictionary, structs, enums, home):
        self.home = home
        self.message, self.dictionary, self.structs, self.enums = message, dictionary, structs, enums
        self.overrides = OVERRIDES.get(message, {})
        self.components = {e.get('name'): e for e in dictionary.by_id.values() if e.get('name')
                           and e.findall('messageElement')}
        self.schema = open('messages/%s/%s/reader/src/schema.rt' % (message.split('.')[0], message)).read()
        self.functions = {}   # struct or enum to (params, text)
        self.lists = {}       # list name to (needs, type, lines), in the order to build them
        self.imports = set()

    def constant(self, component):
        name = component.upper()
        if not re.search(r'pub const %s: usize' % name, self.schema):
            raise SystemExit('the element table has no %s' % name)
        return name

    def component(self, name):
        known = COMPONENTS.get(self.message, {})
        entry = self.structs.get(name) or self.enums[name]
        found = known.get(name, entry[0])
        if found is None:
            raise SystemExit('%s: no component in its doc comment' % name)
        return self.components[found]

    def has_type(self, constant):
        return re.search(r'pub const %s: usize' % constant, self.schema) is not None

    # ---- the repeated values ----

    def need(self, key, element=None, item=None):
        """Registers the list `key` and what it is built from; returns its two parameter names."""
        if key in self.lists:
            return key
        if key in ('lines', 'organisation_ids', 'person_ids', 'contacts'):
            raise AssertionError('built by `leaves`')
        if key in ('information', 'unstructured', 'additional', 'additional_information'):
            tag = {'information': 'Inf', 'unstructured': 'Ustrd', 'additional': 'AddtlRmtInf',
                   'additional_information': 'AddtlInf'}[key]
            self.lists[key] = ([], '&\'a [u8]', tagged(key, tag))
        elif key == 'services':
            self.imports |= {'choice'}
            self.lists[key] = ([], 'CodeOrProprietary<\'a>', [
                'let services_nodes = of_type(types, schema::%s);' % self.constant('ServiceLevel8Choice'),
                'let mut services = Vec::new();',
                'for &node in &services_nodes {',
                '    match choice(d, node) {',
                '        Some(it) => services.push(it),',
                '        None => return false,',
                '    }',
                '}'])
        elif key == 'instructions':
            self.lists[key] = ([], 'CreditorAgentInstruction<\'a>', of_type(
                key, self.constant('InstructionForCreditorAgent3'),
                'CreditorAgentInstruction { code: optional(d, node, b"Cd"), information: optional(d, node, b"InstrInf") }'))
        elif key == 'binary':
            self.lists[key] = ([], 'Vec<u8>', [
                '// The mandate\'s `ElectronicSignature` is base64 in XML; the message holds the bytes.',
                'let binary_nodes = of_type(types, schema::MAX10KBINARY);',
                'let mut binary: Vec<Vec<u8>> = Vec::new();',
                'for &node in &binary_nodes {',
                '    match xml::base64(text(d, node)) {',
                '        Some(bytes) => binary.push(bytes),',
                '        None => return false,',
                '    }',
                '}'])
        elif key == 'records':
            self.imports |= {'tax_detail', 'tax_record'}
            lines = of_type('details', self.constant('TaxRecordDetails3'), 'tax_detail(d, node)')
            lines += of_type(key, self.constant('TaxRecord3'), 'tax_record(d, node, &details_nodes, &details)')
            self.lists[key] = ([], 'TaxRecord<\'a>', lines)
        elif key == 'locations':
            self.imports |= {'name_and_address'}
            lines = of_type('location_data', self.constant('RemittanceLocationData2'),
                            'RemittanceLocationData { method: required(d, node, b"Mtd"), '
                            'electronic_address: optional(d, node, b"ElctrncAdr"), '
                            'postal_address: name_and_address(l, node, b"PstlAdr") }')
            lines += of_type(key, self.constant('RemittanceLocation8'),
                             'RemittanceLocation { identification: optional(d, node, b"RmtId"), '
                             'details: below(d, node, &location_data_nodes, &location_data) }')
            self.lists[key] = ([], 'RemittanceLocation<\'a>', lines)
        elif key == 'regulatory':
            self.need('information')
            self.imports |= {'optional_choice', 'currency'}
            lines = ['let regulatory_details_nodes = of_type(types, schema::%s);'
                     % self.constant('StructuredRegulatoryReporting5'),
                     'let mut regulatory_details = Vec::new();',
                     'for &node in &regulatory_details_nodes {',
                     '    let amount = match child(d, node, b"Amt") {',
                     '        None => None,',
                     '        Some(a) => Some((text(d, a), currency(d, a))),',
                     '    };',
                     '    regulatory_details.push(RegulatoryDetails {',
                     '        kind: optional_choice(d, node, b"Tp"),',
                     '        date: optional(d, node, b"Dt"),',
                     '        country: optional(d, node, b"Ctry"),',
                     '        reporting_code: optional(d, node, b"RptgCd"),',
                     '        amount,',
                     '        information: below(d, node, &information_nodes, &information),',
                     '    });',
                     '}',
                     'let regulatory_nodes = of_type(types, schema::%s);' % self.constant('RegulatoryReporting10'),
                     'let mut regulatory = Vec::new();',
                     'for &node in &regulatory_nodes {',
                     '    let authority = match child(d, node, b"Authrty") {',
                     '        None => None,',
                     '        Some(a) => Some(RegulatoryAuthority { name: optional(d, a, b"Nm"), country: optional(d, a, b"Ctry") }),',
                     '    };',
                     '    regulatory.push(RegulatoryReporting {',
                     '        indicator: required(d, node, b"DbtCdtRptgInd"),',
                     '        authority,',
                     '        details: below(d, node, &regulatory_details_nodes, &regulatory_details),',
                     '    });',
                     '}']
            self.lists[key] = (['information'], 'RegulatoryReporting<\'a>', lines)
        elif key == 'structured':
            self.need('records')
            self.need('additional')
            self.imports |= {'typed_amount', 'adjustment', 'line_identification', 'document_line',
                             'referred_document', 'security', 'structured_remittance', 'Parts', 'Lists'}
            lines = of_type('typed', self.constant('DocumentAmount1'), 'typed_amount(d, node)')
            lines += of_type('adjustments', self.constant('DocumentAdjustment1'), 'adjustment(d, node)')
            lines += ['let parts = Parts {',
                      '    typed: &typed,',
                      '    typed_nodes: &typed_nodes,',
                      '    adjustments: &adjustments,',
                      '    adjustment_nodes: &adjustments_nodes,',
                      '};']
            lines += of_type('line_ids', self.constant('DocumentLineIdentification1'), 'line_identification(d, node)')
            lines += of_type('document_lines', self.constant('DocumentLineInformation2'),
                             'document_line(d, node, &line_ids_nodes, &line_ids, parts)')
            lines += of_type('referred', self.constant('ReferredDocumentInformation8'),
                             'referred_document(d, node, &document_lines_nodes, &document_lines)')
            lines += of_type('securities', self.constant('SecuritiesAttributes1'), 'security(d, node)')
            lines += ['let lists = Lists {',
                      '    parts,',
                      '    referred: &referred,',
                      '    referred_nodes: &referred_nodes,',
                      '    records: &records,',
                      '    record_nodes: &records_nodes,',
                      '    securities: &securities,',
                      '    securities_nodes: &securities_nodes,',
                      '    additional: &additional,',
                      '    additional_nodes: &additional_nodes,',
                      '};']
            lines += of_type(key, self.constant('StructuredRemittanceInformation22'),
                             'structured_remittance(l, node, lists)')
            self.lists[key] = (['records', 'additional'], 'Structured<\'a>', lines)
        else:
            needs, rust, lines = item
            self.lists[key] = (needs, rust, lines)
        return key

    def list_of(self, rust_item, element):
        """The list that holds the items of type `rust_item` read from `element`."""
        shared = {'CodeOrProprietary': 'services', 'CreditorAgentInstruction': 'instructions',
                  'RemittanceLocation': 'locations', 'RegulatoryReporting': 'regulatory',
                  'Structured': 'structured'}
        if rust_item in shared:
            self.imports.add(rust_item)
            if rust_item == 'RemittanceLocation':
                self.imports.add('RemittanceLocationData')
            if rust_item == 'RegulatoryReporting':
                self.imports |= {'RegulatoryDetails', 'RegulatoryAuthority'}
            return self.need(shared[rust_item])
        if rust_item == '&[u8]':
            key = {'Ustrd': 'unstructured', 'Inf': 'information', 'AddtlInf': 'additional_information'}.get(element.get('xmlTag'))
            if key is None:
                raise SystemExit('repeated text <%s> has no list' % element.get('xmlTag'))
            return self.need(key)
        # A struct or enum of the message: collected by its component's type.
        key = snake(rust_item) + '_items'
        if key not in self.lists:
            params = self.function(rust_item)
            call = '%s(%s)' % (snake(rust_item), self.arguments(params, 'node'))
            constant = self.constant(self.component(rust_item).get('name'))
            lines = ['let %s_nodes = of_type(types, schema::%s);' % (key, constant),
                     'let mut %s = Vec::new();' % key,
                     'for &node in &%s_nodes {' % key,
                     '    match %s {' % call,
                     '        Some(it) => %s.push(it),' % key,
                     '        None => return false,',
                     '    }',
                     '}']
            self.need(key, item=(params, '%s<\'a>' % rust_item, lines))
        return key

    # ---- one value ----

    def read(self, rust, component, field, struct):
        """(expression, lists it uses) for the field, read below the element `node`."""
        if (struct, field) in self.overrides:
            return self.overrides[(struct, field)], []
        shape, item = split(rust)
        if item == 'Settlement':
            self.settlement_function()
            call = 'settlement(l, node)'
            return call if shape == 'optional' else call + '?', []
        return self.read_element(rust, self.dictionary.find(component, field, struct))

    def read_element(self, rust, element):
        """(expression, lists it uses) for `element`, read below the element `node`."""
        shape, item = split(rust)
        tag = element.get('xmlTag')
        if shape == 'list':
            key = self.list_of(item, element)
            return 'below(d, node, &%s_nodes, &%s)' % (key, key), [key]
        optional = shape == 'optional'
        if item == '&[u8]':
            self.imports.add('optional' if optional else 'required')
            return '%s(d, node, b"%s")' % ('optional' if optional else 'required', tag), []
        if item == 'bool':
            return ('match child(d, node, b"%s") {\n            None => None,\n            '
                    'Some(b) => Some(text(d, b) == b"true" || text(d, b) == b"1"),\n        }' % tag), []
        if item == 'Money':
            name = 'optional_money' if optional else 'required_money'
            self.imports.add(name)
            return '%s(d, node, b"%s")' % (name, tag), []
        if item == 'Frequency':
            self.imports.add('optional_frequency')
            call = 'optional_frequency(d, node, b"%s")' % tag
            return call if optional else call + '?', []
        if item == 'CodeOrProprietary':
            name = 'optional_choice' if optional else 'required_choice'
            self.imports |= {name}
            return '%s(d, node, b"%s")' % (name, tag), []
        if item == 'Party':
            name = 'optional_party' if optional else 'required_party'
            self.imports.add(name)
            return '%s(l, node, b"%s")' % (name, tag), []
        if item in ('Agent', 'CashAccount'):
            call = ('optional_agent(l, node, b"%s")' if item == 'Agent'
                    else 'optional_account(d, node, b"%s")') % tag
            self.imports.add('optional_agent' if item == 'Agent' else 'optional_account')
            return call if optional else call + '?', []
        if item == 'Tax':
            self.need('records')
            self.imports.add('tax')
            return 'tax(d, node, b"%s", &records_nodes, &records)' % tag, ['records']
        if item == 'Mandate':
            self.need('binary')
            self.imports.add('mandate')
            return ('match child(d, node, b"%s") {\n            None => None,\n            '
                    'Some(m) => Some(mandate(d, m, &binary_nodes, &binary)),\n        }' % tag), ['binary']
        # A struct or enum of the message.
        params = self.function(item)
        call = '%s(%s)' % (snake(item), self.arguments(params, 'it'))
        uses = [p for p in params]
        if optional:
            return ('match child(d, node, b"%s") {\n            None => None,\n            '
                    'Some(it) => Some(%s?),\n        }' % (tag, call)), uses
        return ('match child(d, node, b"%s") {\n            None => return None,\n            '
                'Some(it) => %s?,\n        }' % (tag, call)), uses

    def settlement_function(self):
        if 'Settlement' in self.functions:
            return
        self.imports |= {'Settlement', 'optional_account', 'optional_agent', 'optional_choice', 'required'}
        agents = []
        for name, tag in (('instructing', 'InstgRmbrsmntAgt'), ('instructed', 'InstdRmbrsmntAgt'),
                          ('third', 'ThrdRmbrsmntAgt')):
            agents.append('        %s_agent: optional_agent(l, at, b"%s"),\n' % (name, tag))
            agents.append('        %s_agent_account: optional_account(d, at, b"%sAcct"),\n' % (name, tag))
        self.functions['Settlement'] = ([], '''#[total]
fn settlement<'a>(l: Leaves<'a>, node: usize) -> Option<Settlement<'a>> {
    let d = l.document;
    let at = child(d, node, b"SttlmInf")?;
    Some(Settlement {
        method: required(d, at, b"SttlmMtd"),
        account: optional_account(d, at, b"SttlmAcct"),
        clearing_system: optional_choice(d, at, b"ClrSys"),
%s    })
}
''' % ''.join(agents))

    def arguments(self, params, node):
        out = ['l', node]
        for key in params:
            out += ['&%s_nodes' % key, '&%s' % key]
        return ', '.join(out)

    def function(self, name):
        """Writes the reader of the struct or enum `name`; returns the lists it takes."""
        if name in self.functions:
            return self.functions[name][0]
        component = self.component(name)
        self.imports.add(name)
        used = []
        if name in self.enums:
            body = self.choice(name, component, used)
        else:
            lines = []
            self.distinct(name, component)
            for field, rust in self.structs[name][1]:
                expression, uses = self.read(rust, component, field, name)
                used += [u for u in uses if u not in used]
                lines.append('        %s: %s,' % (field, expression))
            body = '    Some(%s {\n%s\n    })' % (name, '\n'.join(lines))
        params = ''.join("\n    %s_nodes: &[usize],\n    %s: &'a [%s]," % (k, k, self.lists[k][1]) for k in used)
        text = "#[total]\nfn %s<'a>(\n    l: Leaves<'a>,\n    node: usize,%s\n) -> Option<%s<'a>> {\n" % (
            snake(name), params, name)
        if 'd' in re.findall(r'\b\w+\b', body):
            text += '    let d = l.document;\n'
        self.functions[name] = (used, text + body + '\n}\n')
        return used

    def distinct(self, name, component):
        """Refuses a struct two of whose fields would read one element."""
        taken = {}
        for field, rust in self.structs[name][1]:
            if (name, field) in self.overrides or split(rust)[1] == 'Settlement':
                continue
            tag = self.dictionary.find(component, field, name).get('xmlTag')
            if tag in taken:
                raise SystemExit('%s: `%s` and `%s` both read <%s>' % (name, taken[tag], field, tag))
            taken[tag] = field

    def choice(self, name, component, used):
        """A choice component: the variant of whichever element is there."""
        out = []
        elements = self.dictionary.elements(component)
        for variant, fields in self.enums[name][1]:
            wanted = VARIANTS.get((name, variant))
            element = next((e for e in elements
                            if e.get('xmlTag') == wanted or (wanted is None and (
                                snake(e.get('name')) == snake(variant) or e.get('xmlTag').lower() == variant.lower()))),
                           None)
            if element is None:
                # pacs.008's `Sha256` is the element `Sgntr`.
                left = [e for e in elements
                        if not any(e.get('xmlTag').lower() == v.lower() or snake(e.get('name')) == snake(v)
                                   for v, _ in self.enums[name][1])]
                if len(left) != 1:
                    raise SystemExit('enum %s: no element for %s' % (name, variant))
                element = left[0]
            tag = element.get('xmlTag')
            if len(fields) == 1 and fields[0][0] is None:
                rust = fields[0][1]
                if split(rust) != ('one', '&[u8]'):
                    expression, uses = self.read_element('Option<%s>' % rust, element)
                    used += [u for u in uses if u not in used]
                    out.append('    if let Some(it) = %s {\n        return Some(%s::%s(it));\n    }'
                               % (expression, name, variant))
                    continue
                value = '%s::%s(text(d, it))' % (name, variant)
            else:
                inner = self.dictionary.target(element)
                parts = []
                for field, rust in fields:
                    expression, uses = self.read(rust, inner, field, name)
                    used += [u for u in uses if u not in used]
                    parts.append('%s: %s' % (field, re.sub(r'\bnode\b', 'it', expression)))
                value = '%s::%s { %s }' % (name, variant, ', '.join(parts))
            out.append('    if let Some(it) = child(d, node, b"%s") {\n        return Some(%s);\n    }' % (tag, value))
        return '\n'.join(out) + '\n    None'

    # ---- the message ----

    def build(self):
        root = self.dictionary.message
        roots = ROOTS.get(self.message, {})
        fields = self.structs['Message'][1]
        head, members = [], []
        for field, rust in fields:
            shape, item = split(rust)
            tag = roots.get(field)
            element = next((e for e in self.dictionary.elements(root)
                            if e.get('xmlTag') == tag or snake(e.get('name')) == field), None)
            if element is None:
                raise SystemExit('Message.%s: no building block has that name' % field)
            tag = element.get('xmlTag')
            if shape == 'list':
                key = self.list_of(item, element)
                head.append(None)
                members.append((field, 'below(d, root, &%s_nodes, &%s)' % (key, key)))
                continue
            params = self.function(item)
            call = '%s(%s)' % (snake(item), self.arguments(params, 'at'))
            if shape == 'optional':
                head.append(['let %s = match child(d, root, b"%s") {' % (field, tag),
                             '    None => None,',
                             '    Some(at) => match %s {' % call,
                             '        Some(it) => Some(it),',
                             '        None => return false,',
                             '    },',
                             '};'])
            else:
                head.append(['let Some(at) = child(d, root, b"%s") else { return false };' % tag,
                             'let Some(%s) = %s else { return false };' % (field, call)])
            members.append((field, field))
        return head, members

    def source(self):
        head, members = self.build()
        body = []
        # The values that `common/elements`' readers take by element.
        body += ['let d = document;']
        for constant, note in (('TRUEFALSEINDICATOR', True), ('BATCHBOOKINGINDICATOR', False), ('YESNOINDICATOR', False)):
            if self.has_type(constant):
                if note:
                    body.append('// Indicators have no field that keeps their text, so they are checked here.')
                self.imports |= {'of_type', 'is_boolean'}
                body += ['for &node in &of_type(types, schema::%s) {' % constant,
                         '    if !is_boolean(text(d, node)) {',
                         '        return false;',
                         '    }',
                         '}']
        body += ['let line_nodes = tagged(d, b"AdrLine");', 'let lines = texts(d, &line_nodes);']
        for name, component, item in (
                ('organisation_id', 'GenericOrganisationIdentification3', 'generic_id(d, node)'),
                ('person_id', 'GenericPersonIdentification2', 'generic_id(d, node)'),
                ('contact', 'OtherContact1',
                 'OtherContact { channel: required(d, node, b"ChanlTp"), identification: optional(d, node, b"Id") }')):
            constant = component.upper()
            body += ['let %s_nodes = %s;' % (name, 'of_type(types, schema::%s)' % constant
                                             if self.has_type(constant) else 'Vec::new()'),
                     'let mut %ss = Vec::new();' % name,
                     'for &node in &%s_nodes {' % name,
                     '    %ss.push(%s);' % (name, item),
                     '}']
        self.imports |= {'tagged', 'texts', 'generic_id', 'of_type', 'Leaves', 'OtherContact', 'child', 'text',
                         'below', 'optional', 'required'}
        body += ['let l = Leaves {', '    document,'] + [
            '    %s: &%s,' % (k, k) for k in ('lines', 'line_nodes', 'organisation_ids', 'organisation_id_nodes',
                                             'person_ids', 'person_id_nodes', 'contacts', 'contact_nodes')] + ['};']
        for _, _, lines in self.lists.values():
            body += [''] + lines
        body += ['', 'let root = 0;', 'let Some(root) = child(d, root, b"%s") else { return false };'
                 % self.dictionary.message.get('xmlTag')]
        for lines in head:
            body += lines or []
        crate = self.message.replace('.', '')
        body += ['%s::is_valid_message(Message { %s })' % (
            crate, ', '.join(f if f == e else '%s: %s' % (f, e) for f, e in members))]
        self.imports.add('Message')
        functions = [text for _, text in self.functions.values()]
        if extra := EXTRA.get(self.message):
            functions.insert(0, extra)
        return ''.join([
            '//! Generated by tools/gen_message.py from `%s`\'s structs and the eRepository. Don\'t edit.\n\n' % crate,
            self.uses(crate, '\n'.join(functions + body)),
            '\n',
            '\n'.join(functions),
            '\n/// Builds the message, lists innermost first, and checks it.\n#[total]\n',
            'pub fn is_valid(document: &Document, types: &[usize]) -> bool {\n',
            ''.join('    %s\n' % l if l else '\n' for l in body),
            '}\n'])

    def uses(self, crate, code):
        words = set(re.findall(r'\b[A-Za-z_]\w*\b', code))
        called = {name for name in words if re.search(r'(?<![.\w:])%s\(' % name, code)}
        elements = ['child', 'text', 'currency', 'optional', 'required', 'choice', 'optional_choice',
                    'required_choice', 'money', 'optional_money', 'required_money', 'of_type', 'tagged', 'texts',
                    'below', 'name_and_address', 'generic_id', 'optional_party', 'required_party', 'optional_agent',
                    'optional_account', 'optional_frequency', 'tax_record', 'tax', 'mandate', 'is_boolean', 'tax_detail',
                    'typed_amount', 'adjustment', 'line_identification', 'document_line', 'referred_document',
                    'security', 'structured_remittance']
        types = [n for n in ('Leaves', 'Parts', 'Lists') if n in words]
        groups = [('elements', [n for n in elements if n in called] + types)]
        for module, names in (('account', ['CodeOrProprietary']), ('party', ['OtherContact']),
                              ('reporting', ['CreditorAgentInstruction', 'RemittanceLocationData',
                                             'RemittanceLocation', 'RegulatoryAuthority', 'RegulatoryDetails',
                                             'RegulatoryReporting']),
                              ('settlement', ['Settlement']), ('remittance', ['Structured']), ('tax', ['TaxRecord'])):
            groups.append((module, [n for n in names if n in words]))
        for home in SHARED.get(self.message, []) + [crate]:
            groups.append((home, sorted(n for n in words if self.home.get(n) == home)))
        groups[1:1] = []
        out = ['use %s::%s;\n' % (m, n[0] if len(n) == 1 else '{%s}' % ', '.join(n)) for m, n in groups if n]
        return ''.join(out) + 'use xml::Document;\nuse super::schema;\n'


def main():
    command, message = sys.argv[1:]
    assert command == 'bind', command
    directory = 'messages/%s/%s/' % (message.split('.')[0], message)
    structs, enums, home = {}, {}, {}
    for crate, path in [(c, 'common/%s/' % c) for c in SHARED.get(message, [])] + [(message.replace('.', ''), directory)]:
        found = parse_source(open(path + 'src/lib.rt').read())
        structs.update(found[0])
        enums.update(found[1])
        home.update({name: crate for part in found for name in part})
    dictionary = Dictionary(MESSAGES[message])
    source = Binder(message, dictionary, structs, enums, home).source()
    if dictionary.unmatched:
        sys.exit('%d fields have no element' % dictionary.unmatched)
    sys.stdout.write(source)


if __name__ == '__main__':
    main()
