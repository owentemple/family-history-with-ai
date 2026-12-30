# Make a public copy of your tree

These two programs work on GEDCOM files, the format genealogy programs use to share trees. They run on your own computer and don't send your file anywhere.

- `make_public_copy.py` writes a new file without living people. It never changes your original.
- `check_public_copy.py` checks the new file separately. If the check fails, the new file isn't saved.

> **This is a help, not a guarantee.** It has been tested on one real tree of about 3,100 people, exported from both RootsMagic and Ancestry, and on made-up ones. Other programs write their files differently. Read the new file yourself before you share it. If a mistake could hurt someone, don't rely on this.

Your genealogy program may have its own "hide living people" option. Check what it does. When we tested one, it hid the names but left the exact birth dates.

## How to use it

You need Python 3.9 or later and nothing else.

1. Export your **full** tree as a GEDCOM file, in UTF-8, with any "hide living" option turned **off**. The programs need living people's real names so they can search for them.
2. Open Terminal (Mac) or Command Prompt (Windows) in this kit's main folder.
3. Run this with your own file names. On Windows, type `py` instead of `python3`.

```
python3 privacy/make_public_copy.py my-tree.ged public-tree.ged
```

4. Open the new file in a text editor and search for people you know are living.

Keep your full export private. Don't put it in a shared folder.

## Who is left out

Everyone is treated as living unless your file shows one of these:

- a death, burial or cremation with a year, a place or a source
- a birth more than 110 years ago, either recorded or worked out from parents and children

A bare "deceased" tick isn't enough. The program lists those people so you can add what you know. It will leave out some people who died long ago, because the other mistake is worse.

People marked private or confidential are left out as well.

## What is copied

Names, sex, birth, baptism, death, burial, marriage, divorce and family links. Photos, homes, contact details and anything the program doesn't recognize are left out. A marriage is left out if either person might be living.

| Add this | To do this |
|---|---|
| `--sources` | Copy source titles and page details |
| `--notes` | Copy notes. This is the riskiest option |
| `--also-remove I12,I40` | Leave out more people, by their ID in the file |
| `--years 120` | Wait longer before presuming someone has died |

With `--sources` or `--notes`, any text that names a hidden person is left out whole. Social Security numbers, emails, phone numbers and file locations are blacked out. Any nine digits in a row are blacked out too, which catches some microfilm numbers.

## What it can't catch

- **Descriptions without a full name,** such as "her youngest daughter, who teaches in Fernwick."
- **Nicknames and misspellings** that aren't in your tree.
- **Living people who aren't in your tree** but are named in a note or a source title.
- **A wrong death.** If your tree says a living person died in 1990, the programs believe it.
- **The same person entered twice,** once as living and once as dead. The check lists shared names for you to look at.

Taking people out can also split your tree into pieces, because living people often connect the branches.

## Test it

```
python3 -m unittest discover tests
```
