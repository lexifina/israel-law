"""Adds two texts that the Basic Laws rely on to the israel-law repository, as new commits on top of main
(append-only: nothing is rewritten; the working tree is never checked out).

    python -X utf8 tools/constitution/append_founding_texts.py --repo DIR --src DIR [--dry-run]

What it does:

1. Reads, from --src (downloading them when missing):
   - the Open Law Book transcriptions on Hebrew Wikisource (fixed revisions, WIKI below) of
     * the Declaration of the Establishment of the State of Israel, as published in Iton Rishmi No. 1 of
       14 May 1948, p. 1 (named by section 1 of Basic Law: Human Dignity and Liberty and section 1 of Basic Law:
       Freedom of Occupation), and
     * Basic Law: The State Budget for the Years 2009 to 2016 (Special Provisions) (Temporary Provision), as amended
       by Amendments 1 to 4 (Sefer HaHukim 2196, 2245, 2391, 2397, 2494);
   - the Knesset's official compilation of the Basic Laws (COMPILATION_URL), and
   - the Sefer HaHukim texts of that Basic Law and its four amendments already held in this repository under
     רשומות/ספר-החוקים/ (read with git from --repo).
2. Splits each text into files (the declaration into its 20 paragraphs, the Basic Law into its 5 sections, one
   line per subsection or paragraph) and checks every line against the official texts, letters only (pdftotext
   loses the order of punctuation and figures in right-to-left lines):
   - declaration: every paragraph occurs in the Knesset compilation, except four spellings in which the
     compilation modernises the 1948 gazette text (VARIANTS: תפלה, המנהלת, מושתתה, בטחון);
   - Basic Law: every line occurs in the Knesset compilation or in the Sefer HaHukim amendment that wrote it
     (section 1(a)(2): the 2010 amendment prints "לפני הממשלה", the compilation "בפני הממשלה"; the gazette
     wording is kept). Two editorial changes are made to the transcription so that it reads as the amendments
     print it: "יראו, לעניין" (FIX).
   It prints "N/N match" for each and stops on any mismatch.
3. Makes two commits, oldest first, with git plumbing (only the trees along each path):
   - the declaration, under חקיקה/אחר/1948/הכרזה-על-הקמת-מדינת-ישראל/, authored by the Provisional State
     Council, author date clamped to 1970-01-01 (the true date, 1948-05-14, is in the In-force trailer);
   - the Basic Law, under חקיקה/חוקי-יסוד/תקציב-המדינה-לשנים-2009-עד-2016-הוראות-מיוחדות-הוראת-שעה/, as last
     amended (Amendment No. 4, Sefer HaHukim 2494 of 9 July 2015, in force on publication: Interpretation Law
     5741-1981 s.10(a)), with this script.
   Committer: Lexifina <israel-law@lexifina.com>, now (never earlier than main's last committer date), one second
   apart. main is moved to the last commit locally; nothing is pushed.

Only the Python standard library is used (plus git and pdftotext).
"""
import argparse
import difflib
import hashlib
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request

COMPILATION_URL = 'https://m.knesset.gov.il/Activity/Legislation/documents/knesset_laws.pdf'
WIKI = {'decl': ('הכרזה על הקמת מדינת ישראל', 2901781),
        'bl': ('חוק-יסוד: תקציב המדינה לשנים 2009 עד 2016 (הוראות מיוחדות) (הוראת שעה)', 1418543)}
UA = {'User-Agent': 'lexifina-law-corpus/1.0'}
VARIANTS = [('מתפלה', 'מתפילה'), ('המנהלת', 'המינהלת'), ('מושתתהעל', 'מושתתעל'), ('בטחון', 'ביטחון')]
FIX = [('יראו לענין {{ח:חיצוני', 'יראו, לעניין {{ח:חיצוני'), ('יראו לעניין {{ח:חיצוני', 'יראו, לעניין {{ח:חיצוני')]
DECL_DIR = 'חקיקה/אחר/1948/הכרזה-על-הקמת-מדינת-ישראל'
BL_DIR = 'חקיקה/חוקי-יסוד/תקציב-המדינה-לשנים-2009-עד-2016-הוראות-מיוחדות-הוראת-שעה'
GAZ_RE = r'^רשומות/ספר-החוקים/20(09|10|13|15)/חוק-יסוד-תקציב-המדינה-לשנים-2009-'


def fetch(url, path):
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=120) as r, open(path, 'wb') as f:
            f.write(r.read())
    return open(path, 'rb').read()


def wikitext(src, key):
    title, rev = WIKI[key]
    url = ('https://he.wikisource.org/w/index.php?action=raw&oldid=%d' % rev)
    return fetch(url, os.path.join(src, '%s-%d.wiki' % (key, rev))).decode('utf-8'), url


def letters(s):
    return re.sub(r'[^א-ת]', '', s)


def inline(s):
    s = s.replace('<wbr>', '')
    s = re.sub(r'\{\{ח:(?:חיצוני|פנימי)\|[^|}]*\|([^}]*)\}\}', r'\1', s)
    while True:
        t = re.sub(r'\{\{(?:מוגדל|ממורכז)\|((?:[^{}]|\{\{[^{}]*\}\})*?)\}\}', r'\1', s)
        if t == s:
            break
        s = t
    s = s.replace('{{ח:ת}}', '').replace("'''", '')
    s = re.sub(r'<[^>]+>', '', s)
    return re.sub(r'[ \t]+', ' ', s).strip()


def declaration(w):
    body = w.split('{{ח:סעיף*}}', 1)[1].split('{{ח:סוף}}')[0]
    paras = []
    for p in body.split('{{ח:סעיף*}}'):
        p = inline(p)
        paras.append('\n'.join(x.strip() for x in p.split('\n') if x.strip()))
    return paras


def basic_law(w):
    for a, b in FIX:
        w = w.replace(a, b)
    title = inline(re.search(r'\{\{ח:כותרת\|(.*?)\}\}', w).group(1))
    body = w.split('{{ח:מפריד}}', 1)[1].split('{{ח:חתימות')[0]
    secs = []
    for m in re.finditer(r'\{\{ח:סעיף\|([^|}]*)\|([^|}]*)(?:\|[^}]*)?\}\}(.*?)(?=\{\{ח:סעיף\||$)', body, re.S):
        lines = []
        for x in m.group(3).strip().split('\n'):
            x = x.strip()
            if not x:
                continue
            mm = re.match(r'\{\{ח:(?:ת|תת|תתת|תתתת)(?:\|([^}]*))?\}\}\s*(.*)', x)
            if not mm:
                sys.exit('unparsed line: ' + x[:80])
            lines.append(((mm.group(1) + ' ') if mm.group(1) else '') + inline(mm.group(2)))
        secs.append((m.group(1).strip(), inline(m.group(2)), lines))
    return title, secs


def git(repo, *a, inp=None, env=None):
    r = subprocess.run(['git', '-C', repo, *a], input=inp, capture_output=True, env=env)
    if r.returncode:
        sys.exit('git %s: %s' % (a[0], r.stderr.decode('utf-8', 'replace')))
    return r.stdout.decode('utf-8').strip()


def put(repo, tree, parts, blob):
    """Return a new tree id: `tree` with the blob placed at path `parts` (mktree along that path only)."""
    entries = {}
    if tree:
        for ln in git(repo, '-c', 'core.quotepath=off', 'ls-tree', '-z', tree).split('\0'):
            if ln:
                meta, name = ln.split('\t', 1)
                entries[name] = meta
    if len(parts) == 1:
        entries[parts[0]] = '100644 blob ' + blob
    else:
        sub = entries.get(parts[0])
        entries[parts[0]] = '040000 tree ' + put(repo, sub.split()[2] if sub else None, parts[1:], blob)
    data = ''.join('%s\t%s\0' % (m, n) for n, m in entries.items())
    return git(repo, 'mktree', '-z', '--missing', inp=data.encode('utf-8'))


def commit(repo, parent, files, author, adate, msg, stamp):
    tree = git(repo, 'rev-parse', parent + '^{tree}')
    for p, text in files.items():
        blob = git(repo, 'hash-object', '-w', '--stdin', inp=text.encode('utf-8'))
        tree = put(repo, tree, p.split('/'), blob)
    name, email = author
    cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_AUTHOR_DATE=adate,
                GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL='israel-law@lexifina.com',
                GIT_COMMITTER_DATE='%d +0000' % stamp)
    return git(repo, 'commit-tree', tree, '-p', parent, '-F', '-', inp=msg.encode('utf-8'), env=cenv)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--src', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    repo = os.path.abspath(a.repo)
    os.makedirs(a.src, exist_ok=True)
    pdf = os.path.join(a.src, 'knesset_laws.pdf')
    comp_sha = hashlib.sha256(fetch(COMPILATION_URL, pdf)).hexdigest()
    K = letters(subprocess.run(['pdftotext', '-enc', 'UTF-8', pdf, '-'], capture_output=True, check=True)
                .stdout.decode('utf-8'))
    head = git(repo, 'rev-parse', 'refs/remotes/origin/main')
    gaz = [p for p in git(repo, '-c', 'core.quotepath=off', 'ls-tree', '-r', '--name-only', head,
                          'רשומות/ספר-החוקים/').split('\n') if re.match(GAZ_RE, p)]
    G = letters(''.join(git(repo, 'show', head + ':' + p) for p in gaz))
    print('compilation sha256', comp_sha, '; gazette files', len(gaz))

    dw, durl = wikitext(a.src, 'decl')
    paras = declaration(dw)

    def vnorm(p):
        n = letters(p)
        for x, y in VARIANTS:
            n = n.replace(x, y)
        return n
    ok = sum(vnorm(p) in K for p in paras)
    print('declaration: %d/%d paragraphs match the Knesset compilation' % (ok, len(paras)))
    if ok != len(paras) or len(paras) != 20:
        sys.exit('declaration check failed')

    bw, burl = wikitext(a.src, 'bl')
    title, secs = basic_law(bw)
    lines = [x for _, _, ls in secs for x in ls]
    strip = lambda x: letters(re.sub(r'^\([^)]{1,4}\) ', '', x))
    ok = sum(strip(x) in K or strip(x) in G for x in lines)
    inK = sum(strip(x) in K for x in lines)
    print('basic law: %d sections; %d/%d lines match (%d in the compilation, the rest in Sefer HaHukim)'
          % (len(secs), ok, len(lines), inK))
    if ok != len(lines) or len(secs) != 5:
        sys.exit('basic law check failed')
    if a.dry_run:
        return

    floor = int(git(repo, 'log', '-1', '--format=%ct', head))
    stamp = max(int(time.time()), floor + 1)

    files = {DECL_DIR + '/000-כותרת.md': '# הכרזה על הקמת מדינת ישראל\nעתון רשמי מס׳ 1, ה׳ באייר תש״ח (14 במאי 1948), עמ׳ 1\n'}
    for i, p in enumerate(paras, 1):
        files[DECL_DIR + '/פסקה-%03d.md' % i] = '# פסקה %d\n%s\n' % (i, p)
    files[DECL_DIR + '/README.md'] = (
        '# הכרזה על הקמת מדינת ישראל (Declaration of the Establishment of the State of Israel)\n\n'
        'Made by the Provisional State Council (מועצת העם) at Tel Aviv on 14 May 1948 and published in Iton Rishmi '
        'No. 1 of that day, p. 1. Section 1 of Basic Law: Human Dignity and Liberty and section 1 of Basic Law: '
        'Freedom of Occupation require the basic rights to be upheld in the spirit of the principles in this '
        'declaration.\n\n'
        'Text: the gazette text as transcribed by the Open Law Book on Hebrew Wikisource (%s), one file per '
        'paragraph (20; the last two are the signing formula and the signatories). Checked against the Knesset\'s '
        'compilation of the Basic Laws (%s, sha256 %s): 20/20 paragraphs match letter for letter, except four '
        'spellings that the compilation modernises (תפלה / תפילה, המנהלת / המינהלת, מושתתה / מושתת, '
        'בטחון / ביטחון); the gazette spelling is kept.\n' % (durl, COMPILATION_URL, comp_sha))
    msg = ('הכרזה על הקמת מדינת ישראל (עתון רשמי מס׳ 1, 14.5.1948)\n\n'
           'Kind: constitution\nIn-force: 1948-05-14\n'
           'In-force-basis: proclaimed and published in Iton Rishmi No. 1 on 1948-05-14; author date clamped to '
           '1970-01-01, the earliest date git keeps\n'
           'Source: %s (Iton Rishmi No. 1, p. 1, as transcribed by the Open Law Book, Hebrew Wikisource)\n'
           'Checked-against: %s (sha256 %s)\n' % (durl, COMPILATION_URL, comp_sha))
    c1 = commit(repo, head, files, ('מועצת המדינה הזמנית', 'iton-rishmi-1@reshumot.gov.il.invalid'),
                '1970-01-01T12:00:00+02:00', msg, stamp)

    files = {BL_DIR + '/000-כותרת.md': '# %s\n' % title}
    for num, hd, ls in secs:
        files[BL_DIR + '/סעיף-%03d.md' % int(num)] = '# סעיף %s: %s\n%s\n' % (num, hd, '\n'.join(ls))
    me = 'tools/constitution/append_founding_texts.py'
    files[me] = open(os.path.abspath(__file__), encoding='utf-8').read()
    msg = ('%s: version in force from 2015-07-09 (תיקון מס׳ 4)\n\n'
           'Kind: constitution\nIn-force: 2015-07-09\n'
           'In-force-basis: publication of Amendment No. 4 in Sefer HaHukim 2494 on 2015-07-09 (no commencement '
           'provision); Interpretation Law 5741-1981 s.10(a). Earlier steps: Sefer HaHukim 2196 (2009-04-07), 2245 '
           '(2010-06-30), 2391 (2013-03-20), 2397 (2013-05-22)\n'
           'Source: %s (Open Law Book, Hebrew Wikisource)\n'
           'Checked-against: %s (sha256 %s); Sefer HaHukim texts under רשומות/ספר-החוקים/\n'
           % (title, burl, COMPILATION_URL, comp_sha))
    c2 = commit(repo, c1, files, ("חוק-יסוד: תקציב המדינה לשנים 2009 עד 2014 (הוראות מיוחדות) (הוראת שעה) (תיקון מס' 4)",
                                  'reshumot-2494@reshumot.gov.il.invalid'),
                '2015-07-09T12:00:00+03:00', msg, stamp + 1)
    git(repo, 'update-ref', 'refs/heads/main', c2)
    print(c1)
    print(c2)


if __name__ == '__main__':
    main()
