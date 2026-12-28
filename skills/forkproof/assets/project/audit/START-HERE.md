# For the auditor: start here

**What this file is for:** everything a person or an AI from outside needs before reading the first line: what is in scope,
how to build and test it, in which order to read, what is not a finding, and how to report one without telling the world.

## 1. Scope

The commit, the files, the compiler, the chains and what is out of scope are in section 1 of [`SECURITY.md`](SECURITY.md).
A report names that commit.

## 2. Set up

{{setup}}

What must come out: every test passes, except the guarantee of a finding that [`FINDINGS.md`](FINDINGS.md) lists as open.
One forge at a time in one build folder: a second auditor, or a second AI, works in a second copy of the project.

## 3. In which order to read

1. [`SECURITY.md`](SECURITY.md): who may do what, the promises, and what the design trusts.
2. `ARCHITECTURE.md`, when it exists: the contracts, the storage and the path of each call.
3. [`WHY.md`](WHY.md): each choice a careful reader could take for a mistake, and what goes wrong without it.
4. The contracts, with the entry points of section 3 of [`SECURITY.md`](SECURITY.md) beside them.
5. `ATTACK-MAP.md`, when it exists: what was tried already, and its section "Where to push next".
6. `TESTS-LIST.md`: search it by behaviour before you write a proof, because a test may already make your attack.

## 4. What is not a finding

- A behaviour that [`WHY.md`](WHY.md) states under "What it leaves, by design", or section 7 of [`SECURITY.md`](SECURITY.md)
  accepts. Tell us when the reason written there is wrong: that is a finding.
- A loss that only the caller of the call suffers, through its own arguments, its own wallet or a token it built itself.
- A trusted party of section 7 doing what the section says it can do. Doing more than that is a finding.
- A cost in gas, a style, a name, or a tool's warning with no input that shows the harm.

## 5. How to report

**Report it in private, before anybody else can read it:** *not answered yet: where to write, and how soon you answer.
On GitHub, "Report a vulnerability" under the repository's Security tab opens a private report once it is switched on.*

A report we can act on holds four things: the promise that breaks, in one sentence; the state and the calls that break it; a
test that shows it on the commit in scope; and who loses what. Do not open a public issue, and do not try it on a chain where
somebody's money is.

What happens then: each report gets an entry in [`FINDINGS.md`](FINDINGS.md), with a test that proves the harm and a test of
the promise. You are told the outcome: fixed, accepted with its reason, or not reproducible with the reason why. An accepted
finding stays in that file, with how bad it is.
