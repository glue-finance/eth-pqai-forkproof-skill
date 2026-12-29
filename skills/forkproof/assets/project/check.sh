#!/usr/bin/env bash
# The regression gate: every change passes it before it lands. It runs every step, also after one that fails, and ends
# with the list of the steps that failed. Only a build that fails stops it at once.
#
#   bash .forkproof/check.sh                                 every change
#   bash .forkproof/check.sh --release                       before a release: also the deep runs, and nothing left to answer
#   FORGE_FLAGS="--threads 2" bash .forkproof/check.sh       flags for every `forge test`
#   SKILL=/path/to/forkproof bash .forkproof/check.sh        the folder of the forkproof skill, when it is not found
#
# One forge at a time in one build folder. Two AI agents, or two people, that build at the same moment work in two copies
# of the project: in one folder each reads the other's half-written build.
#
# A red test that is the guarantee of an open finding of audit/FINDINGS.md is expected: read its name in the output of
# step 2. Every other red is a fault.
#
# This file is the project's own. Change it and add steps to it: the skill never writes over it. It reads the tests and the documents where the
# project keeps them: `places.py` of the skill says where that is.
# Exit 0 when every step holds, 1 when one failed, 2 when the skill or the build tool was not found.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2

PYTHON="${PYTHON:-python3}"
RELEASE=""
if [ "${1:-}" = "--release" ]; then RELEASE=1; fi

# the skill: $SKILL, then the version this project pins with npm, then the folder init.py noted on this machine, then
# where an AI keeps its skills
find_skill() {
  local noted=""
  if [ -f .forkproof/cache/skill ]; then noted="$(head -n 1 .forkproof/cache/skill)"; fi
  for at in "${SKILL:-}" node_modules/forkproof/skills/forkproof "$noted" .agents/skills/forkproof .claude/skills/forkproof \
            "$HOME/.agents/skills/forkproof" "$HOME/.claude/skills/forkproof"; do
    if [ -n "$at" ] && [ -f "$at/scripts/check_docs.py" ]; then echo "$at"; return; fi
  done
}
SKILL="$(find_skill)"
if [ -z "$SKILL" ]; then
  echo "the forkproof skill was not found. Set SKILL to its folder, the one that holds SKILL.md: SKILL=/path/to/forkproof bash .forkproof/check.sh" >&2
  exit 2
fi

FAILED=""
NOW=""
step() { NOW="$1"; printf '\n== %s\n' "$NOW"; }
run() { "$@" || FAILED="$FAILED
  $NOW"; }
skill() { local script="$1"; shift; run "$PYTHON" "$SKILL/scripts/$script" . "$@"; }
# where the project keeps a document, and whether it has tests of a kind
at() { "$PYTHON" "$SKILL/scripts/places.py" . --path "$1"; }
has() { "$PYTHON" "$SKILL/scripts/places.py" . --has "$1" > /dev/null; }

# forge's style hints would hide the result among many lines. `forge lint` prints them when you want them
export FOUNDRY_LINT_LINT_ON_BUILD=false

if [ -f foundry.toml ]; then
  command -v forge > /dev/null || { echo "forge is not installed or not on the PATH: https://getfoundry.sh" >&2; exit 2; }
  step "1. a clean build"
  { forge clean && forge build; } || { echo "the build fails, so nothing else was run" >&2; exit 1; }
  step "2. the whole suite"
  # forge says "No tests found" and still ends well, so a project without a test would pass
  if has any; then
    # shellcheck disable=SC2086
    run forge test ${FORGE_FLAGS:-}
  else
    echo "the project has no test yet: test_plan.py --next names the first one"
    run false
  fi
  # the tests in JavaScript, TypeScript or Python, which forge does not run
  if others="$("$PYTHON" "$SKILL/scripts/places.py" . --has scripted)"; then
    step "2. the whole suite: the tests in $others"
    if ls hardhat.config.* > /dev/null 2>&1; then
      run npx hardhat test
    else
      echo "nothing here says how this project runs them: write its command in this file, in the place of this line"
      run false
    fi
  fi
else
  step "1. a clean build"
  { npx hardhat clean && npx hardhat compile; } || { echo "the build fails, so nothing else was run" >&2; exit 1; }
  step "2. the whole suite"
  run npx hardhat test
fi

step "3. the size of every contract"
skill check_sizes.py

step "4. code nobody runs"
skill check_dead_code.py

step "5. the list of the tests"
skill tests_list.py --check

step "6. the gas table"
if [ -f "$(at gasCosts)" ]; then skill gas_table.py --check; else echo "no $(at gasCosts) yet: gas_table.py writes it from the gas tests"; fi

step "7. the answers to Ethereum's coming changes"
if [ -n "$RELEASE" ]; then skill roadmap_ties.py --strict; else echo "step 8 looks up what the answers name and counts the changes without one; --release fails on those"; fi

step "8. the documents against the code"
if [ -n "$RELEASE" ]; then skill check_docs.py --strict; else skill check_docs.py; fi

step "9. the audit checks"
skill review.py --check

if [ -n "$RELEASE" ]; then
  if [ -f foundry.toml ]; then
    step "10. the deep runs of the invariants"
    if ! has invariant; then
      echo "the project has no invariant, so there is nothing to run deeper"
    elif grep -q '^\[profile\.deep' foundry.toml; then
      for seed in ${SEEDS:-0x1 0x2 0x3}; do
        echo "seed $seed"
        # shellcheck disable=SC2086
        FOUNDRY_PROFILE=deep FOUNDRY_FUZZ_SEED="$seed" run forge test --match-test '^(invariant|statefulFuzz)_' ${FORGE_FLAGS:-}
      done
    else
      echo "foundry.toml has no [profile.deep.invariant]: write one with more runs and a greater depth"
      run false
    fi
    if grep -q '^\[profile\.external' foundry.toml; then
      step "11. the tests written for the audit firms' lists"
      # the folder is the one the default profile leaves out: skip = ["test/external/**"]
      apart="$(sed -n 's/^skip *= *\[ *"\([^"]*\)".*/\1/p' foundry.toml | head -n 1)"
      # shellcheck disable=SC2086
      FOUNDRY_PROFILE=external run forge test --match-path "${apart:-test/external/**}" ${FORGE_FLAGS:-}
    fi
    step "12. the bugs planted in a copy"
    if [ -f "$(at mutants)" ]; then
      skill mutate.py --check
    elif [ -f "$(at mutation)" ]; then
      echo "$(at mutation) is kept by hand: read whether it was measured on this code"
    else
      echo "no $(at mutants): no bug was ever planted to see whether the tests notice"
    fi
  fi
fi

if [ -n "$FAILED" ]; then
  printf '\n== the gate is red. These steps failed:%s\n' "$FAILED"
  exit 1
fi
printf '\n== the gate is green\n'
