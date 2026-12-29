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
python3 <skill>/scripts/website.py <project> --workflow     # write the folder, and the workflow that publishes it
python3 <skill>/scripts/website.py <project> --look         # look at it on this computer, as a visitor will see it
```

The first command writes `<project>/forkproof/` and a workflow that puts the review on GitHub Pages. It commits nothing and
pushes nothing: the owner of the project does, once they have looked at the pages.

**The folder holds no copy of the project's code, tests or documents.** Those stay where the project keeps them. The
folder names each one, with the SHA-256 it had when the review was made, and the pages read the original. What the folder
does hold is what the review says about the code: the names, the comments that explain a function, the checks and their
answers. So it becomes public together with the code and never before it.

| How the review is opened | Where its pages read a source file or a document |
| --- | --- |
| on GitHub Pages, published by the workflow (`--workflow`) | beside the page: the workflow copies the listed files of that commit into what it uploads, and commits nothing |
| on GitHub Pages, published from a branch | in the repository's own folders, one level above `forkproof/`, because GitHub then shows the whole repository. It needs an empty file `.nojekyll` at the top of the repository, or GitHub turns every Markdown file into another page |
| `website.py --look` | on this computer, at `127.0.0.1` only. Nothing is sent anywhere |
| `forkproof/index.html`, opened by a double click | on GitHub, because a browser does not let such a page read the files beside it. For a private repository the page of a file says where the file is and names `--look`. Every other page works |

A page that can read none of these asks GitHub for the file at the commit of the review. A file that differs from the one
the review was made from is still shown, with a sentence that it changed and that the lines may be off.

**Commit the files, then write the review.** `site.json` names the last commit, and a visitor finds there only what that
commit holds. `website.py` names each file its pages show that is in no commit as it is on the disk.

**The workflow runs when the folder changes, not at every change of the code.** The code on the site is then the code the
review was made from. From then on the folder belongs to the documents that must stay in step: `check_docs.py` and
`website.py --check` say when the code changed after the review was made. A folder that still holds copies of the
project's files, as versions 1.0.0 to 1.4.0 of the skill wrote them, is named too: `website.py` writes it again and takes
away the copies it wrote, and nothing else.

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
- **Its code is read from its own repository**, at the branch, tag or commit of your link. A file that changed there since
  the review was made is read at the review's commit, and the page says that the repository has a newer one. When that
  commit is gone too, the page shows the file as it is and says that it changed.
- **It is that project's own review of itself.** Its answers, its CROPS level and its expiry date are what its authors
  wrote and published. The app shows them; it does not check them. To check them, clone the repository and run the review
  on the code: the checks then run on your computer, and the authors' answers are yours to read again.

## Compare two projects

**Compare**, at the top, puts your project beside one you imported: the CROPS level and its four parts, the expiry date,
the gas grade and the call it rests on, what a key can do, what the app needs from outside, the audit checks and the
tests. Read each line with the code in mind: a small vault and a lending market are not the same work, and a line that
is better is not a judgement of the whole.

## What is in the folder

This is `standard` 2.

| File | What it holds |
| --- | --- |
| `index.html`, `*.css`, `*.js`, `*.svg` | the review app's own pages, as they were when the review was made |
| `README.md`, `LICENSE` | what the folder is, for a person who finds it on GitHub, and the licence of the app's files |
| `site.json` | what the folder is, for a program: where the project's files are, and the hash of each one |
| `data/index.js` | everything the pages show except the text of the project's files: the contracts and functions, the checks and their answers, CROPS, the coming forks and the expiry date, the gas, the tests, the list of documents |
| `data/ref-N.js` | one page of the skill's own library that the review links to |
| `data/site.js` | what the pages need of `site.json`, in a form a page can load without a server |

`site.json`:

| Key | Meaning |
| --- | --- |
| `standard` | the number of this description: `2`. A reader refuses a number higher than the one it knows |
| `version` | the version of the skill that wrote the folder |
| `made` | the day, as `2026-03-01` |
| `commit` | the commit the project was at, whole, or empty when it had none |
| `repository` | the project's address on GitHub, `https://github.com/owner/name`, or empty. It is the `repository` of `.forkproof/config.json`, or the git remote |
| `project` | the project's folder inside the repository, or empty when the project is the whole repository |
| `folder` | this folder inside the project: `forkproof` |
| `from` | the SHA-256 of every file the review was made from, by its path inside the project: a changed file means that the review is older than the code |
| `shown` | the ones among them that the pages show whole: the source files, the tests and the documents. A settings file is in `from` and not here |
| `links` | for a path of `shown` that is a link, the file it leads to. GitHub answers a link with the name in it, not with the file |
| `files` | the files `website.py` wrote, which it may replace or remove the next time |

So a file of the project is in the repository at `project`, then its path, or the path `links` gives for it. At `commit` it
is the file the review was made from, unless it held a change that was in no commit: its SHA-256 tells which.

Each file in `data/` is one JSON value after a fixed beginning, so that a page can load it without a server and a program
can read it without running it:

```text
data/index.js     FORKPROOF.put("index",{ … });
data/ref-3.js     FORKPROOF.put("ref-3",{ … });
data/site.js      FORKPROOF.about={ … };
                  FORKPROOF.map={ "ref:references/testing/fuzzing.md":"ref-3", … };
                  FORKPROOF.files=[ ["src/Vault.sol","<SHA-256>"], … ];
```

What is published has one folder more: `at/0.txt`, `at/1.txt` and so on, the files of `shown` in their order. The workflow
puts them there, and a repository that commits such a folder has it replaced. They have numbers for names because a web
host leaves out or changes some names a repository may have.

## What a reader of the folder must do

The folder comes from somebody you do not know. A program that reads it keeps these rules, as the review app does
(`app/server/others.py`):

1. **Parse it, never run it.** Take the JSON between the fixed beginning and the end. Refuse a file of any other shape.
2. **Ask one address.** The files come from `raw.githubusercontent.com`; refuse a redirect to anywhere else. Read from the
   repository the reader named, not from the one `repository` names.
3. **Ask only for what `from` lists,** and only by a plain path: refuse one that starts with `/`, holds `..`, a backslash
   or a sign nobody can see.
4. **Compare each file with its SHA-256** and say when it differs. Two files that differ only in how a line ends (git
   changes that between two computers) are the same. Never show a file as the reviewed one because the comparison could
   not be made.
5. **Set a size limit and a time limit** for each file.
6. **Write every text as text.** No name, note or comment of the folder ever becomes part of a page, and a number is
   checked to be a number.
7. **Send nothing about your own project.** The only thing GitHub learns is which files were asked for.
8. **Say whose review it is**, on every page that shows it.
9. **Say which version made it.** `version` of `site.json` is the skill that wrote the folder. A review of an older
   version holds less: show what it has, and say of a page that came later that it came later, never that the project
   has nothing there. A review of a newer version in the same `standard` is shown as far as the reader knows it.
   `data/versions.json` of the skill lists what each version added.

### Standard 1

Versions 1.0.0 to 1.4.0 of the skill wrote `standard` 1, and such a folder is still read. It holds a copy of each file its
pages show: `data/file-N.js` for a source file and `data/doc-N.js` for a document, each one
`FORKPROOF.put("file-3",{"ok":true,"path":…,"text":…,"sha256":…});`. The names are in the `map` of `data/site.js`
(`"file:src/Vault.sol":"file-3"`, `"doc:README.md":"doc-0"`), which has no line `FORKPROOF.files`. Its `site.json` has no
`repository`, `project`, `folder`, `shown` or `links`, and `commit` may be short. A program that reads both looks at
`standard` first, and takes the text from the copies of a folder of standard 1 and from the repository for standard 2.

## When an import is refused

| The app says | Why, and what to do |
| --- | --- |
| it has no folder `forkproof/` with a review in it, or it is not public | the project has not published one, or the folder is on another branch: use the link of that branch |
| this review was made by a newer Forkproof, which writes the folder in a shape this one does not read | the `standard` of its `site.json` is higher than yours: update yours (`update.py --apply`), then import it again |
| this review lacks a part every version of Forkproof writes | the file was cut or changed by hand: its authors run `website.py` again |
| … is not in the shape this app reads | somebody changed the file by hand, or it is not a review: its authors run `website.py` again |
| a file of the review is missing from the repository | the folder was committed in part: its authors commit all of it |
| … is not in the repository, neither as it is now nor at the commit the review was made from | this one file was removed, and the commit is not in the repository (a history that was rewritten, or a commit that was never pushed): the rest of the review is read as usual, and its authors run `website.py` again |
| GitHub could not be reached, or GitHub answered 429 | the connection, or GitHub's limit: try again in a while |
