#!/usr/bin/env python3
"""Check a public family tree file against the full one. Exit code 1 means don't publish.

    python3 privacy/check_public_copy.py my-tree.ged public-tree.ged

This shares no code with make_public_copy.py on purpose. A program that checks its
own work repeats its own mistakes. Both were written by the same author, though, so a
mistake in the thinking could be in both. A pass means "none of these problems were
found", not "this is safe".
"""
import argparse
import collections
import datetime
import re
import sys

ALLOWED = {
    "HEAD", "HEAD.SOUR", "HEAD.GEDC", "HEAD.GEDC.VERS", "HEAD.GEDC.FORM", "HEAD.CHAR", "HEAD.SUBM",
    "SUBM", "SUBM.NAME", "TRLR", "INDI", "INDI.NAME", "INDI.SEX", "INDI.FAMC", "INDI.FAMS",
    "INDI.SOUR", "INDI.SOUR.PAGE", "INDI.NOTE", "FAM", "FAM.HUSB", "FAM.WIFE", "FAM.CHIL",
    "FAM.SOUR", "FAM.SOUR.PAGE", "FAM.NOTE", "SOUR", "SOUR.TITL", "SOUR.AUTH", "SOUR.PUBL",
} | {"INDI.NAME." + t for t in "GIVN SURN NPFX NSFX SPFX NICK".split()} | {
    "%s%s" % (e, end)
    for e in ["INDI." + t for t in "BIRT CHR BAPM DEAT BURI CREM".split()] + ["FAM.MARR", "FAM.DIV"]
    for end in ("", ".TYPE", ".DATE", ".PLAC", ".SOUR", ".SOUR.PAGE", ".NOTE")}


def load(path):
    """-> list of records; a record is (id, tag, [(path, value), ...]) with long text joined."""
    data = open(path, "rb").read()
    text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    records, trail = [], []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not line.strip():
            continue
        bits = line.lstrip().split(" ", 2)
        depth, xref = int(bits[0]), None
        if bits[1].startswith("@"):
            xref = bits[1]
            bits = [bits[0]] + bits[2].split(" ", 1)
        tag, value = bits[1].upper(), bits[2] if len(bits) > 2 else ""
        if depth == 0:
            records.append((xref, tag, [(tag, value)]))
            trail = [tag]
            continue
        rows = records[-1][2]
        if tag in ("CONC", "CONT"):
            rows[-1] = (rows[-1][0], rows[-1][1] + ("\n" if tag == "CONT" else "") + value)
            continue
        trail = trail[:depth] + [tag]
        rows.append((".".join(trail), value))
    return records


def squash(s):
    return " ".join("".join(c if c.isalpha() else " " for c in s.casefold()).split())


def year_list(s):
    return [int(t) for t in re.split(r"\D+", re.sub(r"@#.*?@", "", s)) if len(t) in (3, 4)]


def born_by(dates):
    """Latest year of birth these dates allow. None means there's no limit."""
    worst = 0
    for d in dates:
        ys = year_list(d)
        up = d.strip().upper()
        if not ys or up.startswith("AFT") or (up.startswith("FROM") and " TO " not in up):
            return None
        worst = max(worst, max(ys) + (0 if re.sub(r"[\dA-Z ]", "", up) == "" and
                                      up.split()[0] not in ("ABT", "EST", "CAL", "BEF", "BET", "FROM", "TO", "INT", "ABOUT", "CIRCA", "CA", "C")
                                      else 5))
    return worst


def shown_dead(rows, now):
    event, proof = None, False
    for path, value in rows:
        part = path.split(".")
        if part[0] != "INDI" or len(part) < 2 or part[1] not in ("DEAT", "BURI", "CREM"):
            continue
        if len(part) == 2:
            event = value.strip().upper()
        elif len(part) == 3:
            v = value.strip().upper()
            if "LIVING" in v:
                return False
            if event == "N":
                continue
            if part[2] == "DATE" and year_list(v) and max(year_list(v)) <= now and not v.startswith("AFT"):
                proof = True
            if part[2] in ("PLAC", "SOUR") and v not in ("", "?", "UNKNOWN"):
                proof = True
    return proof


def main():
    ap = argparse.ArgumentParser(description="Check a public family tree file.")
    ap.add_argument("tree", help="your full GEDCOM file")
    ap.add_argument("public", help="the public copy to check")
    ap.add_argument("--years", type=int, default=110)
    ap.add_argument("--also-remove", default="")
    a = ap.parse_args()
    if a.years < 100:
        ap.error("--years can't be less than 100")
    now = datetime.date.today().year
    full, pub = load(a.tree), load(a.public)
    who = {x: rows for x, tag, rows in full if tag == "INDI"}
    fam = {x: rows for x, tag, rows in full if tag == "FAM"}
    out_who = {x: rows for x, tag, rows in pub if tag == "INDI"}
    out_fam = {x: rows for x, tag, rows in pub if tag == "FAM"}

    def get(rows, *paths):
        return [v.strip() for p, v in rows if p in paths]

    # Work out again, separately, who might be living.
    limit, blocked = {}, set()
    for x, rows in who.items():
        d = [v for v in get(rows, "INDI.BIRT.DATE", "INDI.CHR.DATE", "INDI.BAPM.DATE") if v]
        if d:
            y = born_by(d)
            if y is None:
                blocked.add(x)
            else:
                limit[x] = y
    links = collections.defaultdict(set)
    for rows in fam.values():
        for p in get(rows, "FAM.HUSB", "FAM.WIFE"):
            for c in get(rows, "FAM.CHIL"):
                if p in who and c in who:
                    links[p].add((c, 12))
                    links[c].add((p, -80))
    edge = set(limit)
    while edge:                       # step outward one relative at a time
        reach = {o for x in edge for o, _ in links[x]} - set(limit) - blocked
        step = {x: max(limit[o] - gap for o, gap in links[x] if o in limit) for x in reach}
        limit.update(step)
        edge = set(step)
    extra = {"@" + i.strip().strip("@") + "@" for i in a.also_remove.split(",") if i.strip()}
    hide = set()
    for x, rows in who.items():
        if (x in extra or any(get(rows, "INDI.RESN")) or "DEAT" in [v.upper() for v in get(rows, "INDI.NO")]
                or not (shown_dead(rows, now) or (x in limit and limit[x] <= now - a.years))):
            hide.add(x)

    # Every way we'd expect a hidden person's name to be written.
    def last(rows):
        for v in get(rows, "INDI.NAME"):
            if v.count("/") >= 2:
                return squash(v.split("/")[1])
        return next((squash(v) for v in get(rows, "INDI.NAME.SURN")), "")
    hunt = collections.defaultdict(set)
    for x in hide:
        family_names = {last(who[x])} | {last(who[s]) for r in fam.values()
                                         if x in get(r, "FAM.HUSB", "FAM.WIFE")
                                         for s in get(r, "FAM.HUSB", "FAM.WIFE") if s in who}
        for v in get(who[x], "INDI.NAME"):
            hunt[squash(v)].add(x)
            for g in squash(v.split("/")[0]).split():
                for l in family_names:
                    if len(g) > 1 and l:
                        hunt[g + " " + l].add(x)
        for v in get(who[x], "INDI.NAME.NICK", "INDI.NAME.GIVN"):
            for l in family_names:
                if v and l:
                    hunt[squash(v) + " " + l].add(x)
    hunt = {k: v for k, v in hunt.items() if " " in k}

    def names_in(value):
        t = " " + squash(value) + " "
        return [n for n in hunt if " " + n + " " in t]

    patterns = {
        "Social Security numbers": (re.compile(r"(?<!\d)\d{3}\W?\d{2}\W?\d{4}(?!\d)"), "123-45-6789"),
        "email addresses": (re.compile(r"\S@{1,2}\w[\w\-]*\.\w"), "a@example.com"),
        "phone numbers": (re.compile(r"(?<!\d)\d{3}\W{1,2}\d{3}\W\d{4}(?!\d)"), "(555) 555-0100"),
        "file locations": (re.compile(r"(?i)/users/|/home/|\b[a-z]:\\|file:/"), "/Users/someone/tree"),
    }
    results = []

    def report(ok, label, detail=""):
        results.append(ok)
        print("  %s  %s%s" % ("ok  " if ok else "FAIL", label, (": " + detail) if detail else ""))

    def few(items):
        items = sorted(items)
        return ", ".join(items[:5]) + (" and %d more" % (len(items) - 5) if len(items) > 5 else "")

    everything = [(p, v) for _, _, rows in pub for p, v in rows]
    # Tests of this program itself: each search must be able to find a planted example.
    sample = next(iter(hunt), None)
    alive = [rx.search(plant) for rx, plant in patterns.values()]
    if sample:
        alive.append(names_in("Letter from " + sample.title() + ", 2020"))
    report(all(alive), "this program's own searches work")
    report(bool(out_who), "the public copy has people in it", str(len(out_who)))
    report(set(out_who) <= set(who), "everyone in the copy is in your file")
    report(not hide & set(out_who), "nobody who might be living is included", few(hide & set(out_who)))
    missing = set(who) - hide - set(out_who)
    report(not missing, "nobody else has gone missing", few(missing))
    odd = {p for p, _ in everything if p not in ALLOWED}
    report(not odd, "only expected kinds of information are included", few(odd))
    found = collections.Counter(n for p, v in everything if not p.startswith("INDI.NAME") for n in names_in(v))
    report(not found, "no hidden person's name appears in the text", few(found))
    for label, (rx, _) in patterns.items():
        # A bare @I123456789@ is a record's ID, not something a reader sees as a number.
        n = sum(1 for p, v in everything if rx.search(v) and not re.match(r"^@[^@\s]+@$", v.strip()))
        report(not n, "no " + label, "%d found" % n if n else "")
    ids = [x for x, _, _ in pub if x]
    pointers = {v.strip() for p, v in everything if re.match(r"^@[^@\s]+@$", v.strip())}
    report(len(ids) == len(set(ids)) and pointers <= set(ids), "every link leads somewhere",
           few(pointers - set(ids)))
    changed = [x for x in set(out_who) & set(who)
               if get(out_who[x], "INDI.NAME") != get(who[x], "INDI.NAME")]
    report(not changed, "no name was changed", few(changed))
    bad = []
    for x, rows in out_fam.items():
        before = fam.get(x, [])
        couple = get(before, "FAM.HUSB", "FAM.WIFE")
        if any(p.startswith(("FAM.MARR", "FAM.DIV")) for p, _ in rows) and hide & set(couple):
            bad.append(x)
        for role in ("FAM.HUSB", "FAM.WIFE", "FAM.CHIL"):
            if get(rows, role) != [m for m in get(before, role) if m in who and m not in hide]:
                bad.append(x)
    report(not bad, "families match your file, without hidden people", few(set(bad)))

    twins = [x for x, rows in out_who.items() if any(squash(v) in hunt for v in get(rows, "INDI.NAME"))]
    if twins:
        print("\n  Look at these yourself. Each is included, but shares a name with someone hidden.\n"
              "  Usually that's a namesake, or a parent and child. If it's the same person entered\n"
              "  twice, fix it before you publish:")
        for x in twins[:30]:
            print("     %s  %s" % (x.strip("@"), "; ".join(get(out_who[x], "INDI.NAME"))))
        if len(twins) > 30:
            print("     and %d more" % (len(twins) - 30))
    if any(p.endswith(".NOTE") for p, _ in everything):
        print("\n  This copy includes notes. Read every one. A note can describe a living person\n"
              "  without using their full name, and no program here can catch that.")
    failed = results.count(False)
    print("\n  RESULT: %s" % ("%d PROBLEM(S). Don't publish this file." % failed if failed
                              else "passed %d checks" % len(results)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
