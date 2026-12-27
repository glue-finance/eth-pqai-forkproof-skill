# The folder `forkproof/`: the published review, and the standard

**What this file is for:** what `website.py` writes into a project, so that anybody can open the review, import it into
their own review app, or compare two projects. Read it when a project goes public, when an import is refused, or when you
write another program that reads or writes such a folder.
**Open next:** the part "When the project goes public" of [the skill's first page](../../SKILL.md) for the steps and for
who decides; [../design/crops.md](../design/crops.md) for the level a review shows.

## Contents

- [Publish a review](#publish-a-review)
- [Look at another project](#look-at-another-project)
- [Compare two projects](#compare-two-projects)
- [What is in the folder](#what-is-in-the-folder)
- [What a reader of the folder must do](#what-a-reader-of-the-folder-must-do)
- [When an import is refused](#when-an-import-is-refused)

## Publish a review

```bash
python3 <skill>/scripts/website.py <project> --workflow
```

It writes `<project>/forkproof/` and a workflow that puts the folder on GitHub Pages. It commits nothing and pushes
nothing: the owner of the project does, once they have looked at the pages (`forkproof/index.html` opens by a double
click). The folder holds the source code and the audit documents, so it is published with the code and never before it.

From then on the folder belongs to the documents that must stay in step: `check_docs.py` and `website.py --check` say when
the code changed after the review was made.

A project follows the standard when the folder `forkproof/` sits at the root of its public repository. When a repository
holds several projects, each has its own folder, and the link to import is the one of the project inside the repository.

## Look at another project

In the review app (`review.py`): **Import a project**, at the top, and a GitHub link. These all work:

```text
https://github.com/owner/project
https://github.com/owner/project/tree/v2              one branch, tag or commit
https://github.com/owner/repository/tree/main/vault   one project of a repository that holds several
owner/project
```

- **It is for viewing only.** The app writes no answer and no file about somebody else's project, and it forgets the
  project when it stops.
- A strip at the top says whose project is on the screen, and **Back to your project** returns to yours.
- **It is that project's own review of itself.** Its answers, its CROPS level and its expiry date are what its authors
  wrote and published. The app shows them; it does not check them. To check them, clone the repository and run the review
  on the code: the checks then run on your computer, and the authors' answers are yours to read again.

## Compare two projects

**Compare**, at the top, puts your project beside one you imported: the CROPS level and its four parts, the expiry date,
the gas grade and the call it rests on, what a key can do, what the app needs from outside, the audit checks and the
tests. Read each line with the code in mind: a small vault and a lending market are not the same work, and a line that
is better is not a judgement of the whole.

## What is in the folder

| File | What it holds |
| --- | --- |
| `index.html`, `*.css`, `*.js`, `*.svg` | the review app's own pages, as they were when the review was made |
| `README.md`, `LICENSE` | what the folder is, for a person who finds it on GitHub, and the licence of the app's files |
| `site.json` | what the folder is, for a program |
| `data/site.js` | when it was made and at which commit, and the list that gives the file of each source file and document |
| `data/index.js` | everything the pages show: the contracts and functions, the checks and their answers, CROPS, the coming forks and the expiry date, the gas, the tests, the list of documents |
| `data/file-N.js` | one source file |
| `data/doc-N.js` | one audit document |
| `data/ref-N.js` | one page of the skill's own library that the review links to |

`site.json`:

| Key | Meaning |
| --- | --- |
| `standard` | the number of this description: `1`. A reader refuses a number higher than the one it knows |
| `version` | the version of the skill that wrote the folder |
| `made`, `commit` | the day, and the commit of the project when it had one |
| `from` | the SHA-256 of every file the review was made from: a changed file means that the review is older than the code |
| `files` | the files `website.py` wrote, which it may replace the next time |

Each file in `data/` is one JSON value after a fixed beginning, so that a page can load it without a server and a program
can read it without running it:

```text
data/index.js     FORKPROOF.put("index",{ … });
data/file-3.js    FORKPROOF.put("file-3",{ … });
data/site.js      FORKPROOF.about={ … };
                  FORKPROOF.map={ "file:src/Vault.sol":"file-3", … };
```

## What a reader of the folder must do

The folder comes from somebody you do not know. A program that reads it keeps these rules, as the review app does
(`app/server/others.py`):

1. **Parse it, never run it.** Take the JSON between the fixed beginning and the end. Refuse a file of any other shape.
2. **Ask one address.** The files come from `raw.githubusercontent.com`; refuse a redirect to anywhere else.
3. **Set a size limit and a time limit** for each file.
4. **Write every text as text.** No name, note or comment of the folder ever becomes part of a page, and a number is
   checked to be a number.
5. **Send nothing about your own project.** The only thing GitHub learns is which files were asked for.
6. **Say whose review it is**, on every page that shows it.
7. **Say which version made it.** `version` of `site.json` is the skill that wrote the folder. A review of an older
   version holds less: show what it has, and say of a page that came later that it came later, never that the project
   has nothing there. A review of a newer version in the same `standard` is shown as far as the reader knows it.
   `data/versions.json` of the skill lists what each version added.

## When an import is refused

| The app says | Why, and what to do |
| --- | --- |
| it has no folder `forkproof/` with a review in it, or it is not public | the project has not published one, or the folder is on another branch: use the link of that branch |
| this review was made by a newer Forkproof, which writes the folder in a shape this one does not read | the `standard` of its `site.json` is higher than yours: update yours (`update.py --apply`), then import it again |
| this review lacks a part every version of Forkproof writes | the file was cut or changed by hand: its authors run `website.py` again |
| … is not in the shape this app reads | somebody changed the file by hand, or it is not a review: its authors run `website.py` again |
| a file of the review is missing from the repository | the folder was committed in part: its authors commit all of it |
| GitHub could not be reached, or GitHub answered 429 | the connection, or GitHub's limit: try again in a while |
