"""Run from the main folder:  python3 -m unittest discover tests"""
import datetime
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAKE = os.path.join(ROOT, "privacy", "make_public_copy.py")
with open(os.path.join(ROOT, "example", "oakhollow-family.ged"), encoding="utf-8") as _fh:
    EXAMPLE = _fh.read()
CHECK = os.path.join(ROOT, "privacy", "check_public_copy.py")
NOW = datetime.date.today().year


def tree(*records):
    return "0 HEAD\n1 CHAR UTF-8\n" + "\n".join(records) + "\n0 TRLR\n"


def person(i, name, *lines):
    return "\n".join(["0 @%s@ INDI" % i, "1 NAME " + name] + list(lines))


DEAD = ("1 BIRT", "2 DATE 1800", "1 DEAT", "2 DATE 1870")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "tree.ged")
        self.out = os.path.join(self.tmp.name, "public.ged")

    def save(self, text, path=None, encoding="utf-8"):
        with open(path or self.src, "w", encoding=encoding, newline="") as fh:
            fh.write(text)

    def run_tool(self, tool, *args):
        return subprocess.run([sys.executable, tool] + list(args), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)

    def make(self, text, *flags, **kw):
        self.save(text, **kw)
        r = self.run_tool(MAKE, self.src, self.out, *flags)
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(self.out, encoding="utf-8-sig") as fh:
            return fh.read()

    def refused(self, text, reason, *flags, **kw):
        self.save(text, **kw)
        r = self.run_tool(MAKE, self.src, self.out, *flags)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(reason, r.stdout)
        self.assertEqual(os.listdir(self.tmp.name), ["tree.ged"])


class WhoIsLeftOut(Base):
    def gone(self, *lines, **kw):
        out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD), person("I2", "Quin /Target/", *lines),
                             *kw.get("extra", ())))
        return "Target" not in out

    def test_no_dates(self):
        self.assertTrue(self.gone())

    def test_recent_birth(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1950"))

    def test_bare_death_flag(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1950", "1 DEAT Y"))

    def test_empty_death_details(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE", "2 PLAC Unknown"))

    def test_death_date_says_living(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE Living", "2 PLAC Fernwick"))

    def test_death_after_or_in_future(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE AFT 1999"))
        os.remove(self.out)
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE %d" % (NOW + 5)))

    def test_death_explicitly_denied(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1850", "1 NO DEAT"))

    def test_birth_after(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE AFT 1850"))

    def test_conflicting_births_use_the_later(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE 1850", "1 BIRT", "2 DATE 1980"))

    def test_marked_private(self):
        self.assertTrue(self.gone(*DEAD + ("1 RESN privacy",)))

    def test_real_death_is_kept(self):
        self.assertFalse(self.gone("1 BIRT", "2 DATE 1950", "1 DEAT", "2 DATE 3 MAR 1999"))

    def test_age_boundary(self):
        self.assertTrue(self.gone("1 BIRT", "2 DATE %d" % (NOW - 109)))
        os.remove(self.out)
        self.assertFalse(self.gone("1 BIRT", "2 DATE %d" % (NOW - 110)))

    def test_rough_dates_get_a_five_year_margin(self):
        for word in ("ABT", "EST", "CAL", "BEF"):
            with self.subTest(word):
                self.assertTrue(self.gone("1 BIRT", "2 DATE %s %d" % (word, NOW - 112)))
                os.remove(self.out)
                self.assertFalse(self.gone("1 BIRT", "2 DATE %s %d" % (word, NOW - 115)))
                os.remove(self.out)

    def test_undated_parent_of_old_child_is_kept(self):
        fam = "0 @F1@ FAM\n1 HUSB @I2@\n1 CHIL @I1@"
        self.assertFalse(self.gone(extra=(fam,)))

    def test_undated_child_of_recent_parent_is_removed(self):
        extra = (person("I3", "Ma /Recent/", "1 BIRT", "2 DATE 1930", "1 DEAT", "2 DATE 2001"),
                 "0 @F1@ FAM\n1 WIFE @I3@\n1 CHIL @I2@")
        self.assertTrue(self.gone(extra=extra))

    def test_also_remove(self):
        out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD), person("I2", "Quin /Target/", *DEAD)),
                        "--also-remove", "I2")
        self.assertNotIn("Target", out)


class WhatIsLeftOut(Base):
    ALIVE = person("I2", "Jane Marie /Doe/", "2 NICK Birdie", "1 BIRT", "2 DATE 1960")

    def test_notes_and_sources_are_off_by_default(self):
        out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD + ("2 SOUR @S1@", "1 NOTE Private thoughts")),
                             "0 @S1@ SOUR\n1 TITL A book"))
        self.assertNotIn("Private thoughts", out)
        self.assertNotIn("A book", out)

    def test_name_in_note_however_written(self):
        for text in ("From Jane Marie Doe", "From jane doe", "From Birdie Doe", "From Marie\n2 CONT Doe",
                     "From Jane D\n2 CONC oe", "From Jane Roe"):
            with self.subTest(text):
                out = self.make(tree(
                    person("I1", "Old /Ancestor/", *DEAD + ("1 NOTE Kept note", "1 NOTE " + text)), self.ALIVE,
                    person("I3", "Rex /Roe/", "1 BIRT", "2 DATE 1955", "1 DEAT", "2 DATE 2010"),
                    "0 @F1@ FAM\n1 HUSB @I3@\n1 WIFE @I2@"), "--notes")
                self.assertIn("Kept note", out)
                self.assertNotIn("From", out)
                os.remove(self.out)

    def test_name_in_source_title_and_place(self):
        out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD + ("2 PLAC Home of Jane Doe", "2 SOUR @S1@")),
                             self.ALIVE, "0 @S1@ SOUR\n1 TITL Interview with Jane Doe\n1 AUTH A. Clerk"), "--sources")
        self.assertNotIn("Doe", out)
        self.assertIn("A. Clerk", out)

    def test_note_kept_in_a_separate_record(self):
        out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD + ("1 NOTE @N1@", "1 NOTE @N2@")), self.ALIVE,
                             "0 @N1@ NOTE Told by Jane Doe", "0 @N2@ NOTE Farm on the ri\n1 CONC ver"), "--notes")
        self.assertNotIn("Doe", out)
        self.assertIn("Farm on the river", out)

    def test_numbers_and_contacts_are_masked(self):
        for text in ("000-12-3456", "000 12 3456", "000123456", "000\u201312\u20133456", "a.b@@example.com",
                     "555-555-0100", "(555) 555-0100", "/Users/someone/tree.ged", "C:\\Trees\\x.ged"):
            with self.subTest(text):
                out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD + ("1 NOTE See " + text + " ok",))), "--notes")
                self.assertNotIn(text, out)
                self.assertIn("[removed]", out)
                os.remove(self.out)

    def test_marriage_to_a_living_person(self):
        out = self.make(tree(person("I1", "Rex /Roe/", *DEAD), self.ALIVE, person("I3", "Kid /Roe/", *DEAD),
                             "0 @F1@ FAM\n1 HUSB @I1@\n1 WIFE @I2@\n1 CHIL @I3@\n1 MARR\n2 DATE 1985"))
        self.assertIn("1 CHIL @I3@", out)
        self.assertNotIn("MARR", out)
        self.assertNotIn("@I2@", out)

    def test_unknown_tags_and_photos(self):
        out = self.make(tree(person("I1", "Old /Ancestor/", *DEAD + (
            "1 _SECRET hello", "1 SSN 000-12-3456", "1 OBJE", "2 FILE x.jpg", "1 RESI", "2 PLAC Somewhere"))))
        for s in ("SECRET", "SSN", "x.jpg", "Somewhere"):
            self.assertNotIn(s, out)

    def test_long_text_and_accents_survive(self):
        text = "Ren\u00e9e said so. " * 60
        out = self.make(tree(person("I1", "Ren\u00e9e /Ancestor/", *DEAD + ("1 NOTE " + text,))), "--notes")
        self.assertTrue(all(len(l) < 255 for l in out.split("\n")))
        self.assertIn(text.strip(), out.replace("\n2 CONC ", ""))

    def test_number_like_ids_are_not_mistaken_for_ssns(self):
        self.make(tree(person("I362123456", "Old /Ancestor/", *DEAD), person("I362123457", "Two /Ancestor/", *DEAD),
                       "0 @F362123458@ FAM\n1 HUSB @I362123456@\n1 CHIL @I362123457@"))

    def test_other_encodings_and_line_endings(self):
        text = tree(person("I1", "Zo\u00eb /Ancestor/", *DEAD))
        self.assertIn("Zo\u00eb", self.make(text.replace("\n", "\r\n"), encoding="utf-16"))


class Refusals(Base):
    def test_already_masked(self):
        self.refused(tree(person("I1", "Living"), person("I2", "Old /A/", *DEAD)), "already named")

    def test_nobody_dead(self):
        self.refused(tree(person("I1", "Jane /Doe/")), "nothing to publish")

    def test_cut_off_file(self):
        self.refused("0 HEAD\n" + person("I1", "Old /A/", *DEAD), "complete")

    def test_broken_line(self):
        self.refused(tree(person("I1", "Old /A/", "1 NOTE one", "stray words")), "isn't a normal")

    def test_old_encoding(self):
        self.refused(tree(person("I1", "Zo\u00eb /A/", *DEAD)), "UTF-8", encoding="latin-1")

    def test_wrong_id(self):
        self.refused(tree(person("I1", "Old /A/", *DEAD)), "no such person", "--also-remove", "I9")

    def test_never_overwrites(self):
        self.save(tree(person("I1", "Old /A/", *DEAD)))
        self.save("precious", self.out)
        self.assertNotEqual(self.run_tool(MAKE, self.src, self.out).returncode, 0)
        with open(self.out) as fh:
            self.assertEqual(fh.read(), "precious")


class CheckerCatches(Base):
    """Damage a good public copy by hand. The checker must fail, for the right reason."""

    def setUp(self):
        super().setUp()
        self.good = self.make(EXAMPLE, "--sources")

    def expect(self, problem, text):
        self.assertNotEqual(text, self.good, "the damage didn't apply")
        self.save(text, self.out)
        r = self.run_tool(CHECK, self.src, self.out)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("FAIL  " + problem, r.stdout)

    def add(self, line):
        return self.good.replace("0 @I4@ INDI", line + "\n0 @I4@ INDI")

    def test_undamaged_copy_passes(self):
        self.assertEqual(self.run_tool(CHECK, self.src, self.out).returncode, 0)

    def test_the_full_file_itself(self):
        self.expect("nobody who might be living", EXAMPLE)

    def test_living_person(self):
        self.expect("nobody who might be living", self.good.replace("0 TRLR", "0 @I9@ INDI\n1 NAME X\n0 TRLR"))

    def test_living_name(self):
        self.expect("no hidden person's name", self.add("1 NOTE Told by Wren Oakhollow"))

    def test_ssn(self):
        self.expect("no Social Security", self.add("1 NOTE 000-12-3456"))

    def test_email(self):
        self.expect("no email", self.add("1 NOTE a@example.com"))

    def test_phone(self):
        self.expect("no phone", self.add("1 NOTE 555-555-0100"))

    def test_path(self):
        self.expect("no file locations", self.add("1 NOTE /Users/a/b"))

    def test_extra_tag(self):
        self.expect("only expected kinds", self.add("1 RESI Fernwick"))

    def test_missing_person(self):
        a, b = self.good.index("0 @I6@ INDI"), self.good.index("0 @I7@ INDI")
        self.expect("nobody else has gone missing", self.good[:a] + self.good[b:])

    def test_broken_link(self):
        self.expect("every link leads", self.good.replace("1 FAMS @F2@", "1 FAMS @F99@", 1))

    def test_changed_name(self):
        self.expect("no name was changed", self.good.replace("Tobias", "Tobiah"))

    def test_changed_family(self):
        self.expect("families match", self.good.replace("1 CHIL @I5@\n", ""))


if __name__ == "__main__":
    unittest.main()
