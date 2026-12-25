# Access and entry points

**What this file is for:** the bug classes of access: who may call each entry point, how a role changes hands, and
which addresses a caller may name.
**Open next:** [02-semantic-guard-asymmetry.md](02-semantic-guard-asymmetry.md) (the same check on every sibling),
then [../bug-classes.md](../bug-classes.md) (the index of the sweep).

**Applies when:** always. Every contract with a state-changing external or public function has these classes.

**The section's lists.** Trail of Bits (`plugins/entry-point-analyzer`,
`plugins/building-secure-contracts/skills/guidelines-advisor`); Cyfrin (`SOL-Basics-AC-1` to `7`,
`SOL-Basics-Function-7` to `9`, `SOL-Heuristics-9`); Hexens (the `msg.sender` validation recipes of
`skills/glider-query-writing/references/recipes.md`); Pashov
(`solidity-auditor/references/hacking-agents/access-control-agent.md`); QuillShield
(`plugins/behavioral-state-analysis`, its ACTE engine); Panther (`semantic-gap-checks.md`). Repositories and licences
are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

## The classes

### Every state-changing entry point checks its caller, and checks the right subject

**The property.** Each entry point that writes state or moves value either is open to everyone on purpose, or refuses
every caller who does not hold the role or own the record it acts on.

**How it breaks.**
- The guard is missing on one function of the contract.
- The guard reads `tx.origin`. Any contract the user calls can then act as the user, and a transaction format in which
  `tx.origin` is not the signer changes its meaning (the forks reference:
  [../../forks/roadmap.md](../../forks/roadmap.md)).
- The guard checks the party that paid instead of the party that owns: a vault that lets the address that funded a
  position close it, when the position belongs to somebody else.
- The guard checks that the caller owns SOME record, not the record named in the call.

**How to test it.** List every external and public mutating function with its guard (the entry-point map of
[../method.md](../method.md)). For each guarded one, a stranger calls it with otherwise valid arguments: assert the
exact typed error and that no storage of the contract changed. The honest control in the same body: the role holder
makes the same call and it lands. For each open one, write down why it is open and test what a stranger can gain.

**Raised by.** The section's lists.

### A hand-over of a role leaves exactly one holder, who can act

**The property.** After a role is transferred, the old holder has lost every power of the role and the new holder has
all of them. A transfer to an address nobody controls is refused or needs the new holder's acceptance.

**How it breaks.**
- The transfer happens in one step, and a mistyped address holds the role for ever.
- The role's powers are kept in two places (an owner and an operator, a role and an allowance) and the transfer moves
  only one of them.
- Giving a role up is done by transferring it to the zero address, and code elsewhere treats the zero address as "not
  set yet" and lets anyone claim it.

**How to test it.** One test per transfer: transfer the role, then have the OLD holder call every entry point of the
role and assert the typed refusal on each, then have the NEW holder call each and assert it lands. A second test names
the zero address, the contract itself and every contract bound to it as the new holder, and asserts the refusal.

**Raised by.** The section's lists.

### A callback answers only the contract that is meant to call it

**The property.** A function that exists to be called back (a flash loan's callback, an AMM hook, a bridge's message
receiver, an `onERC721Received` that books something) refuses every caller but the one contract that calls it.

**How it breaks.**
- The callback trusts its arguments, and a stranger calls it directly with arguments of its choosing.
- The callback checks the caller but not that ITS OWN contract started the operation: a stranger asks the lender to
  lend, naming the victim contract as the receiver, and the callback spends the victim's balance.
- An internal self-call that carries the caller's identity in memory or in transient storage can be reached from
  outside without the mark that proves the contract itself set it.

**How to test it.** A stranger calls each callback directly: assert the typed refusal. Then make the real host call it
for an operation your contract did not start (a loan opened by a stranger that names your contract as receiver):
assert the refusal and unchanged balances. Control: the operation your contract starts lands through the same
callback.

**Raised by.** The section's lists.

### One-time wiring runs once, and only for the party meant to run it

**The property.** An initialiser, a "bind to the main contract" call or a set-once address can run one time only, and
nobody can run it before the party it is meant for.

**How it breaks.**
- The initialiser of a freshly deployed clone is left for a second transaction, and a stranger calls it first.
- The set-once check reads "is it zero", and a later function sets it back to zero.

**How to test it.** From a stranger, call the wiring function before and after the honest call: before, assert the
typed refusal (or that deployment and wiring happen in one transaction, so there is no "before"); after, assert the
refusal for the stranger and for the honest party too. Control: the honest call lands once and the wired values are
the intended ones. The clone and proxy side is in [12-clones-proxies-storage.md](12-clones-proxies-storage.md).

**Raised by.** The section's lists.

### The system's own contracts are never accepted as a user

**The property.** An address argument that names an owner, a payee, a source of funds or an asset is refused when it
is the contract itself or another contract of the same system.

**How it breaks.**
- A vault accepts its own address as the receiver of shares: the shares belong to a contract that has no function to
  move them, and they stay there for ever.
- A pull names the contract itself as the payer: the contract approves and pays itself, the balance does not change
  and the books credit a deposit.
- The protocol's own receipt token is accepted as collateral of the same protocol, so a loss is counted as backing.

**How to test it.** For every address argument of every entry point, pass the contract itself, each contract bound to
it and the zero address. Assert the documented result for each: a typed refusal, or a named meaning ("zero is the
caller"). Control: an ordinary address lands. The rule must be the same in every contract of the system: see "One list
of refused addresses" in [02-semantic-guard-asymmetry.md](02-semantic-guard-asymmetry.md).

**Raised by.** The section's lists.

### Every entry point of a family carries the family's check

**The property.** When several entry points reach the same state, each one makes the check that protects that state.

**How it breaks.** The check tends to live on the common ones:
- A registry probes an entry only when the entry carries a flag, so an address with no code takes a set-once slot
  through the unflagged path.
- A gate is read by `create` and not by `createBatch`.
- A renounce clears the owner and leaves the operator the owner had named.

**How to test it.** For each trusted address, each gate and each role, list every entry point that can write or use
it, and give each one its own test. A green test on the main entry point proves nothing about its siblings. In each
body the control is the same call with the check satisfied.

**Raised by.** No single firm cited.

### A self-service variant of a routed flow reaches no function that only the router may call

**The property.** When a flow exists twice, once through a router or periphery contract and once called directly by
the user on the core contract, every function the shared code reaches accepts both callers.

**How it breaks.** The direct variant reuses the routed body, and that body calls a function gated to the router's
address. The branch is then dead code: it reverts for everyone who uses the direct variant, and nobody notices because
the tests use the router.

**How to test it.** For each direct variant, list the gated functions its body reaches. Run every shape of the call
(each optional leg armed, each asset kind) through both variants from the same snapshot and assert the same outcome to
the unit. The routed run is the control.

**Raised by.** No single firm cited.
