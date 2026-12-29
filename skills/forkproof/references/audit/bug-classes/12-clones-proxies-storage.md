# Clones, initialisers, proxies, storage layout and deployment

**What this file is for:** the bug classes of contracts that are deployed by other contracts, initialised after
creation, upgraded, linked to libraries, or wired to each other at deployment.

**Open next:** [15-centralisation-and-settings.md](15-centralisation-and-settings.md) for who may upgrade,
[14-cross-chain.md](14-cross-chain.md) for deploying on several chains,
[17-low-level-assembly-casts.md](17-low-level-assembly-casts.md) for packed words, [the index](../bug-classes.md).

**Applies when:** your system has more than one contract, a proxy, a clone, an `initialize` function, a linked
library, a `delegatecall`, or a contract near the size limit. For one plain contract, read only the last three
classes.

**The section's lists.** OpenZeppelin `skills/upgrade-solidity-contracts/SKILL.md`,
`skills/setup-solidity-contracts/SKILL.md`, `skills/develop-secure-contracts/SKILL.md`; QuillShield
`plugins/proxy-upgrade-safety` (`references/storage-collision-detection.md`); Cyfrin `SOL-Basics-PU-1` to
`SOL-Basics-PU-10`, `SOL-Basics-Initialization-1` to `SOL-Basics-Initialization-3`; Pashov
`x-ray/references/threats.md` (deployment phase). They raise the first seven classes below together. Repositories and
licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

**The design that removes most of this file:** contracts that are not upgradeable, whose dependencies are set in the
constructor and checked there.

## Contents

- [The classes](#the-classes)
  - [An implementation contract cannot be initialised by a stranger](#an-implementation-contract-cannot-be-initialised-by-a-stranger)
  - [An initialiser runs once, and only for the deployer](#an-initialiser-runs-once-and-only-for-the-deployer)
  - [A clone's storage and its library's storage never overlap](#a-clones-storage-and-its-librarys-storage-never-overlap)
  - [An upgrade keeps every stored word where it was](#an-upgrade-keeps-every-stored-word-where-it-was)
  - [`delegatecall` reaches only code the deployment fixed](#delegatecall-reaches-only-code-the-deployment-fixed)
  - [No selector of the proxy hides one of the implementation](#no-selector-of-the-proxy-hides-one-of-the-implementation)
  - [An upgrade does not change what an immutable said](#an-upgrade-does-not-change-what-an-immutable-said)
  - [Every address one piece holds of another is asserted and can be read](#every-address-one-piece-holds-of-another-is-asserted-and-can-be-read)
  - [The published addresses and the published interfaces belong to the same version](#the-published-addresses-and-the-published-interfaces-belong-to-the-same-version)
  - [Changing a library from linked to compiled-in keeps its behaviour](#changing-a-library-from-linked-to-compiled-in-keeps-its-behaviour)
  - [A field packed into a live word changes only its own bits](#a-field-packed-into-a-live-word-changes-only-its-own-bits)
  - [Every contract of the system can be deployed on every target chain](#every-contract-of-the-system-can-be-deployed-on-every-target-chain)
  - [The library code you ship is a released version, pinned and unchanged](#the-library-code-you-ship-is-a-released-version-pinned-and-unchanged)

## The classes

### An implementation contract cannot be initialised by a stranger

**The property.** The contract that proxies and clones point at has no owner to take and no action a stranger can run
on it.

**How it breaks.** The implementation is deployed and left uninitialised. A stranger calls `initialize` on it
directly, becomes its owner, and reaches whatever an owner of the implementation can do, a `delegatecall` or a
destruction of its code included.

**How to test it.** In the test that deploys, call every initialiser on the implementation address: refused. Call
every other mutating entry point on it as a stranger: refused, or without any effect on a proxy.

**Only with.** `proxy`, `clone`, `upgrade`, `initializer`

**Raised by.** The section's lists.

### An initialiser runs once, and only for the deployer

**The property.** Between the creation of an instance and its initialisation nobody can step in, and afterwards nobody
can initialise it again.

**How it breaks.**
- The proxy is created in one transaction and initialised in the next, and a stranger initialises it in between with
  their own owner.
- `initialize` has no guard, or a new version adds a second initialiser that anybody can call.
- A clone sits at an address that can be predicted, and the factory does not notice that somebody else already used
  the salt.

**How to test it.** Assert that creation and initialisation happen in one transaction. Call `initialize` a second time
as the deployer, as the owner and as a stranger: refused each time, with nothing written. Create the same clone twice
with the same salt: the second call returns the existing one or is refused, as documented.

**Raised by.** The section's lists.

### A clone's storage and its library's storage never overlap

**The property.** Every piece of code that runs in one contract's storage writes only its own words.

**How it breaks.** A module or a library that runs through `delegatecall` declares ordinary state variables, which
start at slot 0, where the calling contract keeps its own first variables. Or two modules choose the same constant as
the base of their storage.
**A design that removes it.** One declared layout at a namespaced slot (ERC-7201), shared by the contract and all the
code it runs.

**How to test it.** Print the storage layout of every contract in the group (`forge inspect <Contract>
storage-layout`) and compare them in a test or in the release gate. Write through each module, and assert with
`vm.record` and `vm.accesses` that only its own slots changed.

**Raised by.** The section's lists.

### An upgrade keeps every stored word where it was

**The property.** After an upgrade every value reads as it did before.

**How it breaks.** The new version inserts a variable in the middle, changes a type, changes the order of the parent
contracts, or uses up a reserved gap by the wrong amount. Every later variable then reads somebody else's word.

**How to test it.** Fill a proxy on the old version with real states (open positions, balances, roles), upgrade it,
and compare every view and every balance with the values from before. Then run every exit. Compare the two layouts
mechanically in the release gate.

**Only with.** `upgrade`

**Raised by.** The section's lists.

### `delegatecall` reaches only code the deployment fixed

**The property.** No address that a user or a changeable setting supplies is ever the target of a `delegatecall`.

**How it breaks.** A generic `execute(target, data)`, a plug-in system or a multicall helper runs `delegatecall` into
an address from its arguments. That code writes any storage word and sends any asset of the calling contract.

**How to test it.** List every `delegatecall` of the source with the origin of its target. Each target is an
immutable, a constant or a linked library. For any other, pass a hostile target that writes slot 0 and transfers a
token, and assert the typed refusal.

**Proved by.** `DELEG-1`

**Raised by.** The section's lists.

### No selector of the proxy hides one of the implementation

**The property.** Every function of the implementation can be called through the proxy.

**How it breaks.** The proxy has administrative functions of its own, and one of them has the same 4-byte selector as
a function of the implementation. The call never reaches the implementation, or an ordinary user reaches the
administrative function. The same happens in a contract that answers unknown calls through a `fallback()` that
forwards to a library: a function of the library whose selector equals one of the contract's own is never reached.

**How to test it.** List the selectors of both sides from the build output and assert that the two sets do not
intersect. Call every function of the published interface through the proxy and assert that each one is answered.

**Only with.** `upgrade`, `proxy`

**Raised by.** The section's lists.

### An upgrade does not change what an immutable said

**The property.** Every immutable of the old implementation has the same value in the new one, or its change is the
purpose of the upgrade.

**How it breaks.** An immutable lives in the code of the implementation and not in the storage of the proxy. The new
implementation is deployed with another constructor argument, or without one, and every proxy now reads another token,
oracle or owner.

**How to test it.** In the upgrade test, read every immutable through the proxy before and after, and assert that they
are equal.

**Only with.** `upgrade`

**Raised by.** The section's lists.

### Every address one piece holds of another is asserted and can be read

**The property.** After a deployment, each contract points at the right other contract, and a wrong address stops the
deployment.

**How it breaks.** The pieces are wired by predicted addresses. One dependency is held as a private immutable, so
nobody can read or check it. An address that was predicted wrongly goes live and cannot be repaired. A piece that is
registered later, through an entry point that skips the checks of the deployment script, has the same effect.

**How to test it.** Make a list of every cross-reference that a piece holds, and write next to each one who asserts
it. Run the deployment with each address bent in turn and assert that it is refused. Put each failed deployment inside
a snapshot, because a failed `CREATE` still consumes the deployer's nonce and shifts every address after it. Run the
same checks through every entry point that registers a piece later.

**Raised by.** No single firm cited.

### The published addresses and the published interfaces belong to the same version

**The property.** Every function that the integration kit declares exists on the contract at the address the kit
names.

**How it breaks.** A kit ships addresses and interfaces that age separately. An entry point that changed between the
two versions is called on a contract that does not have it.

**How to test it.** On a fork of each chain the kit names, take every declared selector and look for it in the code of
the live contract and of the libraries it forwards to. Report each one that is missing.

**Answered when.** `deploy`: before that there is no published address to compare.

**Raised by.** No single firm cited.

### Changing a library from linked to compiled-in keeps its behaviour

**The property.** Turning an `external` library (called by `delegatecall`) into `internal` code, or the reverse,
changes nothing a caller can observe, except the changes you listed.

**How it breaks.** `msg.sender`, `address(this)` and storage are the same in both forms. Two things are not. `memory`
structs and arrays become references, which the callee can change and the caller then reads. The ABI decoder, which
refuses an out-of-range enum or a narrow value with dirty bits, is skipped.

**How to test it.** Before the change, write a table with one row per function: its reference-typed parameters, which
of them the body writes, and which of them the caller reads afterwards. Test every row in which both are true. Feed
out-of-range values to the outer entry point and assert that they are still refused.

**Raised by.** No single firm cited.

### A field packed into a live word changes only its own bits

**The property.** Each writer of a packed word changes its own field and leaves every other bit as it was.

**How it breaks.** Moving a field into an existing word saves a new slot and turns every write into a
read-modify-write. One writer uses a wrong mask, or stores a cached copy of the word after another writer changed it.
A second shape: a record that is cleared on exit still answers through a view keyed by its id, or the next record with
that id starts with old bits.

**How to test it.** Fuzz the whole word, call each writer, and assert that only the target bits changed. For cleared
records, read every view by the old id and assert that it answers "does not exist", then open the next record and
assert that it starts from zero.

**Raised by.** No single firm cited.

### Every contract of the system can be deployed on every target chain

**The property.** The creation of each contract fits in one transaction and in one block of the chain it is for.

**How it breaks.** The project checks only the size limit. Where creation is priced per byte of runtime (EIP-8037), a
large runtime needs `(len + 120) * 1,530` gas plus its constructor, inside one transaction and one block, and some
chains have a lower limit than others.

**How to test it.** In the release gate, print for each contract its runtime size and its deploy cost, and compare the
cost with the live limit of each target chain, not only with the size ceiling. The two bills of a creation are
explained in [14-cross-chain.md](14-cross-chain.md), and the gate in [gas-and-size.md](../../testing/gas-and-size.md).

**Raised by.** No single firm cited.

### The library code you ship is a released version, pinned and unchanged

**The property.** Every line of outside code in the bytecode comes from a named release of its library, at an exact
version, and any difference from that release is on a list with its reason and its test.

**How it breaks.**
- A function is pasted out of a library and edited. The library fixes a bug in it a year later, and nobody knows that
  the copy needs the fix.
- The dependency is a branch or a version range, so two people who build the same commit deploy different bytecode.
- The compiler version, or its settings, has a published bug that the pattern in your code triggers.
- The tests run with one compiler profile and the deployment uses another.

**How to test it.** Clone the project into an empty folder, install and build: the lock file does not change, and each
runtime equals the committed one byte for byte. Compare each library's folder with its release tag. Read the list of
known bugs of your compiler version against the features you use (via-IR, transient storage, packed fields), and the
advisories of each library since your version. Run the whole suite with the production settings.

**Raised by.** Trail of Bits `plugins/supply-chain-risk-auditor`; OpenZeppelin; CD Security `audit-prep`; Cyfrin
`SOL-Basics-VI`; Pashov Audit Group.
