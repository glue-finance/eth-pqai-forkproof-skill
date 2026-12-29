"""The tests that hold a row of the lists though nobody wrote so: the ones a script of the skill made for this project.

Three scripts write such tests, and each leaves a mark that says what a test is about:

    absent.py             one test for each part the app does not have. A row that the code answers with "does not apply" is held by them when
                          every feature it needs has such a test: it is red on the day somebody adds the part
    arguments.py          two arguments exchanged, and both ends of every setting. Of the rows about those it says a part (`TRIED`), and no row whole
    repository_tests.py   one test for each question about the documents and the settings. `data/repository-questions.json` says which rows
                          a test answers to their end, and what it leaves of the others

Read from the text of the tests alone, so that the counts are the same before and after a build, and whether the tests were compiled or
only listed. As for a test a person names, that it is there is all this says: whether it passes is for the run to say, and whether a
generated file is still the one of today's code is for `absent.py --check`.
"""
import re

import absent
import arguments
import repository

PART = re.compile(r"function test_([A-Z]+\d+)_\w+\(\) public \{\s*_absent\(\s*\"[^\"]*\",\s*\"[^\"]*\",\s*_(\w+)\(\)")


# {a row of the lists: (which test of arguments.py says a part of it, what it leaves)}
TRIED = {
    "TOB-31": (2, "the functions that only read, and whether each reason in `_explained()` is right"),
    "TOB-26": (3, "whether a number the code gives no highest value should have one, and the numbers of a constructor or in a list"),
    "KRT-20": (3, "whether every other function still works with each setting at its ends"),
    "PSH-44": (3, "the zero address, the constructors, and a limit that the present state already breaks"),
}


def _written(sheet, project):
    """The text of a generated file, or "" when there is none or a person changed what the script wrote."""
    file = sheet.read(project)
    return file["text"] if file and file["own"] and sheet.same_kit(project, sheet.home(project)[1]) else ""


def parts(project):
    """{feature: the id of the test that says the app has no such part}."""
    return {key: i for i, key in PART.findall(_written(absent.SHEET, project))}


def tried(project):
    """{row: {"tests", "left"}} of the rows of which the generated test of arguments.py says a part."""
    ids = {int(n): letters + n for letters, n in re.findall(r"function test_([A-Z]+)(\d)_", _written(arguments.SHEET, project))}
    return {row: {"tests": [ids[n]], "left": left} for row, (n, left) in TRIED.items() if n in ids}


class Held:
    """What the tests of one project hold by themselves."""

    def __init__(self, index, project):
        there = index.get("testsOk", True)              # tests that do not compile hold nothing
        self.parts = parts(project) if there else {}
        self.whole = repository.held(project, index) if there else {}
        self.part = {**tried(project), **repository.held(project, index, whole=False)} if there else {}

    def absent(self, row):
        """The tests that hold that the app has nothing of what the row needs, or none when one of its features has no such test."""
        needs = row.get("needs") or []
        return list(dict.fromkeys(self.parts[n] for n in needs)) if needs and all(n in self.parts for n in needs) else []
