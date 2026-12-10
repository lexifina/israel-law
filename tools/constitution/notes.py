"""Writes חקיקה/חוקי-יסוד/notes.json (status notes on the Basic Laws) and a README.md line for it, as one commit on top
of main (append-only; plumbing only, the working tree is never checked out).

    python -X utf8 tools/constitution/notes.py --repo DIR --src DIR

The note is footnote 88 of the Knesset's compilation of the Basic Laws (COMPILATION_URL, Basic Law: The
Government, section 16(b1)), copied as printed; the run checks it against the compilation's text (letters and
digits) before committing. Committer Lexifina <israel-law@lexifina.com>, now; Kind: documentation.
"""
import argparse, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from append_founding_texts import COMPILATION_URL, fetch, git, put  # noqa: E402

DIR = 'חקיקה/חוקי-יסוד'
NOTE = ("בית המשפט העליון קבע בדעת רוב (6 מתוך 11 שופטים) כי תיקון מס' 12 שנחקק בכנסת ה-25 (מרץ 2023), והוסיף את "
        "סעיף קטן (ב1) בעניין נבצרות ראש הממשלה, ייכנס לתוקף בתחילת כהונת הכנסת ה-26 (10.11.2026). זאת, בהיותו "
        "תיקון פרסונלי מובהק שמהווה שימוש לרעה של הכנסת בסמכותה המכוננת (בג\"ץ 2412/23 התנועה לאיכות השלטון "
        "בישראל נ' הכנסת, ניתן ביום 3.1.2024).")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--repo', required=True); ap.add_argument('--src', required=True)
    a = ap.parse_args(); repo = os.path.abspath(a.repo)
    pdf = os.path.join(a.src, 'knesset_laws.pdf'); fetch(COMPILATION_URL, pdf)
    t = subprocess.run(['pdftotext', '-enc', 'UTF-8', pdf, '-'], capture_output=True, check=True).stdout.decode('utf-8')
    t = re.sub(r'[‎‏‪-‮]', '', t)
    i = t.find(NOTE[:30]); raw = t[i:t.find('3.1.2024', i) + 10]
    L = lambda s: re.sub(r'[^א-ת]', '', s); D = lambda s: sorted(re.findall(r'\d', s))
    if i < 0 or L(raw) != L(NOTE) or D(raw) != D(NOTE):
        sys.exit('note does not match the compilation')
    print('1/1 note matches the compilation')
    notes = {
        "status": [{"provision": "חוק-יסוד: הממשלה, סעיף 16(ב1) (תיקון מס' 12, 2023)", "state": "not-in-force",
                    "by": "בג\"ץ 2412/23 התנועה לאיכות השלטון בישראל נ' הכנסת (High Court of Justice, majority 6 of 11)",
                    "date": "2024-01-03", "until": "2026-11-10",
                    "basis": "the Court deferred the amendment to the start of the 26th Knesset's term (10.11.2026), "
                             "as the Knesset's compilation records in its note",
                    "source": COMPILATION_URL}],
        "notes": [{"provision": "חוק-יסוד: הממשלה, סעיף 16(ב1)", "note": NOTE,
                   "source": COMPILATION_URL + " (footnote 88)"}]}
    head = git(repo, 'rev-parse', 'refs/remotes/origin/main')
    floor = int(git(repo, 'log', '-1', '--format=%ct', head)); stamp = max(int(time.time()), floor + 1)
    files = {DIR + '/notes.json': json.dumps(notes, ensure_ascii=False, indent=2) + '\n',
             DIR + '/README.md': '# חוקי היסוד (Basic Laws)\n\n'
             '`notes.json`: status notes on provisions of the Basic Laws (deferred, annulled and similar), each with '
             'the official note it rests on (the Knesset\'s compilation of the Basic Laws) and its source.\n',
             'tools/constitution/notes.py': open(os.path.abspath(__file__), encoding='utf-8').read()}
    tree = git(repo, 'rev-parse', head + '^{tree}')
    for p, s in files.items():
        tree = put(repo, tree, p.split('/'), git(repo, 'hash-object', '-w', '--stdin', inp=s.encode('utf-8')))
    env = dict(os.environ, GIT_AUTHOR_NAME='Lexifina', GIT_AUTHOR_EMAIL='israel-law@lexifina.com',
               GIT_AUTHOR_DATE='%d +0000' % stamp, GIT_COMMITTER_NAME='Lexifina',
               GIT_COMMITTER_EMAIL='israel-law@lexifina.com', GIT_COMMITTER_DATE='%d +0000' % stamp)
    msg = ('Basic Laws: status notes (notes.json)\n\nBasic Law: The Government, section 16(b1) (Amendment No. 12, 2023) '
           'deferred to the 26th Knesset by HCJ 2412/23 (3 January 2024), as noted in the Knesset compilation.\n\n'
           'Kind: documentation\nIn-force: 2024-01-03\nSource: %s\n' % COMPILATION_URL)
    sha = git(repo, 'commit-tree', tree, '-p', head, '-F', '-', inp=msg.encode('utf-8'), env=env)
    git(repo, 'update-ref', 'refs/heads/main', sha); print(sha)


if __name__ == '__main__':
    main()
