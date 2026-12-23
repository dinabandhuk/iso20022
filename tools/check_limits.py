#!/usr/bin/env python3
"""Compares a message reader's limits with the dictionary's, value by value.

For every element of the sweep's full documents, puts values just inside and just outside the
facets of its eRepository type in its place and runs the checker. A difference is either a bug or a
rule between fields, so read each one.

    bazel build //messages/pain/pain.001/check && python3 -I tools/check_limits.py
    bazel build //messages/pain/pain.002/check && MESSAGE=pain.002 python3 -I tools/check_limits.py
    bazel build //messages/pacs/pacs.008/check && MESSAGE=pacs.008 python3 -I tools/check_limits.py
"""
import concurrent.futures
import importlib.util
import os
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('sweep', os.path.join(os.path.dirname(__file__), 'sweep_reader.py'))
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)

X = '{http://www.omg.org/XMI}'
XSI = '{http://www.w3.org/2001/XMLSchema-instance}type'
tree = ET.parse('reference/eRepository/eRepository.formatted.xml')
by_id = {e.get(X + 'id'): e for e in tree.iter() if e.get(X + 'id')}

def kind(e):
    return (e.get(XSI) or e.tag).split(':')[-1]

def target(m):
    return by_id[m.get('complexType') or m.get('simpleType') or m.get('type')]

# The simple type of every leaf, by path.
simple = {}

def walk(elements, path):
    for m in elements:
        t = target(m)
        inner = path + '/' + m.get('xmlTag')
        if t.findall('messageElement'):
            walk(t.findall('messageElement'), inner)
        else:
            simple[inner] = t

NAME = {'pain.001': 'CustomerCreditTransferInitiationV13',
        'pain.002': 'CustomerPaymentStatusReportV15',
        'pacs.002': 'FIToFIPaymentStatusReportV16',
        'pacs.008': 'FIToFICustomerCreditTransferV14'}[sweep.MESSAGE]
message = next(e for e in tree.iter() if e.get('name') == NAME and e.get('xmlTag'))
walk(message.findall('messageBuildingBlock'), 'Document/' + message.get('xmlTag'))

def wire_codes(code_set):
    """The values a code set takes: its own entries, named on the wire by its parent's."""
    own = code_set.findall('code')
    parent = by_id.get(code_set.get('trace'))
    names = {} if parent is None else {c.get('name'): c.get('codeName') for c in parent.findall('code')}
    wire = [c.get('codeName') or names.get(c.get('name')) for c in own]
    assert all(wire), code_set.get('name')
    others = [v for v in names.values() if v and v not in wire]
    return wire, others

def decimals(t):
    total, fraction = int(t.get('totalDigits')), int(t.get('fractionDigits', t.get('totalDigits')))
    yield '1' * total, True
    yield '1' * (total + 1), False
    if 0 < fraction < total:
        yield '1' * (total - fraction) + '.' + '1' * fraction, True
        yield '1.' + '1' * (fraction + 1), False
    elif fraction == 0:
        yield '1.5', False
    yield '-1', t.get('minInclusive') != '0'
    yield 'a', False

def cases(t, sample):
    """(value, whether the dictionary allows it)."""
    k = kind(t)
    if t.get('totalDigits'):
        yield from decimals(t)
    elif k == 'CodeSet' and t.findall('code') and not t.get('name').startswith('External'):
        # External lists change between releases: the reader checks their length only.
        wire, others = wire_codes(t)
        for v in wire:
            yield v, True
        for v in others[:8]:
            yield v, False
        yield 'ZZZZ', False
        yield wire[0].lower(), False
    elif k in ('Date', 'DateTime', 'Time', 'Year', 'Indicator', 'Binary', 'Boolean'):
        yield 'x', False
    else:
        pattern = t.get('pattern')
        low, high = t.get('minLength'), t.get('maxLength')
        def fits(v):
            if pattern and not re.fullmatch(pattern, v):
                return False
            if t.get('length') and len(v) != int(t.get('length')):
                return False
            return (not low or len(v) >= int(low)) and (not high or len(v) <= int(high))
        values = [sample, sample[:-1], sample + 'A', sample + '1', sample.lower(), ' ' + sample]
        if high:
            h = int(high)
            values += ['a' * h, 'a' * (h + 1), '\u00e9' * h, '\u00e9' * (h + 1)]
        for v in values:
            if v:
                # The IBAN's check digits are a rule of ISO 13616, beyond the pattern.
                if t.get('name') == 'IBAN2007Identifier' and v != sample and fits(v):
                    continue
                yield v, fits(v)

def main():
    jobs = {}
    for method in sweep.METHODS:
        for variant in range(3):
            root = sweep.build(0, 'Document', variant, method)
            def visit(node, path):
                if node[3]:
                    for child in node[3]:
                        visit(child, path + '/' + child[0])
                    return
                if (path, method) in done:
                    return
                done.add((path, method))
                kept = node[1]
                for value, allowed in cases(simple[path], kept):
                    node[1] = escape(value)
                    jobs.setdefault((path, value, allowed), []).append(sweep.text_of(root))
                node[1] = kept
            if variant == 0:
                done = set()
            visit(root, 'Document')
    print('%d values' % len(jobs), file=sys.stderr)
    def run(item):
        (path, value, allowed), texts = item
        # A value the dictionary allows must be accepted in some document; one it forbids, in none.
        return path, value, allowed, any(sweep.accepted(t) for t in texts)
    differences = 0
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        for path, value, allowed, accepted in pool.map(run, jobs.items()):
            if allowed != accepted:
                differences += 1
                name = simple[path].get('name')
                print('%s (%s): %r is %s' % (path, name, value,
                      'refused' if allowed else 'accepted'), flush=True)
    print('%d differences' % differences)
    sys.exit(1 if differences else 0)

if __name__ == '__main__':
    main()
