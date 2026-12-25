"""What every script of the skill shares: where the skill is, and how a project is opened."""
import os
import sys

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(SCRIPTS)
sys.path.insert(0, os.path.join(SKILL, "app", "server"))

import compiler  # noqa: E402


def open_project(path="."):
    """The project at `path`, or an exit with a sentence that says what is missing."""
    root = os.path.abspath(path)
    if not os.path.isdir(root):
        sys.exit(f"{root} is not a folder")
    project = compiler.Project(root)
    if not project.sources(project.src):
        sys.exit(f"no Solidity file under {os.path.join(root, project.src)}. No contract yet? Create the project first: forge init. "
                 "Otherwise run this from the project's root, or write the source folder in "
                 '.forkproof/config.json: {"src": "contracts"}')
    return project


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
