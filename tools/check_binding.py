#!/usr/bin/env python3
"""Checks that each name in a reader's `bind.rt` reads the element of that name.

The proofs don't say which element reaches which field, and `sweep_reader.py` only shows that each
value is looked at: two fields of one type could be swapped unnoticed. Here each `field: ...b"Tag"`
and `let name = ...b"Tag"` must use the dictionary's name for the tag, in snake case, or be one of
the shorter names below, each read and accepted by hand.

A `field: variable` must use a variable whose name ends in the field's. It reads the text, so tags
read into a tuple or passed by position (the number it prints as unchecked) are left to review.

    python3 -I tools/check_binding.py
"""
import re
import sys
import xml.etree.ElementTree as ET

READERS = ('pain/pain.001', 'pain/pain.002', 'pacs/pacs.002', 'pacs/pacs.008')

# (name in Rust, tag) where the name isn't the dictionary's.
SHORTER = {
    ('amendment', 'AmdmntInfDtls'),
    ('original_group', 'OrgnlGrpInf'),
    ('effective_settlement_date', 'FctvIntrBkSttlmDt'),
    ('acceptance', 'AccptncDtTm'),
    ('additional_dates', 'AddtlDtTm'),
    ('information', 'AddtlInf'),
    ('additional', 'AddtlRmtInf'),
    ('line', 'AdrLine'),
    ('value', 'Amt'),
    ('cls', 'CLSTm'),
    ('credit', 'CdtAdvc'),
    ('credit', 'CdtDtTm'),
    ('m', 'CdtTrfMndt'),
    ('creditor_scheme', 'CdtrSchmeId'),
    ('from', 'ChqFr'),
    ('cheque', 'ChqInstr'),
    ('maturity_date', 'ChqMtrtyDt'),
    ('number', 'ChqNb'),
    ('kind', 'ChqTp'),
    ('charges', 'ChrgsAmt'),
    ('debit', 'DbtAdvc'),
    ('indicator', 'DbtCdtRptgInd'),
    ('debit', 'DbtDtTm'),
    ('control_sum', 'DtldCtrlSum'),
    ('count', 'DtldNbOfTxs'),
    ('status', 'DtldSts'),
    ('binary', 'ElctrncSgntr'),
    ('end_to_end', 'EndToEndId'),
    ('e', 'EqvtAmt'),
    ('agent', 'FXAgt'),
    ('from', 'FrTm'),
    ('status', 'GrpSts'),
    ('instructed_agent', 'InstdRmbrsmntAgt'),
    ('instructed_agent_account', 'InstdRmbrsmntAgtAcct'),
    ('instructing_agent', 'InstgRmbrsmntAgt'),
    ('instructing_agent_account', 'InstgRmbrsmntAgtAcct'),
    ('instruction', 'InstrId'),
    ('information', 'InstrInf'),
    ('amount', 'IntrBkSttlmAmt'),
    ('interbank_amount', 'IntrBkSttlmAmt'),
    ('interbank_date', 'IntrBkSttlmDt'),
    ('settlement_date', 'IntrBkSttlmDt'),
    ('intermediary_1', 'IntrmyAgt1'),
    ('intermediary_agent_1', 'IntrmyAgt1'),
    ('intermediary_agent_1_account', 'IntrmyAgt1Acct'),
    ('intermediary_2', 'IntrmyAgt2'),
    ('intermediary_agent_2', 'IntrmyAgt2'),
    ('intermediary_agent_2_account', 'IntrmyAgt2Acct'),
    ('intermediary_3', 'IntrmyAgt3'),
    ('intermediary_agent_3', 'IntrmyAgt3'),
    ('intermediary_agent_3_account', 'IntrmyAgt3Acct'),
    ('memo', 'MemoFld'),
    ('identification', 'MndtId'),
    ('mandate', 'MndtRltdInf'),
    ('creditor_agent', 'OrgnlCdtrAgt'),
    ('creditor_agent_account', 'OrgnlCdtrAgtAcct'),
    ('creditor_scheme', 'OrgnlCdtrSchmeId'),
    ('creation_date_time', 'OrgnlCreDtTm'),
    ('control_sum', 'OrgnlCtrlSum'),
    ('debtor', 'OrgnlDbtr'),
    ('debtor_account', 'OrgnlDbtrAcct'),
    ('debtor_agent', 'OrgnlDbtrAgt'),
    ('debtor_agent_account', 'OrgnlDbtrAgtAcct'),
    ('final_collection_date', 'OrgnlFnlColltnDt'),
    ('frequency', 'OrgnlFrqcy'),
    ('mandate_identification', 'OrgnlMndtId'),
    ('message_identification', 'OrgnlMsgId'),
    ('message_name_identification', 'OrgnlMsgNmId'),
    ('number_of_transactions', 'OrgnlNbOfTxs'),
    ('identification', 'OrgnlPmtInfId'),
    ('reason', 'OrgnlRsn'),
    ('tracking_days', 'OrgnlTrckgDays'),
    ('original', 'OrgnlTxRef'),
    ('identification', 'PmtId'),
    ('identification', 'PmtInfId'),
    ('status', 'PmtInfSts'),
    ('method', 'PmtMtd'),
    ('signature', 'PmtSgntr'),
    ('payment_type', 'PmtTpInf'),
    ('pooling_adjustment', 'PoolgAdjstmntDt'),
    ('rate', 'PreAgrdXchgRate'),
    ('previous_instructing_1', 'PrvsInstgAgt1'),
    ('previous_instructing_2', 'PrvsInstgAgt2'),
    ('previous_instructing_3', 'PrvsInstgAgt3'),
    ('requested_advice', 'ReqdAdvcTp'),
    ('collection_date', 'ReqdColltnDt'),
    ('execution_date', 'ReqdExctnDt'),
    ('reject', 'RjctTm'),
    ('identification', 'RmtId'),
    ('remittance', 'RmtInf'),
    ('source', 'SrcCcy'),
    ('account', 'SttlmAcct'),
    ('method', 'SttlmMtd'),
    ('time_indication', 'SttlmTmIndctn'),
    ('time_request', 'SttlmTmReq'),
    ('third_agent', 'ThrdRmbrsmntAgt'),
    ('third_agent_account', 'ThrdRmbrsmntAgtAcct'),
    ('till', 'TillTm'),
    ('kind', 'Tp'),
    ('tracker', 'TrckrData'),
    ('target', 'TrgtCcy'),
    ('total_amount', 'TtlIntrBkSttlmAmt'),
    ('transaction', 'TxId'),
    ('own', 'TxInfAndSts'),
    ('status', 'TxSts'),
    ('unit', 'UnitCcy'),
    ('rate', 'XchgRate'),
    ('exchange', 'XchgRateData'),
    ('exchange_rate', 'XchgRateInf'),
    ('expiry', 'XpryDtTm'),
}

PATTERNS = (
    r'^\s*(\w+): [^\n]*?b"(\w+)"',
    r'^\s*let (?:mut )?(\w+)(?:: [^=\n]+)? = [^\n]*?b"(\w+)"',
)


def snake(name):
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', '_', name).lower()


def pairs(source):
    for pattern in PATTERNS:
        for name, tag in re.findall(pattern, source, re.M):
            # `at` is the component being entered, and `x_nodes` the repeated element `x`.
            if name != 'at':
                yield re.sub(r'_nodes$', '', name), tag


def main():
    tree = ET.parse('reference/eRepository/eRepository.formatted.xml')
    names = {}
    for element in tree.iter():
        if element.get('xmlTag') and element.get('name'):
            names.setdefault(element.get('xmlTag'), set()).add(snake(element.get('name')))
    used, failures, checked, tags = set(), 0, 0, 0
    for message in READERS:
        path = 'messages/%s/reader/src/bind.rt' % message
        source = open(path).read()
        tags += len(re.findall(r'b"[A-Z]\w*"', source))
        for field, variable in re.findall(r'(?<![\w:])(\w+): ([a-z_]\w*)(?:\.\w+)?(?=\s*[,}\n])', source):
            # `node: usize` is a parameter, not a field.
            if field != 'node' and not variable.endswith(field):
                failures += 1
                print('%s: `%s` is filled from `%s`' % (path, field, variable))
        for name, tag in pairs(source):
            checked += 1
            if name in names.get(tag, ()):
                continue
            if (name, tag) in SHORTER:
                used.add((name, tag))
                continue
            failures += 1
            print('%s: `%s` reads <%s>, which the dictionary calls %s'
                  % (path, name, tag, ', '.join(sorted(names.get(tag, ['nothing'])))))
    for name, tag in sorted(SHORTER - used):
        failures += 1
        print('unused entry: (%r, %r)' % (name, tag))
    print('%d names checked, %d wrong, %d tags unchecked' % (checked, failures, tags - checked))
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
