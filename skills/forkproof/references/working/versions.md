# Versions: the project's, and the one that runs

Read this when the skill was updated, when a project was written with another version than the one on this computer, or
when the app or a script names two versions.

**The rule:** every version reads the files of the versions before it, where they are and as they are. An update never
makes a project unreadable, and nothing is lost by waiting. What a newer version asks of an older project is a short list
of things to do once, each with its command.

## Two versions

| Version | Where it is written | Who changes it |
| --- | --- | --- |
| of the skill on this computer | the header of `SKILL.md` | `update.py --apply` |
| the project was written with | `.forkproof/version.json`, the stamp | `init.py` when it sets a project up, `version.py --stamp` after that |

A project that has `.forkproof/config.json` and no stamp was written with 1.0.0, the only version that wrote none. A
folder with no `.forkproof/config.json` was never set up and has no version.

## What to run

```bash
python3 <skill>/scripts/version.py <project>            # the two versions, and what lies between them; writes nothing
python3 <skill>/scripts/version.py <project> --stamp    # after the steps are done: the project says the new version
python3 <skill>/scripts/version.py <project> --check    # exit 1 while the two differ
python3 <skill>/scripts/version.py --list               # every version: what it added, what it reads, what to do once
```

| It says | What it means | What you do |
| --- | --- | --- |
| the same version twice | the project is in step | nothing |
| `BEHIND`: the project is on an older version | everything is read as it is; a few things are to do once | do each step it lists, then `--stamp` |
| `AHEAD`: the project is on a newer version | somebody worked on it with a newer copy of the skill; what that version added is not read here | `update.py --apply`, with the person's yes, then run it again |
| `NOT SET UP` | the skill never wrote its files into this folder | `init.py <project> --dry-run`, then without `--dry-run` once the person said yes |

## The stamp is a statement

`--stamp` writes that the steps are done. It checks nothing, and it never goes back to an older version. So:

- Do every step the tool lists before you stamp. A step that says "look once more" is done when you looked and answered
  what was new, not when the command ran.
- A step that does not apply to the project (it publishes no review, for example) is done by saying so to the person.
- What a script can check, the gate checks whatever the stamp says: `check_docs.py`, `review.py --check`,
  `claims_map.py --check`.
- `check_docs.py` names a project of an older version as `TO DO ONCE`. That line fails only with `--strict`, so the gate
  of every change stays green and the gate of a release does not. A project of a newer version is `OLDER SKILL`, which
  fails: update first.

Tell the person in plain words what the new version asks of their project and what the project gains, before you do the
steps. The steps change files of theirs (the claims map, `.gitignore`, the published folder), so the usual rule holds:
show what would change, and ask before a file that is committed or published is replaced.

## In the app

The header shows the version of the app and, when it differs, the version of the project. The page **Versions**
(`#/version`) lists the steps to do once with a button that copies each command, what stays as it is, and what the
project gains. A page that came with a later version says so where an older review holds nothing for it.

**Another project's review** (the buttons "Import a project" and "Compare") carries the version that made it:

- An older review is read as it is. The pages that came later say that they came later.
- A newer review is read as far as this version knows it. The app names the command that updates the skill.
- A review whose folder `forkproof/` is written in a newer shape (`standard` in its `site.json`) is refused, with the same
  command. The shape is `2` from version 1.5.0 on, and `1` in the versions before it. This version reads both.

## What is kept between two runs

So that a large project opens at once, the app and the scripts keep their last reading of the code in the cache folder of
the person's account: `~/Library/Caches/forkproof` on a Mac, `~/.cache/forkproof` on Linux, `%LOCALAPPDATA%\forkproof` on
Windows. It is used again only when every file the compiler read holds the same bytes, the settings are the same and the
same code of the skill reads them, so an update of the skill reads every project anew.

- It is never in the project: a repository cannot carry a reading that stands in for its code.
- `FORKPROOF_CACHE=<folder>` names another place. `FORKPROOF_CACHE=off` keeps nothing; use it where a reading must be
  shown to be fresh, such as a measurement of how long a reading takes.
- A sandbox that may not write there keeps nothing, and everything works as without it.
- The app shows the last review while it reads the project again, under a line that says from when it is. Do not quote a
  figure from the page while that line is there: wait until it is gone, or use `review.py --report`, which reads first.
- A file that changes while the compiler reads it would leave a reading of no moment that ever was. The bytes are compared
  before and after: when they differ, nothing is kept and the project is read again. The app stops a reading, with every
  program it started, as soon as a file changes.
- While a file does not compile, the app goes on showing the last review that was read whole, under a line that says so and
  names the error with its file and its line. When the error is in a test and the contracts did not change, everything
  about the contracts still holds.
- A whole build with Foundry is started only for what one run of the compiler cannot do: files that ask for different compiler
  versions, or an import that only Foundry finds. An error in the source never starts one.

## When you change the skill itself

A version that is published gets an entry in `data/versions.json`, after the last one: `adds` (each part of the review
data it added, with the page that shows it), `keeps` (what it still reads of an older project), `once` (what such a
project does one time, with the script that helps) and `standard`. The self-test fails when the last entry is not the
version of `SKILL.md`, or when a step names a script that does not exist. Prefer a reader that still reads the older shape
over a step to do once: each step is work for every project that uses the skill.
