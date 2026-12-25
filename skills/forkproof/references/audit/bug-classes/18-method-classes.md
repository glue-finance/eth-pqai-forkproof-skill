# Method classes: how to find, not what to find

**What this file is for:** eleven working methods that find bugs no list names, and one bug class that only a method
finds (code that nothing calls).

**Open next:** [../method.md](../method.md) for the audit loop these methods run inside,
[../../testing/invariants.md](../../testing/invariants.md) for campaigns and mutation testing, [the
index](../bug-classes.md).

**Applies when:** always. Use the methods on the parts of the code where the sweep of files 01 to 17, 19 and 20 ended with "no
test found, no bug found": that is where a class without a name is.

**How to read a block.** These are not properties of the code, so the blocks have another shape: what you do, what it
finds, and how you know it is done. The last class has the ordinary shape. Repositories and licences are in
[ATTRIBUTION.md](ATTRIBUTION.md).

## Contents

- [The classes](#the-classes)
  - [Build the context before you hunt](#build-the-context-before-you-hunt)
  - [Review a patch as a list of behaviours](#review-a-patch-as-a-list-of-behaviours)
  - [Turn one bug into a search](#turn-one-bug-into-a-search)
  - [Try to destroy a finding before you report it](#try-to-destroy-a-finding-before-you-report-it)
  - [Break the code on purpose and see whether a test notices](#break-the-code-on-purpose-and-see-whether-a-test-notices)
  - [Test properties, not examples](#test-properties-not-examples)
  - [Take the threat profile of the kind of protocol, and of its age](#take-the-threat-profile-of-the-kind-of-protocol-and-of-its-age)
  - [Measure whether the code is ready to be audited](#measure-whether-the-code-is-ready-to-be-audited)
  - [Detect by structure, never by name](#detect-by-structure-never-by-name)
  - [Judge the severity from impact and likelihood, with the evidence](#judge-the-severity-from-impact-and-likelihood-with-the-evidence)
  - [Reproduce a real incident](#reproduce-a-real-incident)
  - [Every internal function is called by code that ships](#every-internal-function-is-called-by-code-that-ships)

## The classes

### Build the context before you hunt

**What you do.** Read every function on its own before you judge any of them. For each one write what it reads, what
it writes, whom it calls, what it assumes about its caller, and what must hold when it returns.
**What it finds.** The assumption that one function makes and another breaks. A hunt that starts from a list sees only
the function in front of it.
**Done when.** Every external entry point has its notes, and every assumption in the notes names the code that
guarantees it, or is marked as not guaranteed.

**Raised by.** Trail of Bits (`plugins/audit-context-building`).

### Review a patch as a list of behaviours

**What you do.** For every change, list each behaviour the diff changes, the ones the author did not mention included:
a new order of calls, another rounding, a removed check, another error. Write a test for each one. For a security fix,
run the bug proof and the guarantee test before and after it.
**What it finds.** The bug that a fix brings with it, and the sibling the fix forgot.
**Done when.** Each behaviour in the list has a test that differs between the old and the new code, or a note that
says why nobody can observe it.

**Raised by.** Trail of Bits (`plugins/differential-review`, `plugins/post-patch-validation`).

### Turn one bug into a search

**What you do.** Describe the bug without the names of the place where it was found: "a narrow field is written at two
places and checked at one". Search the whole tree for that shape, first narrowly and then more widely.
**What it finds.** The same mistake in the sibling function, in the other library, in the view.
**Done when.** Every hit of the search is a test, or a written reason why it is not the bug.

**Raised by.** Trail of Bits (`plugins/variant-analysis`).

### Try to destroy a finding before you report it

**What you do.** Take the finding's test. Remove the claimed defect from the code: the test must change its result.
Run the same scenario without the attacker: the damage must disappear. Look for the guard that would stop the path
earlier.
**What it finds.** Findings that are not findings: a test that is green for another reason, a loss that also happens
without the attack, a path that a check three calls earlier closes.
**Done when.** The finding survives both: the change of the defect and the control.

**Raised by.** Trail of Bits (`plugins/fp-check`, `plugins/vulnerability-triage-brocards`); Zealynx Krait
(`.claude/skills/krait-poc/references/falsification-gate.md`).

### Break the code on purpose and see whether a test notices

**What you do.** Mutation testing. Change one thing in the source: flip a comparison, drop a revert, swap the rounding
direction, remove a call. Run the suite. Aim first at the newest paths and at these classic operators.
**What it finds.** A mutant that survives is a missing test, or a line that does nothing.
**Done when.** Each survivor has a new test that kills it, or is recorded as equivalent with its reason. How to set up
a run and read it is in [../../testing/invariants.md](../../testing/invariants.md).

**Raised by.** Trail of Bits (`plugins/mutation-testing`).

### Test properties, not examples

**What you do.** State what must be true for every input and after every sequence, and let the fuzzer look for the
exception. Keep a ghost variable for what the contract does not store. Clamp the inputs of a handler to what can land,
and add handlers that hit the boundaries on purpose.
**What it finds.** Sequences that nobody thought of, and rounding that adds up.
**Done when.** The properties cover every value the contract holds and every promise it makes, and a coverage walk
shows that the campaign reached the states the properties are about.

**Raised by.** Trail of Bits (`plugins/property-based-testing`); Pashov (`fizz`).

### Take the threat profile of the kind of protocol, and of its age

**What you do.** Name the type of the protocol (a vault, a lending market, an AMM, a bridge) and list the threats that
type is known for. Then list the threats of each phase of its life: the deployment, the first deposit, the normal
life, a change of settings, a migration, the end.
**What it finds.** Attacks that exist for one hour: the empty pool, the uninitialised proxy, the last person out.
**Done when.** Each threat of both lists points at a test or has a written reason why it does not apply.

**Raised by.** Pashov (`x-ray/references/threats.md`).

### Measure whether the code is ready to be audited

**What you do.** Read the coverage report for the lines and branches no test runs. Search the tests for weak
assertions (a test without an assertion, an approximate comparison without a stated reason, `vm.expectRevert()`
without an error). Compile with every warning on.
**What it finds.** Tests that would pass over a bug, and code whose state nobody has checked yet.
**Done when.** Every line that no test runs is explained, every weak assertion is replaced or justified, and the
compiler prints no warning you cannot explain.

**Raised by.** CD Security (`audit-prep/references/agents/testing-agent.md`); Trail of Bits
(`plugins/building-secure-contracts/skills/code-maturity-assessor`).

### Detect by structure, never by name

**What you do.** Write a detector as a question about structure: which functions call an address that comes from an
argument; which value of a caller flows into a price; which path to this write has no guard. Do not search for a
function called `withdraw` or a modifier called `onlyOwner`.
**What it finds.** The unguarded path whose name looks harmless, and the guard whose name promises more than it
checks.
**Done when.** The detector finds a planted example, and does not report the planted safe version.

**Raised by.** Hexens (`skills/glider-query-writing/references/recipes.md`,
`skills/glider-query-writing/knowledge/linting-rules.md`).

### Judge the severity from impact and likelihood, with the evidence

**What you do.** For each finding write who loses what and how much (impact), and who can cause it, at what cost and
in which state (likelihood). Link each statement to the line of code or the test that shows it.
**What it finds.** Severities that come from how a bug sounds. A chain of evidence with a gap in it is a finding that
is not proven yet.
**Done when.** A second reader comes to the same severity from the written evidence alone. The scale is in
[../method.md](../method.md).

**Raised by.** Pashov (`solidity-auditor/references/judging.md`); Panther (`confidence-gates.md`,
`verification-policy.md`).

### Reproduce a real incident

**What you do.** Take a published attack on a protocol like yours. Fork the chain at the block before it, replay the
attack, and assert the attacker's gain. Then write the same shape against your own contract.
**What it finds.** Whether your contract has the shape. It also teaches the real size and the real cost of the class.
**Done when.** The replay reproduces the published loss, and the version against your contract is a guarantee test
with its control.

**Raised by.** Zealynx Krait (`.claude/skills/krait-poc/references/reproduce-incident.md`).

### Every internal function is called by code that ships

**The property.** Each internal and private function is reached from an entry point of a deployed contract, or stands
in a short list of functions that are kept on purpose, each with its reason.

**How it breaks.** A helper in a library that nothing calls is in no deployed bytecode, so no test of an entry point
runs it. Its text drifts away from what it says: an estimate leaves out a fee, a clamp reverts past its bound. The
next developer trusts it and calls it. The comment that names a function's callers drifts in the same way.

**How to test it.** Find the functions that shipped code does not reach, by following the calls from the production
entry points, and compare the declaration each call points to, not its name. A selector, an overload or a getter with
the same name can satisfy a count of names without using the function under review, and a helper that is called only
by other unused helpers is unused. Assert in a test, or in the release gate, that the resulting list equals the list
of functions kept on purpose. The honest control is an unused function planted in the same scan: the scan must report
it. Test what you keep against an independent reference, and remove the rest.

**Raised by.** No single firm cited.
