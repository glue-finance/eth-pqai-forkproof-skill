"""What absent.py and arguments.py share: the build they need, the file they write, its kit, and the run that shows what it says."""
import os
import re
import shutil
import subprocess
import sys

from _common import open_project, write
import compiled
import compiler
import generated
import indexer
import runner


def options(ap):
    """The options both scripts have."""
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--threads", metavar="N", help="handed to forge")
    return ap


def opened(a):
    """The project and its index, built where the build was missing. Stops with exit 2 where nothing can be said."""
    project = open_project(a.project)
    did = "" if a.no_build else build(project, a.threads)
    if did:
        print(did)
    index = indexer.build(project)
    if not index.get("ok"):
        print("the contracts do not compile, so nothing can be said:\n" + "\n".join(str(e) for e in index.get("errors", [])[:10]))
        sys.exit(2)
    if not index.get("testsOk", True):
        print("the tests of the project do not compile, so none of them could be chosen to run the app: " + str((index.get("testErrors") or ["no reason given"])[0]).strip().split("\n")[0])
    return project, index


def again(project):
    """The project read again after a file was written, as everybody reads it."""
    project = compiler.Project(project.root)
    return project, indexer.build(project)


def build(project, threads=None):
    """Run `forge build` where there is no build of the sources as they are. Returns a line that says so, or ""."""
    why = compiled.Build(project).why
    if project.kind != "foundry" or not any("forge build" in w for w in why):
        return ""
    forge = shutil.which("forge")
    if not forge:
        return "forge was not found, so the build could not be made"
    got = subprocess.run([forge, "build", "--root", project.root, *_threads(threads)], capture_output=True, text=True, env=runner.settings())
    if got.returncode:
        return "`forge build` failed:\n" + "\n".join((got.stdout + got.stderr).strip().split("\n")[-12:])
    return "ran `forge build`: " + why[0].split(": run ")[0]


def _threads(threads):
    return ["--threads", str(threads)] if threads else []


def refused(why):
    """Say why nothing is decided, and stop with exit 2."""
    for w in why:
        print("NOT DECIDED  " + w)
    sys.exit(2)


def check(sheet, project, file, P, text, folder, command, says):
    """--check: exit 1 when the file that is there is not the one the script would write now. Which of the project's files it may read depends on what
    lies in the folder of whoever wrote it, so of that line only a permission that the project took back is asked for."""
    if not file:
        print(f"no test of this project {says}. Write it: {command}.py . --write")
        sys.exit(1)
    if not file["own"]:
        print(f"{file['path']} was changed by hand outside the lines that are yours. Put it back, or delete it and run {command}.py . --write")
        sys.exit(1)
    more = generated.outgrown(project, file["text"], P["folders"], generated.given(project, P["index"], P["flows"]))
    if more:
        print(f"{file['path']} brings a list of what it may read that the project's own list does not allow any more ({generated.many(more)}). Run {command}.py . --write")
        sys.exit(1)
    same = [generated.RIGHTS.sub("", x) for x in (file["text"], text)]
    same = [re.sub(re.escape(sheet.mark) + r"[0-9a-f]{16}", sheet.mark, x, count=1) for x in same]
    if same[0] != same[1] or not sheet.same_kit(project, folder):
        print(f"{file['path']} is not what this script would write from the code of today. Run {command}.py . --write, and read what changed:")
        for line in generated.changed(*same)[:20] or [f"a kit file in {folder}"]:
            print("  " + line)
        sys.exit(1)


def put(sheet, project, file, text, path, folder, where):
    """Write the file and its kit, or stop before anything is written over that a person made."""
    if file and not file["own"]:
        sys.exit(f"{file['path']} was changed by hand outside the lines that are yours, so it was not written over. Move what you added between the "
                 "two lines \"yours\", delete the rest of the file, and run this again")
    full = os.path.join(project.root, path)
    if not file and os.path.exists(full):
        sys.exit(f"{path} is there and was not written by this script, so it was left as it is. Rename it, or move it, and run this again")
    kit = sheet.kit(project, folder)
    for name, want, there in kit:
        contract = os.path.basename(name)[:-4]
        if there is not None and f" * @title  {contract} - " not in there:
            sys.exit(f"{name} is there and is no file of the skill, so it was left as it is. Rename it, and run this again")
    new = [(name, want) for name, want, there in kit if (there or "").replace("\r\n", "\n") != want]
    new += [(name, want) for name, want, there in sheet.beside(project, folder) if there.replace("\r\n", "\n") != want]
    if not new and file and file["text"] == text:
        print(f"kept   {path}: nothing changed")
        return
    for name, want in new:
        write(os.path.join(project.root, name), want)
        print(f"wrote  {name}" + ("" if os.path.basename(name) in sheet.kits else f": it stands on the same kit. Run {os.path.basename(name)[:-4].lower()}.py . --write too"))
    if not file or file["text"] != text:
        write(full, text)
        print(f"wrote  {path}: {where}")


def run(project, contract, threads=None, more=(), env=None):
    """What forge says of the generated test alone. The whole project is built first: forge compiles only a part of it for one test."""
    forge = shutil.which("forge")
    if not forge:
        return "forge was not found, so the test was not run"
    env = dict(runner.settings(), **(env or {}))
    got = subprocess.run([forge, "build", "--root", project.root, *_threads(threads)], capture_output=True, text=True, env=env)
    if got.returncode == 0:
        got = subprocess.run([forge, "test", "--root", project.root, "--match-contract", f"^{contract}$", *more, *_threads(threads)], capture_output=True, text=True, env=env)
    return got.stdout + got.stderr


def told(out):
    """Print what is not green, and the count."""
    lines = list(dict.fromkeys(l.strip() for l in out.split("\n") if re.match(r"\s*\[(FAIL|SKIP)", l)))
    end = next((l for l in out.split("\n") if l.startswith("Suite result")), None)
    print("\n".join(["", *lines, "ran it: " + end.split(". ", 1)[1].split("; finished")[0] if end else "the test did not run:\n" + "\n".join(out.strip().split("\n")[-15:])]))
