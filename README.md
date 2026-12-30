# Family history with AI

A way to research your family with an AI helper and still be able to believe the result.

AI is fast, patient and good at reading old handwriting. It can also sound sure when it's wrong. One wrong parent puts every ancestor above them in the wrong family. This kit is a set of habits, templates and two small programs meant to stop that.

You can see the method at work on [our family site](https://owentemple.com/family/), and read [how it was made](https://owentemple.com/family/how/).

## The short version

1. Keep one master tree, in ordinary genealogy software.
2. For every parent, ask what record says so. Write down the answer, even when it's "nothing does."
3. Keep the proof with the person: the citation, the words that matter, and a link to the original.
4. Say plainly which links are proven and which aren't.
5. Let the AI find records and make the case. You decide who the parents were.
6. Take living people out before you share anything.

## What's here

| | |
|---|---|
| [RULES.md](RULES.md) | Seven research rules, and what each proof mark means |
| [AI-INSTRUCTIONS.md](AI-INSTRUCTIONS.md) | Text to paste into Claude, ChatGPT or another AI before you start |
| [templates/](templates/) | A search log, a source citation and a written proof argument |
| [privacy/](privacy/) | Two programs that make and check a copy of your tree without living people |
| [example/](example/) | A small made-up family to practice on |

## Start here

You don't need to be a programmer. Only the privacy programs use the command line.

1. Pick your nearest ancestor with a missing or doubtful parent. Just one.
2. Paste [AI-INSTRUCTIONS.md](AI-INSTRUCTIONS.md) into your AI, then tell it who you're working on and what you already have.
3. Log each search in [the search log](templates/research-log.csv), including the ones that find nothing.
4. When you think you have an answer, write it up with [the proof argument](templates/proof-argument.md). If you can't write it, you don't have it yet.
5. Record the parent and the proof mark in your tree.

To use these files, click the green **Code** button on GitHub and choose **Download ZIP**.

## What software do I need?

Any genealogy program that keeps sources and notes for each person and can export a GEDCOM file. We use RootsMagic, which can also mark each parent as proven, disproven or disputed. If yours can't, put the proof mark on the first line of the person's note: "Father: Direct. Mother: Not yet judged."

Keep your master tree somewhere only you can change it, not in a shared online tree.

## Before you share a tree

Read [privacy/README.md](privacy/README.md). The programs there are a help, not a guarantee. You still have to read what you publish.

Be careful what you give an AI, too. Leave out living people's details and Social Security numbers, and check how the service uses what you type.

## Licenses

The programs are under the [MIT license](LICENSE). The writing and templates are under [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). In both cases you can use and change them, as long as you give credit.

The AI model Claude, made by Anthropic, drafted much of the writing and code here. Owen Temple directed the work. Everyone in the examples is made up.
