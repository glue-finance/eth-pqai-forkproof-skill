#!/usr/bin/env python3
"""The size gate: every contract of the project against the limits of the chain it deploys on, with its deploy cost.

  python3 check_sizes.py [project]                  the limits written in .forkproof/config.json, else today's
  python3 check_sizes.py [project] --limits eip-170 | eip-7954
  python3 check_sizes.py [project] --markdown       the table as Markdown (gas_table.py puts it in audit/GAS-COSTS.md)

It reads the artifacts of the last build, so build the whole tree first (`forge clean && forge build`): a contract
compiled alone can differ by some bytes. Exit 0 when every runtime and every creation code is under its limit, 1 when
one is over, 2 when there is no build to read.

  eip-170    24,576 bytes of runtime, 49,152 of creation code: the limits of Ethereum mainnet today.
  eip-7954   65,536 and 131,072: scheduled for the Glamsterdam fork (see references/forks/glamsterdam.md for its level
             and date). A contract over 24,576 bytes deploys only on a chain that already runs it.

The deploy cost printed is EIP-8037's state gas for the code and the new account, (bytes + 120) * 1,530, a figure
derived from the EIP's constants. On top come the constructor's regular gas and 97,920 state gas for every storage slot
the constructor creates: only a measured deployment says what is paid.
"""
import argparse
import os
import sys
import time

from _common import open_project

LIMITS = {"eip-170": (24576, 49152), "eip-7954": (65536, 131072)}


def state_gas(runtime):
    return (runtime + 120) * 1530


def collect(project):
    sizes = project.runtime_sizes()
    rows = []
    for name, s in sorted(sizes.items(), key=lambda kv: -kv[1]["runtime"]):
        if s["runtime"] == 0:
            continue
        rows.append({"name": name, "runtime": s["runtime"], "init": s["init"], "stateGas": state_gas(s["runtime"]),
                     "builtAt": s.get("builtAt", 0)})
    return rows


def limits_of(project, flag=None):
    cfg = project._read_json(os.path.join(project.root, ".forkproof", "config.json")) or {}
    key = (flag or cfg.get("sizeLimits") or "eip-170").lower()
    if key not in LIMITS:
        sys.exit(f"unknown limits `{key}`: write eip-170 or eip-7954")
    return key, LIMITS[key]


def markdown(rows, key, lim):
    L = [f"Limits: {key} ({lim[0]:,} bytes of runtime, {lim[1]:,} of creation code). Deploy state gas is `(bytes + 120) * 1,530`",
         "(EIP-8037, derived from its constants: the code and the new account). The constructor's regular gas and 97,920 state gas for",
         "each storage slot it creates come on top.", "",
         "| Contract | Runtime (bytes) | Room left | Creation code (bytes) | Deploy state gas |", "| --- | ---: | ---: | ---: | ---: |"]
    for r in rows:
        L.append(f"| `{r['name']}` | {r['runtime']:,} | {lim[0] - r['runtime']:,} | {r['init']:,} | {r['stateGas']:,} |")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--limits")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    project = open_project(a.project)
    key, lim = limits_of(project, a.limits)
    rows = collect(project)
    if not rows:
        print(f"no build artifact of a contract of {project.src}/ under {project.out}/: build the project first "
              "(forge clean && forge build, or npx hardhat compile)")
        sys.exit(2)
    if a.markdown:
        print(markdown(rows, key, lim))
        return
    over = []
    width = max(len("contract"), max(len(r["name"]) for r in rows))
    print(f"limits: {key}: runtime {lim[0]:,} bytes, creation code {lim[1]:,} bytes")
    print(f"{'contract'.ljust(width)}  {'runtime':>8}  {'room':>8}  {'creation':>8}  {'deploy state gas':>16}")
    for r in rows:
        flag = ""
        if r["runtime"] > lim[0]:
            flag = "  OVER (runtime)"
            over.append(r["name"])
        elif r["init"] > lim[1]:
            flag = "  OVER (creation code)"
            over.append(r["name"])
        elif key == "eip-7954" and r["runtime"] > LIMITS["eip-170"][0]:
            flag = "  deploys only on a chain that runs EIP-7954"
        print(f"{r['name'].ljust(width)}  {r['runtime']:>8,}  {lim[0] - r['runtime']:>8,}  {r['init']:>8,}  {r['stateGas']:>16,}{flag}")
    # A build that ran after the last edit rewrote at least one artifact: the one of the file that changed, or of a
    # file that imports it. So the build is stale exactly when a source is newer than every artifact.
    built = max(r["builtAt"] for r in rows)
    for folder, _, files in os.walk(os.path.join(project.root, project.out)):
        for f in files:
            if f.endswith(".json"):
                built = max(built, os.path.getmtime(os.path.join(folder, f)))
    newest_src = max((os.path.getmtime(os.path.join(project.root, p)) for p in project.sources(project.src)), default=0)
    if newest_src > built:
        print("NOTE: a source file is dated after the last build (" + time.strftime("%Y-%m-%d %H:%M", time.localtime(built)) +
              "). If its content changed, build again before you trust these figures.")
    if over:
        print(f"SIZE GATE: {len(over)} over the limit: {', '.join(over)}")
        sys.exit(1)
    head = min(lim[0] - r["runtime"] for r in rows)
    print(f"size gate passed: {len(rows)} contract{'' if len(rows) == 1 else 's'}, smallest room {head:,} bytes")


if __name__ == "__main__":
    main()
