#!/usr/bin/env python3
"""Make a copy of a GEDCOM family tree with living people taken out.

    python3 privacy/make_public_copy.py my-tree.ged public-tree.ged

Read privacy/README.md first. This is a help, not a guarantee.

How it decides: everyone is treated as LIVING unless the file gives a reason to
think otherwise. The reasons are (1) a death, burial or cremation with a year, a
place or a source, or (2) a birth more than 110 years ago, recorded or worked out
from close relatives. A bare "died: yes" is not a reason.

How it writes: it copies only what is on a short list (names, sex, a few life
events, family links). Anything it doesn't recognise is left out.

The new file is saved only if check_public_copy.py, a separate program, passes it.
Needs Python 3.9 or later and nothing else.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys

PERSON_EVENTS = ("BIRT", "CHR", "BAPM", "DEAT", "BURI", "CREM")
FAMILY_EVENTS = ("MARR", "DIV")
NAME_PARTS = ("GIVN", "SURN", "NPFX", "NSFX", "SPFX", "NICK")
SOURCE_PARTS = ("TITL", "AUTH", "PUBL")
LINE = re.compile(r"^\s*(\d+)\s+(?:(@[^@\s]+@)\s+)?([A-Za-z0-9_]+)(?: (.*))?$")
POINTER = re.compile(r"^@[^@#\s][^@\s]*@$")
SENSITIVE = [
    ("number shaped like a Social Security number",
     re.compile(r"(?<!\d)\d{3}[\s\-\u2010-\u2015.]?\d{2}[\s\-\u2010-\u2015.]?\d{4}(?!\d)")),
    ("email address", re.compile(r"[\w.+\-]+@+[\w\-]+\.[\w.\-]+")),
    ("phone number", re.compile(r"(?<!\d)\(?\d{3}\)?[\s.\-]{1,2}\d{3}[\s.\-]\d{4}(?!\d)")),
    ("file location", re.compile(r"(?:/Users/|/home/|[A-Za-z]:\\|file:)\S*")),
]


class Node:
    def __init__(self, level, xref, tag, value):
        self.level, self.xref, self.tag, self.value = level, xref, tag, value
        self.kids = []

    def all(self, *tags):
        return [k for k in self.kids if k.tag in tags]

    def pointers(self, *tags):
        return [k.value.strip() for k in self.all(*tags) if POINTER.match(k.value.strip())]

    def text(self):
        """This line's value with its continuation lines joined on."""
        out = self.value
        for k in self.kids:
            if k.tag == "CONC":
                out += k.value
            elif k.tag == "CONT":
                out += "\n" + k.value
        return out


def read_text(path):
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        sys.exit("STOPPED: this file isn't saved as UTF-8. Export it again from your "
                 "genealogy program and choose UTF-8 (sometimes called Unicode).")


def parse(path):
    roots, stack = [], []
    for number, line in enumerate(re.split(r"\r\n|\r|\n", read_text(path)), 1):
        if not line.strip():
            continue
        m = LINE.match(line)
        if not m:
            sys.exit("STOPPED: line %d isn't a normal GEDCOM line. A stray line break inside "
                     "a note is the usual cause. Export the file again." % number)
        node = Node(int(m.group(1)), m.group(2), m.group(3).upper(), m.group(4) or "")
        if node.level > len(stack):
            sys.exit("STOPPED: line %d skips a level. Export the file again." % number)
        del stack[node.level:]
        (stack[-1].kids if stack else roots).append(node)
        stack.append(node)
    if not roots or roots[0].tag != "HEAD" or roots[-1].tag != "TRLR":
        sys.exit("STOPPED: this isn't a complete GEDCOM file (no beginning or end marker).")
    seen = set()
    for r in roots:
        if r.xref in seen and r.xref:
            sys.exit("STOPPED: two records share the ID %s." % r.xref)
        seen.add(r.xref)
    return roots


def years(date):
    date = re.sub(r"@#[^@]*@", " ", date)
    return [int(y) for y in re.findall(r"(?<!\d)\d{3,4}(?!\d)", date)]


def latest_year(date):
    """Latest year a date allows, or None if it sets no upper limit."""
    d = date.upper().strip()
    if re.match(r"(AFT|FROM(?!.*\bTO\b))", d) or not years(d):
        return None
    exact = re.match(r"^(\d{1,2} )?((JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC) )?\d{4}$", d)
    return max(years(d)) + (0 if exact else 5)


def death_is_backed_up(person, this_year):
    for event in person.all("DEAT", "BURI", "CREM"):
        for k in event.kids:
            v = k.value.strip()
            if "LIVING" in v.upper():
                return False
    for event in person.all("DEAT", "BURI", "CREM"):
        if event.value.strip().upper() == "N":
            continue
        for k in event.kids:
            v = k.value.strip()
            if k.tag == "DATE" and not v.upper().startswith("AFT"):
                ys = years(v)
                if ys and max(ys) <= this_year:
                    return True
            if k.tag in ("PLAC", "SOUR") and v and v.upper() not in ("UNKNOWN", "?"):
                return True
    return False


def latest_births(people, families):
    """The latest year each person could have been born, going outward from known births."""
    latest, near = {}, {x: [] for x in people}
    for x, p in people.items():
        dates = [d.value for e in p.all("BIRT", "CHR", "BAPM") for d in e.all("DATE") if d.value.strip()]
        if dates:
            limits = [latest_year(d) for d in dates]
            if None not in limits:
                latest[x] = max(limits)
    fixed = set(latest) | {x for x, p in people.items()
                           if any(d.value.strip() for e in p.all("BIRT", "CHR", "BAPM") for d in e.all("DATE"))}
    for f in families.values():
        parents = [p for p in f.pointers("HUSB", "WIFE") if p in people]
        kids = [c for c in f.pointers("CHIL") if c in people]
        for p in parents:
            for c in kids:
                near[p].append((c, -12))    # a parent is at least 12 years older
                near[c].append((p, 80))     # and a child at most 80 years younger
    while True:
        found = {}
        for x in people:
            if x not in latest and x not in fixed:
                guesses = [latest[o] + gap for o, gap in near[x] if o in latest]
                if guesses:
                    found[x] = max(guesses)
        if not found:
            return latest
        latest.update(found)


def words(s):
    return " ".join(re.findall(r"[^\W\d_]+", s.replace("/", " ").casefold()))


def names_to_hunt(hidden, people, families):
    """Full names of hidden people, first + last, and first + a spouse's last name."""
    hunt = set()

    def surname(p):
        for n in p.all("NAME"):
            m = re.search(r"/([^/]+)/", n.value)
            if m:
                return words(m.group(1))
            for s in n.all("SURN"):
                return words(s.value)
        return ""
    for x in hidden:
        p = people[x]
        lasts = {surname(p)}
        for f in families.values():
            couple = f.pointers("HUSB", "WIFE")
            if x in couple:
                lasts |= {surname(people[o]) for o in couple if o in people}
        for n in p.all("NAME"):
            full = words(n.value)
            hunt.add(full)
            given = words(n.value.split("/")[0])
            firsts = set(given.split()) | {words(k.value) for k in n.all("NICK", "GIVN")}
            hunt |= {"%s %s" % (g, last) for g in firsts for last in lasts if g and last and len(g) > 1}
    return {h for h in hunt if len(h.split()) > 1 and h not in ("living", "private")}


class Writer:
    def __init__(self, hunt):
        self.lines, self.hunt = [], hunt
        self.left_out = 0
        self.masked = {}

    def clean(self, text):
        """Masked text, or None if it names a hidden person."""
        padded = " %s " % words(text)
        if any(" %s " % h in padded for h in self.hunt):
            self.left_out += 1
            return None
        for label, rx in SENSITIVE:
            text, n = rx.subn("[removed]", text)
            if n:
                self.masked[label] = self.masked.get(label, 0) + n
        return text

    def add(self, level, tag, value="", xref=None):
        head = "%d %s%s" % (level, xref + " " if xref else "", tag)
        first = True
        for para in value.split("\n"):
            while True:
                cut = len(para)
                if cut > 180:
                    cut = 180
                    while cut > 1 and (para[cut - 1] in " @" or para[cut] in " @"):
                        cut -= 1
                piece, rest = para[:cut], para[cut:]
                self.lines.append((head + " " + piece).rstrip() if first else
                                  "%d %s %s" % (level + 1, joiner, piece))
                first, joiner, para = False, "CONC", rest
                if not rest:
                    break
            joiner = "CONT"


def write_event(w, event, args, sources, used, notes):
    w.add(1, event.tag, "Y" if event.value.strip().upper() == "Y" else "")
    for k in event.kids:
        if k.tag in ("TYPE", "DATE", "PLAC") and k.value.strip():
            t = w.clean(k.value)
            if t:
                w.add(2, k.tag, t)
    write_extras(w, event, 2, args, sources, used, notes)


def write_extras(w, node, level, args, sources, used, notes):
    if args.sources:
        for s in node.all("SOUR"):
            if s.value.strip() in sources:
                w.add(level, "SOUR", s.value.strip())
                used.add(s.value.strip())
                for page in s.all("PAGE"):
                    t = w.clean(page.text())
                    if t:
                        w.add(level + 1, "PAGE", t)
    if args.notes:
        for n in node.all("NOTE", "SNOTE"):
            target = notes.get(n.value.strip(), None if POINTER.match(n.value.strip()) else n)
            t = w.clean(target.text()) if target else None
            if t:
                w.add(level, "NOTE", t)


def main():
    ap = argparse.ArgumentParser(description="Make a copy of a GEDCOM file without living people.")
    ap.add_argument("tree", help="your full GEDCOM file, exported WITHOUT any 'hide living' option")
    ap.add_argument("public", help="the new file to write")
    ap.add_argument("--sources", action="store_true", help="also copy source titles and page details")
    ap.add_argument("--notes", action="store_true", help="also copy notes (riskier: read every one)")
    ap.add_argument("--years", type=int, default=110, help="presume death this long after birth (default 110)")
    ap.add_argument("--also-remove", default="", metavar="IDS",
                    help="other people to leave out, by ID, with commas: I12,I40")
    args = ap.parse_args()
    if args.years < 100:
        ap.error("--years can't be less than 100")
    if not os.path.isfile(args.tree):
        sys.exit("STOPPED: can't find %s" % args.tree)
    if os.path.exists(args.public):
        sys.exit("STOPPED: %s already exists. Choose a new name, or move the old file first." % args.public)

    this_year = datetime.date.today().year
    roots = parse(args.tree)
    people = {r.xref: r for r in roots if r.tag == "INDI"}
    families = {r.xref: r for r in roots if r.tag == "FAM"}
    sources = {r.xref: r for r in roots if r.tag == "SOUR"}
    notes = {r.xref: r for r in roots if r.tag in ("NOTE", "SNOTE")}
    if not people:
        sys.exit("STOPPED: there are no people in this file.")
    masked = [p for p in people.values() if words((p.all("NAME") or [p])[0].value or "")
              in ("living", "private")]
    if masked:
        sys.exit("STOPPED: %d people are already named 'Living' or 'Private'. This needs the full "
                 "file, because the check looks for living people's real names. Export again "
                 "with the hide-living option turned off." % len(masked))

    extra = {"@%s@" % i.strip().strip("@") for i in args.also_remove.split(",") if i.strip()}
    if extra - set(people):
        sys.exit("STOPPED: no such person: %s" % ", ".join(sorted(extra - set(people))))
    births = latest_births(people, families)
    hidden, unbacked = set(extra), []
    for x, p in people.items():
        private = any(k.value.strip().lower() for k in p.all("RESN"))
        says_alive = any(k.value.strip().upper() == "DEAT" for k in p.all("NO"))
        if private or says_alive:
            hidden.add(x)
        elif not death_is_backed_up(p, this_year) and births.get(x, this_year) > this_year - args.years:
            hidden.add(x)
            if p.all("DEAT", "BURI", "CREM"):
                unbacked.append(x)
    kept = set(people) - hidden
    if not kept:
        sys.exit("STOPPED: nobody in this file can be shown to have died, so there's nothing to publish.")

    kept_families = {}
    for x, f in families.items():
        members = [m for m in f.pointers("HUSB", "WIFE", "CHIL") if m in kept]
        if len(set(members)) > 1:
            kept_families[x] = f

    w, used = Writer(names_to_hunt(hidden, people, families)), set()
    w.add(0, "HEAD")
    w.add(1, "SOUR", "family-history-with-ai")
    w.add(1, "GEDC")
    w.add(2, "VERS", "5.5.1")
    w.add(2, "FORM", "LINEAGE-LINKED")
    w.add(1, "CHAR", "UTF-8")
    w.add(1, "SUBM", "@SUBMITTER@")
    w.add(0, "SUBM", xref="@SUBMITTER@")
    w.add(1, "NAME", "Not given")
    for x, p in people.items():
        if x not in kept:
            continue
        w.add(0, "INDI", xref=x)
        for n in p.all("NAME"):
            w.add(1, "NAME", n.value)
            for k in n.all(*NAME_PARTS):
                w.add(2, k.tag, k.value)
        for s in p.all("SEX"):
            w.add(1, "SEX", s.value)
        for e in p.all(*PERSON_EVENTS):
            write_event(w, e, args, sources, used, notes)
        for k in p.all("FAMC", "FAMS"):
            if k.value.strip() in kept_families:
                w.add(1, k.tag, k.value.strip())
        write_extras(w, p, 1, args, sources, used, notes)
    for x, f in kept_families.items():
        w.add(0, "FAM", xref=x)
        for k in f.all("HUSB", "WIFE", "CHIL"):
            if k.value.strip() in kept:
                w.add(1, k.tag, k.value.strip())
        # A marriage or divorce belongs to both people. Leave it out if either is hidden.
        if all(c in kept for c in f.pointers("HUSB", "WIFE")):
            for e in f.all(*FAMILY_EVENTS):
                write_event(w, e, args, sources, used, notes)
            write_extras(w, f, 1, args, sources, used, notes)
    for x in sources:
        if x in used:
            w.add(0, "SOUR", xref=x)
            for k in sources[x].all(*SOURCE_PARTS):
                t = w.clean(k.text())
                if t:
                    w.add(1, k.tag, t)
    w.add(0, "TRLR")

    waiting = args.public + ".unchecked"
    if os.path.exists(waiting):
        sys.exit("STOPPED: %s is left over from an earlier run. Delete it and try again." % waiting)
    try:
        with open(waiting, "w", encoding="utf-8-sig", newline="\n") as fh:
            fh.write("\n".join(w.lines) + "\n")
        print("Your file:   %d people, %d families" % (len(people), len(families)))
        print("Public copy: %d people, %d families" % (len(kept), len(kept_families)))
        print("Left out:    %d people treated as living or private" % len(hidden))
        if unbacked:
            print("\nMarked as dead, but with no year, place or source: %d. They were\n"
                  "left out to be safe. Add what you know in your genealogy program and run this again:"
                  % len(unbacked))
            for x in unbacked[:20]:
                print("   %s  %s" % (x.strip("@"), (people[x].all("NAME") or [people[x]])[0].value))
            if len(unbacked) > 20:
                print("   and %d more" % (len(unbacked) - 20))
        if w.left_out:
            print("\n%d places, notes or source details were left out because they name a hidden person."
                  % w.left_out)
        for label, n in w.masked.items():
            print("Blacked out: %s (%d)" % (label, n))
        print("\nNow the separate check:\n")
        sys.stdout.flush()
        checker = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_public_copy.py")
        cmd = [sys.executable, checker, args.tree, waiting, "--years", str(args.years)]
        if args.also_remove:
            cmd += ["--also-remove", args.also_remove]
        if subprocess.run(cmd).returncode != 0:
            sys.exit("\nSTOPPED: the check failed, so no public file was saved.")
        os.rename(waiting, args.public)
    finally:
        if os.path.exists(waiting):
            os.remove(waiting)
    print("\nSaved: %s\nRead it yourself before you share it. The check can't catch everything." % args.public)


if __name__ == "__main__":
    main()
