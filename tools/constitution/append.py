"""Brings three Basic Laws of the israel-law repository up to date as they stand, as new commits on top of main
(append-only: nothing is rewritten; the working tree is never checked out).

    python -X utf8 tools/constitution/append.py --repo DIR --src DIR [--date ISO] [--dry-run]

What it does:

1. Reads two official Knesset publications from --src (downloads them when missing) and prints their sha256:
   - Sefer HaHukim 3543 of 15 July 2026 (SH_URL): Basic Law: Torah Study, one section;
   - the Knesset's compilation of the Basic Laws (COMPILATION_URL), which prints section 15(d1) of Basic Law: The
     Judiciary as "[בוטל]" (footnote: HCJ 5658/23, 1.1.2024) and section 9 of Basic Law: Freedom of Occupation
     (1994), which repeals the 1992 Basic Law of the same name.
   It extracts their text with `pdftotext` (poppler) and checks that every text written below appears in them.
2. Makes three commits, oldest first, with git plumbing (only the trees along each path):
   - 1994-03-10: the 1992 Basic Law: Freedom of Occupation repealed by section 9 of the 1994 Basic Law: its six
     sections are removed; its title file, which names the law that replaced it, stays;
   - 2024-01-01: section 15(d1) of Basic Law: The Judiciary (the reasonableness clause, Amendment No. 3, 2023),
     annulled by the Supreme Court sitting as High Court of Justice in HCJ 5658/23: the subsection reads "[בוטל]";
   - 2026-07-15: Basic Law: Torah Study, in force on publication, in its own folder (section file and README.md),
     with this script.
   Authors are the instruments, with addresses that cannot exist; author dates are noon Israel time on the in-force
   day. Committer: Lexifina <israel-law@lexifina.com> at --date (default now), one second apart. main is moved to
   the last commit locally; nothing is pushed.

Only the Python standard library is used (plus git and pdftotext).
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

SH_URL = 'https://fs.knesset.gov.il/25/law/25_lsr_14112739.pdf'
SH_SHA256 = 'ae76b23ad9b195ed53cae7428073a0aa974f2f066ce1865aebf054fb1c18d23c'
COMPILATION_URL = 'https://m.knesset.gov.il/Activity/Legislation/documents/knesset_laws.pdf'
BL = 'חקיקה/חוקי-יסוד'
FO1992 = f'{BL}/חופש-העיסוק-1992'
JUD15 = f'{BL}/השפיטה/סעיף-015.md'
TORAH = f'{BL}/לימוד-תורה'
TORAH_TEXT = 'לימוד התורה הוא ערך יסוד במורשת העם היהודי ובמדינת ישראל.'
D1_PREFIX = '(ד1) '
D1_NEW = '(ד1) [בוטל].'
COMMITTER = ('Lexifina', 'israel-law@lexifina.com')


def run(repo, *args, data=None, env=None):
    r = subprocess.run(['git', '-C', str(repo), *args], input=data, capture_output=True,
                       env={**os.environ, **(env or {})})
    if r.returncode:
        sys.exit(f'git {args[0]} failed: {r.stderr.decode(errors="replace")[:500]}')
    return r.stdout.decode('utf-8')


def put(repo, tree, parts, oid):
    """Returns a new tree with blob `oid` at path `parts` under `tree` (None removes it). Only the trees along the
    path are read and written, so a blob-less clone never has to fetch the repository's other files."""
    rows = {}
    if tree:
        for line in run(repo, 'ls-tree', '-z', tree).split('\0'):
            if line:
                meta, name = line.split('\t', 1)
                rows[name] = meta
    name = parts[0]
    if len(parts) == 1:
        if oid is None:
            if name not in rows:
                sys.exit(f'nothing to remove at {name}')
            del rows[name]
        else:
            rows[name] = f'100644 blob {oid}'
    else:
        sub = rows[name].split()[2] if name in rows else None
        new = put(repo, sub, parts[1:], oid)
        if new is None:
            rows.pop(name, None)
        else:
            rows[name] = f'040000 tree {new}'
    if not rows:
        return None
    data = ''.join(f'{meta}\t{n}\0' for n, meta in rows.items()).encode('utf-8')
    return run(repo, 'mktree', '-z', '--missing', data=data).strip()


def fetch(url, path):
    if not path.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=180) as r:
            path.write_bytes(r.read())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pdf_text(path):
    t = subprocess.run(['pdftotext', '-enc', 'UTF-8', str(path), '-'], capture_output=True, check=True).stdout
    t = re.sub('[‎‏‪-‮]', '', t.decode('utf-8'))
    return re.sub(r'\s+', ' ', t)


def norm(s):
    return re.sub(r'\s+', ' ', s.replace('־', '-')).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, type=Path)
    ap.add_argument('--src', required=True, type=Path)
    ap.add_argument('--date', help='committer date of the first commit, ISO 8601 (default now)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    a.src.mkdir(parents=True, exist_ok=True)
    sh_pdf, comp_pdf = a.src / 'sefer-hahukim-3543.pdf', a.src / 'knesset_laws.pdf'
    sh_sha, comp_sha = fetch(SH_URL, sh_pdf), fetch(COMPILATION_URL, comp_pdf)
    print('sha256', sh_pdf.name, sh_sha)
    print('sha256', comp_pdf.name, comp_sha)
    if sh_sha != SH_SHA256:
        sys.exit('Sefer HaHukim 3543 differs from the copy this script was written against')
    sh = pdf_text(sh_pdf).replace('�', 'ת')  # the gazette's font maps tav to no character
    comp = pdf_text(comp_pdf)
    checks = {
        'Torah Study s.1 in Sefer HaHukim 3543': norm(TORAH_TEXT) in norm(sh),
        'Sefer HaHukim 3543 of 15.7.2026': '3543' in sh and '15.7.2026' in sh,
        'Torah Study s.1 in the compilation': norm(TORAH_TEXT) in norm(comp),
        'Judiciary s.15(d1) annulled in HCJ 5658/23 of 1.1.2024': '1בוטל]' in comp and '5658/23' in comp
        and '1.1.2024' in comp,
        'Freedom of Occupation (1994) s.9 repeals the 1992 law': 'חוק-יסוד :חופש העיסוק - 5בטל' in comp,
    }
    for k, ok in checks.items():
        print('ok ' if ok else 'FAIL', k)
    if not all(checks.values()):
        sys.exit('source check failed')

    repo = a.repo
    parent = run(repo, 'rev-parse', 'HEAD').strip()
    base = dt.datetime.fromisoformat(a.date) if a.date else dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    old15 = run(repo, 'show', f'{parent}:{JUD15}').split('\n')
    hits = [i for i, l in enumerate(old15) if l.startswith(D1_PREFIX)]
    if len(hits) != 1:
        sys.exit(f'{JUD15}: expected one (ד1) line, found {len(hits)}')
    new15 = old15[:]
    new15[hits[0]] = D1_NEW
    fo_files = [p for p in run(repo, 'ls-tree', '--name-only', parent, f'{FO1992}/').splitlines()
                if p.rsplit('/', 1)[1].startswith('סעיף-')]
    readme = (
        '# Basic Law: Torah Study (חוק-יסוד: לימוד תורה), current version, Hebrew\n\n'
        f'BL: Torah Study · 1 versions, from 2026-07-15 (latest in force: 2026-07-15) · <{SH_URL}>\n\n'
        '| Provision | File | Changes | Last changed |\n| --- | --- | ---: | --- |\n'
        '| סעיף 1 | [סעיף-001.md](סעיף-001.md) | 0 |  |\n\n'
        'Official text from ספר החוקים 3543, א\' באב התשפ"ו (15 July 2026), p. 752 (Knesset), retrieved '
        f'2026-12-10, sha256 `{SH_SHA256}`. Passed by the Knesset on 13 July 2026; in force on publication. '
        f'Checked against the Knesset\'s compilation of the Basic Laws, <{COMPILATION_URL}>.\n')
    script = Path(__file__).read_text(encoding='utf-8')
    commits = [
        dict(author=('חוק-יסוד: חופש העיסוק [התשנ"ד]', 'reshumot-1454@reshumot.gov.il.invalid'),
             date='1994-03-10T12:00:00+02:00',
             subject='חוק-יסוד: חופש העיסוק (התשנ"ב): repealed by section 9 of חוק-יסוד: חופש העיסוק [התשנ"ד]',
             body='Section 9 of the 1994 Basic Law reads: "חוק-יסוד: חופש העיסוק ס"ח התשנ"ב, 114 - בטל." The 1992 '
                  'law\'s six sections are removed; its title file, which names the law that replaced it, stays.',
             trailers=[('Law', 'חוק-יסוד: חופש העיסוק [התשנ"ד], section 9'), ('Kind', 'constitution'),
                       ('In-force', '1994-03-10'),
                       ('In-force-basis', 'publication of the 1994 Basic Law in ספר החוקים 1454 on 1994-03-10'),
                       ('Act-path', FO1992), ('Source', COMPILATION_URL)],
             remove=fo_files, write={}),
        dict(author=('בית המשפט העליון', 'supreme-court@courts.gov.il.invalid'),
             date='2024-01-01T12:00:00+02:00',
             subject='חוק-יסוד: השפיטה: section 15(ד1) annulled by the High Court of Justice (בג"ץ 5658/23)',
             body='Section 15(ד1), added by Basic Law: The Judiciary (Amendment No. 3), 2023, barred courts from '
                  'reviewing the reasonableness of decisions of the Government, the Prime Minister and ministers. '
                  'The Supreme Court sitting as High Court of Justice annulled it in בג"ץ 5658/23 התנועה לאיכות '
                  'השלטון בישראל נ\' הכנסת on 1 January 2024. The subsection now reads "(ד1) [בוטל].", as in the '
                  'Knesset\'s compilation of the Basic Laws (footnote 166).',
             trailers=[('Court', 'בית המשפט העליון'), ('Case-No', 'בג"ץ 5658/23'), ('Kind', 'constitution'),
                       ('Decided', '2024-01-01'), ('In-force', '2024-01-01'),
                       ('Act-path', f'{BL}/השפיטה'), ('Source', COMPILATION_URL)],
             remove=[], write={JUD15: '\n'.join(new15)}),
        dict(author=('חוק-יסוד: לימוד תורה', 'reshumot-3543@reshumot.gov.il.invalid'),
             date='2026-07-15T12:00:00+03:00',
             subject='חוק-יסוד: לימוד תורה: version in force from 2026-07-15 (חוק-יסוד: לימוד תורה)',
             body='Basic Law: Torah Study, passed by the Knesset on 13 July 2026 (כ"ח בתמוז התשפ"ו), published in '
                  'ספר החוקים 3543 on 15 July 2026 (א\' באב התשפ"ו), p. 752, and in force on publication. One '
                  'section. Official text from the Knesset.',
             trailers=[('Law', 'חוק-יסוד: לימוד תורה'), ('Kind', 'constitution'), ('Published', '2026-07-15'),
                       ('In-force', '2026-07-15'),
                       ('In-force-basis', 'publication in ספר החוקים 3543 on 2026-07-15'),
                       ('Act-path', TORAH), ('Source', SH_URL)],
             remove=[], write={f'{TORAH}/סעיף-001.md': f'# סעיף 1: לימוד תורה\n{TORAH_TEXT}\n',
                               f'{TORAH}/README.md': readme, 'tools/constitution/append.py': script}),
    ]
    tree = run(repo, 'rev-parse', f'{parent}^{{tree}}').strip()
    for i, c in enumerate(commits):
        for p in c['remove']:
            tree = put(repo, tree, p.split('/'), None)
        for p, text in c['write'].items():
            oid = run(repo, 'hash-object', '-w', '--stdin', data=text.encode('utf-8')).strip()
            tree = put(repo, tree, p.split('/'), oid)
        msg = c['subject'] + '\n\n' + c['body'] + '\n\n' + ''.join(f'{k}: {v}\n' for k, v in c['trailers'])
        cdate = (base + dt.timedelta(seconds=i)).isoformat()
        cenv = {'GIT_AUTHOR_NAME': c['author'][0], 'GIT_AUTHOR_EMAIL': c['author'][1],
                'GIT_AUTHOR_DATE': c['date'], 'GIT_COMMITTER_NAME': COMMITTER[0],
                'GIT_COMMITTER_EMAIL': COMMITTER[1], 'GIT_COMMITTER_DATE': cdate}
        parent = run(repo, '-c', f'user.name={COMMITTER[0]}', '-c', f'user.email={COMMITTER[1]}',
                     'commit-tree', tree, '-p', parent, data=msg.encode('utf-8'), env=cenv).strip()
        print(parent, c['date'][:10], c['subject'][:60])
    if not a.dry_run:
        run(repo, 'update-ref', 'refs/heads/main', parent)
        print('main ->', parent)


if __name__ == '__main__':
    main()
