#!/usr/bin/env python3
"""Tests a message reader's XML against an independent parser (Python's expat).

Two checks on the documents `sweep_reader.py` builds:

- A rewrite that XML says changes nothing (declarations, comments, white space, quoting,
  character references) is still accepted. That every good document is accepted isn't proved.
- A randomly damaged document that is accepted is well formed to expat too. That is proved, but
  against this repository's transcription of XML; this checks the transcription.

    bazel build //messages/pain/pain.001/check && python3 -I -B tools/fuzz_reader.py
    MESSAGE=pain.002 ...    MESSAGE=pacs.008 ...    SEED=n for other damage
"""
import concurrent.futures
import os
import random
import re
import sys
import xml.parsers.expat

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import sweep_reader as sweep  # noqa: E402

DECLARATIONS = [
    '<?xml version="1.0"?>',
    '<?xml version="1.0" encoding="UTF-8"?>',
    "<?xml version='1.0' encoding='utf-8'?>",
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
    '<?xml version = "1.0" ?>',
]

TOKEN = re.compile(r'(<[^>]*>)')


def between(text, filler):
    """`filler()` between every two tags that have no character data between them."""
    return re.sub(r'(?<=>)(?=<)', lambda m: filler(), ''.join(text))


def outside_leaves(text, filler):
    """As `between`, leaving empty elements empty."""
    parts = TOKEN.split(text)
    out = []
    tags = [p for p in parts if p]
    for here, after in zip(tags, tags[1:] + ['']):
        out.append(here)
        if here.startswith('<') and after.startswith('<'):
            opens = not here.startswith('</') and not here.endswith('/>')
            if not (opens and after.startswith('</')):
                out.append(filler())
    return ''.join(out)


def in_text(text, change):
    """`change` applied to each run of character data."""
    return re.sub(r'(?<=>)([^<]+)(?=<)', lambda m: change(m.group(1)), text)


def rewrites(text):
    """(name, document) for each rewrite."""
    for i, declaration in enumerate(DECLARATIONS):
        yield 'declaration %d' % i, declaration + text
        yield 'declaration %d, newline' % i, declaration + '\n' + text
    yield 'byte order mark', '\ufeff' + text
    yield 'byte order mark and declaration', '\ufeff' + DECLARATIONS[1] + text
    for name, space in (('spaces', '  '), ('newlines', '\n'), ('CRLF', '\r\n'), ('tabs', '\t')):
        yield name + ' between tags', outside_leaves(text, lambda: space)
    yield 'comments between tags', outside_leaves(text, lambda: '<!-- a < b & c -->')
    yield 'comment before the root', '<!-- x -->\n' + text
    yield 'comment after the root', text + '\n<!-- x -->\n'
    yield 'comment inside text', in_text(text, lambda s: s[:1] + '<!--x-->' + s[1:])
    yield 'decimal references', in_text(text, lambda s: ''.join('&#%d;' % ord(c) for c in s))
    yield 'hexadecimal references', in_text(text, lambda s: ''.join('&#x%X;' % ord(c) for c in s))
    yield 'one reference', in_text(text, lambda s: s[:-1] + '&#%d;' % ord(s[-1]))
    yield 'spaces before >', re.sub(r'(?<![?/-])>', ' >', text)
    yield 'newlines before >', re.sub(r'(?<![?/-])>', '\n>', text)
    yield 'single quotes', re.sub(r'="([^"]*)"', r"='\1'", text)
    yield 'spaces around =', re.sub(r'="', ' = "', text)
    yield 'newlines between attributes', re.sub(r' (?=\w+=")', '\n\t', text)
    yield 'trailing newline', text + '\n'
    # Other two-character values, for the free text the builder writes as `ab`.
    for name, value in (('two-byte', '\u00e9\u00fc'), ('three-byte', '\u20ac\u4e2d'), ('four-byte', '\U0001d11e\U0001f600'),
                        ('predefined entities', '&lt;&amp;'), ('quote entities', '&apos;&quot;'),
                        ('literal > and quote', '>"'), ('brackets', ']]'), ('spaces', '  '),
                        ('line break', '\n\t')):
        yield name + ' in text', text.replace('>ab<', '>' + value + '<')


PIECES = [b'<', b'>', b'/', b'=', b'"', b"'", b'&', b';', b'#', b'!', b'-', b'?', b' ', b'a', b'x', b'0',
          b']]>', b'<!--', b'-->', b'&amp;', b'&#0;', b'&#x110000;', b'\x00', b'\x01', b'\x80', b'\xc0\xaf',
          b'\xed\xa0\x80', b'\xef\xbb\xbf', b'<a>', b'</a>', b'<a/>', b' a="1"', b'<?xml?>', b'\xff']


def damage(data, random_):
    data = bytearray(data)
    for _ in range(random_.choice((1, 1, 1, 2, 3))):
        at = random_.randrange(len(data) + 1)
        what = random_.randrange(5)
        if what == 0:
            data[at:at] = random_.choice(PIECES)
        elif what == 1:
            del data[at:at + random_.choice((1, 1, 2, 5, 20))]
        elif what == 2:
            data[at:at + 1] = random_.choice(PIECES)
        elif what == 3:
            data[at:at] = data[at:at + random_.choice((1, 3, 8, 30))]
        else:
            # Near a tag, where the grammar is.
            near = data.find(b'<', at)
            at = near if near >= 0 else at
            data[at:at] = random_.choice(PIECES)
    return bytes(data)


def well_formed(data):
    parser = xml.parsers.expat.ParserCreate()
    try:
        parser.Parse(data, True)
    except xml.parsers.expat.ExpatError:
        return False
    return True


def accepted(data):
    result = sweep.subprocess.run([sweep.CHECK], input=data, capture_output=True, timeout=60)
    assert result.returncode in (0, 1), (result.returncode, result.stderr[:300], data[:300])
    return result.returncode == 0


def main():
    random_ = random.Random(int(os.environ.get('SEED', '1')))
    failures = []
    documents = []
    for method in sweep.METHODS:
        documents.append(sweep.text_of(sweep.build(0, 'Document', 0, method)))
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        cases = []
        for n, text in enumerate(documents):
            assert accepted(text.encode()), 'the document itself is refused'
            for name, rewritten in rewrites(text):
                assert well_formed(rewritten.encode()), 'expat refuses the rewrite: ' + name
                cases.append(('document %d: %s is refused' % (n, name), rewritten.encode()))
        for (what, _), ok in zip(cases, pool.map(accepted, [data for _, data in cases])):
            if not ok:
                failures.append(what)
        print('%d rewrites, %d refused' % (len(cases), len(failures)))

        damaged = [damage(random_.choice(documents).encode(), random_) for _ in range(20000)]
        passed = wrong = 0
        for data, ok in zip(damaged, pool.map(accepted, damaged)):
            if ok:
                passed += 1
                if not well_formed(data):
                    wrong += 1
                    failures.append('accepted, but expat refuses it: %r' % data[:200])
        print('%d damaged documents, %d accepted, %d of those not well formed'
              % (len(damaged), passed, wrong))
    for failure in failures[:20]:
        print(failure)
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
