#!/usr/bin/env python3
"""Checks that a message reader looks at every value.

Builds documents holding every element of the generated table, two of each repeated one, and
confirms that the checker accepts each document and refuses it with any one value emptied.

    bazel build //messages/pain/pain.001/check && python3 -I tools/sweep_reader.py
    bazel build //messages/pain/pain.002/check && MESSAGE=pain.002 python3 -I tools/sweep_reader.py
    bazel build //messages/pacs/pacs.002/check && MESSAGE=pacs.002 python3 -I tools/sweep_reader.py
    bazel build //messages/pacs/pacs.008/check && MESSAGE=pacs.008 python3 -I tools/sweep_reader.py
"""
import concurrent.futures
import os
import re
import subprocess
import sys

MESSAGE = os.environ.get('MESSAGE', 'pain.001')
ROOT = 'messages/%s/%s/' % (MESSAGE.split('.')[0], MESSAGE)
VERSION = {'pain.001': 'pain.001.001.13', 'pain.002': 'pain.002.001.15',
           'pacs.002': 'pacs.002.001.16', 'pacs.008': 'pacs.008.001.14'}[MESSAGE]
CHECK = os.environ.get('CHECK', 'bazel-bin/' + ROOT + 'check/check')
schema = open(ROOT + 'reader/src/schema.rt').read()
types = [(n, int(f), int(c), ch == 'true', cur == 'true') for n, f, c, ch, cur in re.findall(
    r'// \d+: (\w+)\n    Type \{ first: (\d+), count: (\d+), choice: (\w+), currency: (\w+) \}', schema)]
fields = [(t, int(a), int(m), int(o)) for t, a, m, o in re.findall(
    r'Field \{ tag: b"(\w+)", min: (\d+), max: (\d+), of: (\d+) \}', schema)]

SAMPLES = {
    'ISODate': '2023-06-15', 'ISODateTime': '2023-06-15T09:30:00', 'ISOYear': '2023',
    'ActiveOrHistoricCurrencyCode': 'EUR', 'ActiveCurrencyCode': 'EUR', 'CountryCode': 'DE',
    'IBAN2007Identifier': 'DE89370400440532013000', 'BICFIDec2014Identifier': 'DEUTDEFF',
    'AnyBICDec2014Identifier': 'DEUTDEFF', 'LEIIdentifier': '529900T8BM49AURSDO55',
    'UUIDv4Identifier': 'f47ac10b-58cc-4372-a567-0e02b2c3d479', 'UTIIdentifier': 'A' * 18 + '00',
    'Max15NumericText': '1', 'DecimalNumber': '1', 'Number': '1', 'BaseOneRate': '1.5', 'PercentageRate': '1.5',
    'Exact2NumericText': '12', 'Exact4AlphaNumericText': 'AB12', 'PhoneNumber': '+49-123',
    'Max10KBinary': 'YWJj', 'BatchBookingIndicator': 'true', 'TrueFalseIndicator': 'false',
    'ActiveOrHistoricCurrencyAndAmount': '1', 'ActiveCurrencyAndAmount': '1',
    'Authorisation1Code': 'AUTH', 'ChargeBearerType1Code': 'DEBT', 'Priority2Code': 'HIGH', 'AdviceType1Code': 'ADWD',
    'ChequeType2Code': 'DRFT', 'ChequeDelivery1Code': 'MLFA', 'Frequency6Code': 'MNTH',
    'MandateClassification1Code': 'FIXE', 'RegulatoryReportingType1Code': 'CRED',
    'RemittanceLocationMethod2Code': 'POST', 'AddressType2Code': 'HOME', 'CreditDebitCode': 'CRDT',
    'NamePrefix2Code': 'DOCT', 'PreferredContactMethod2Code': 'MAIL', 'ExchangeRateType1Code': 'SPOT',
    'TaxRecordPeriod1Code': 'MM01',
    'ISOTime': '09:30:00', 'HexBinaryText': '0aF9', 'SHA256SignatureText': 'AB12' * 16,
    'Priority3Code': 'URGT', 'Instruction4Code': 'PHOA',
    'ClearingChannel2Code': 'RTGS', 'SequenceType3Code': 'RCUR', 'PaymentMethod4Code': 'TRF',
}

def sample(name, method, path=''):
    if MESSAGE == 'pacs.008':
        if name == 'SettlementMethod1Code':
            return method.split('-')[1]
        # Two transactions of 1 each.
        if path.endswith('GrpHdr/NbOfTxs'):
            return '2'
        if path.endswith('GrpHdr/TtlIntrBkSttlmAmt'):
            return '2'
    if name == 'PaymentMethod3Code' or name == 'SettlementMethod1Code':
        return method
    # Every direct debit mandate here has amendment details, which only `true` allows.
    if name == 'TrueFalseIndicator' and MESSAGE in ('pain.002', 'pacs.002'):
        return 'true'
    if name in SAMPLES:
        return SAMPLES[name]
    assert re.fullmatch(r'Max\d+Text|External\w+Code', name), name
    return 'ab'

# What the message's cross-field rules keep out of a document of each kind, by path suffix.
REIMBURSEMENT = [a + b for a in ('InstgRmbrsmntAgt', 'InstdRmbrsmntAgt', 'ThrdRmbrsmntAgt') for b in ('', 'Acct')]
EXCLUDED = {
    'INDA': ['SttlmInf/ClrSys', 'OrgnlGrpInfAndSts/GrpSts'] + REIMBURSEMENT,
    'COVE': ['SttlmInf/ClrSys', 'SttlmInf/SttlmAcct', 'OrgnlGrpInfAndSts/StsRsnInf/AddtlInf'],
    'CLRG': ['SttlmInf/SttlmAcct', 'OrgnlGrpInfAndSts/GrpSts'] + REIMBURSEMENT,
}
# pacs.008 puts some things at one level only: in the header (HEADER) or in each transaction.
HEADER = ['CdtTrfTxInf/InstgAgt', 'CdtTrfTxInf/InstdAgt', 'CdtTrfTxInf/PmtTpInf', 'CdtTrfTxInf/IntrBkSttlmDt',
          'AddtlDtTm/XpryDtTm']
TRANSACTION = ['GrpHdr/InstgAgt', 'GrpHdr/InstdAgt', 'GrpHdr/PmtTpInf', 'GrpHdr/IntrBkSttlmDt', 'GrpHdr/XpryDtTm',
               'GrpHdr/TtlIntrBkSttlmAmt']
METHODS = {'pain.001': ('TRF', 'CHK'), 'pain.002': ('INDA', 'COVE', 'CLRG'),
           'pacs.002': ('INDA', 'COVE', 'CLRG'), 'pacs.008': ('HEADER-INDA', 'EACH-COVE', 'EACH-CLRG')}[MESSAGE]
if MESSAGE == 'pacs.008':
    # An instructed amount in the settlement currency takes no exchange rate.
    EXCLUDED['HEADER-INDA'] = EXCLUDED['INDA'] + HEADER + ['CdtTrfTxInf/XchgRate']
    EXCLUDED['EACH-COVE'] = EXCLUDED['COVE'] + TRANSACTION
    EXCLUDED['EACH-CLRG'] = EXCLUDED['CLRG'] + TRANSACTION
EXCLUDED.update({
    'TRF': ['CdtTrfTxInf/PmtTpInf', 'CdtTrfTxInf/UltmtDbtr', 'CdtTrfTxInf/InstrForDbtrAgt', 'CdtTrfTxInf/ChrgBr',
            'ChqInstr'],
    'CHK': ['PmtInf/PmtTpInf', 'PmtInf/UltmtDbtr', 'PmtInf/InstrForDbtrAgt', 'PmtInf/ChrgBr', 'CdtrAcct'],
})

def build(of, path, variant, method):
    """A node: [tag, value or None, attribute or None, children]."""
    name, first, count, choice, currency = types[of]
    tag = path.rsplit('/', 1)[-1]
    if count == 0:
        code = 'EUR'
        # Another currency than the settlement amount's, so that a rate is called for.
        if MESSAGE == 'pacs.008' and path.endswith('CdtTrfTxInf/InstdAmt') and not method.startswith('HEADER'):
            code = 'USD'
        return [tag, sample(name, method, path), code if currency else None, []]
    own = fields[first:first + count]
    if choice:
        own = [own[variant % count]]
    children = []
    for child, low, most, child_of in own:
        inner = path + '/' + child
        if any(inner.endswith(x) for x in EXCLUDED[method]):
            continue
        for _ in range(1 if most == 1 else 2):
            children.append(build(child_of, inner, variant, method))
    return [tag, None, None, children]

def leaves(node):
    if not node[3]:
        yield node
    for child in node[3]:
        yield from leaves(child)

def render(node):
    tag, value, currency, children = node
    attribute = '' if currency is None else ' Ccy="%s"' % currency
    body = value if not children else ''.join(map(render, children))
    return '<%s%s>%s</%s>' % (tag, attribute, body, tag)

def text_of(root):
    return render(root).replace('<Document>', '<Document xmlns="urn:iso:std:iso:20022:tech:xsd:%s">' % VERSION, 1)

def accepted(text):
    result = subprocess.run([CHECK], input=text.encode(), capture_output=True, timeout=60)
    assert result.returncode in (0, 1), (result.returncode, result.stderr)
    return result.returncode == 0

def main():
    failures, cases = [], 0
    for method in METHODS:
        for variant in range(3):
            root = build(0, 'Document', variant, method)
            if not accepted(text_of(root)):
                failures.append('%s variant %d: the full document is refused' % (method, variant))
                continue
            paths = []
            def walk(node, path):
                if not node[3]:
                    paths.append((path, node))
                for child in node[3]:
                    walk(child, path + '/' + child[0])
            walk(root, 'Document')
            def damaged():
                for path, node in paths:
                    for slot, what in ((1, ''), (2, '@Ccy')):
                        if node[slot] is None:
                            continue
                        kept, node[slot] = node[slot], ''
                        yield path + what, text_of(root)
                        node[slot] = kept
            with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
                running = {}
                cases_of = damaged()
                while True:
                    for what, text in cases_of:
                        running[pool.submit(accepted, text)] = what
                        if len(running) >= 4 * os.cpu_count():
                            break
                    if not running:
                        break
                    done, _ = concurrent.futures.wait(running, return_when=concurrent.futures.FIRST_COMPLETED)
                    for future in done:
                        cases += 1
                        what = running.pop(future)
                        if future.result():
                            failure = '%s variant %d: empty %s is accepted' % (method, variant, what)
                            failures.append(failure)
                            print(failure, flush=True)
    print('%d damaged documents' % cases)
    seen = set()
    for f in failures:
        key = f.split(': ', 1)[1]
        if key not in seen:
            seen.add(key)
            print(f)
    print('%d distinct failures' % len(seen))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
