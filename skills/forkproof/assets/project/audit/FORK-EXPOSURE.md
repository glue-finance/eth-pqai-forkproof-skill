# Fork exposure: where this project stands on Ethereum's coming changes

**What this file is for:** where the project's contracts stand on each of the fifteen fork-proof rules, every place
that goes on after a failed call, and the weak points that a coming fork could reach.
**Open next:** `audit/WHY.md` for the reason of a design choice, `audit/FINDINGS.md` for a defect, and the skill's
`references/forks/forkproof.md` for the rules themselves.

| | |
| --- | --- |
| Last checked | YYYY-MM-DD, by (who) |
| Code | commit (hash), compiler profile (the one that ships) |
| Roadmap snapshot | the "Checked" date of the skill's `references/forks/roadmap.md`: YYYY-MM-DD |
| Target chains | (name: runs the Glamsterdam rules, yes or no; block gas limit, read YYYY-MM-DD) |
| Immutable? | (yes; or upgradeable, by whom; or until the key is given up, when) |

How to use this file:

- It describes the code as it is now. A change of the code changes its row here in the same change; no row tells what
  the code did before.
- Every fact about Ethereum carries its level (scheduled, candidate, research direction, speculation, declined) and
  the date of its source, copied from the skill's `references/forks/` files.
- A row that still says "not answered yet" is open work, not a pass. In section 2 the functions named beside it are the
  ones the scan found when `init.py` made this file. Filled examples are in
  `references/working/filled-documents.md` of the forkproof skill.
- The review app reads the state lines of sections 4 and 5. Each point carries exactly one, in one of these three
  forms, and the reason is one sentence that ends with a full stop:

  ```text
  STATE: FINE (who, YYYY-MM-DD): why.
  STATE: TO CHECK (who, YYYY-MM-DD): what.
  STATE: TO CHECK BEFORE THE DEPLOY (who, YYYY-MM-DD): what.
  ```

  `TO CHECK` is a change that may break the contracts after they are deployed: it holds the expiry date back.
  `TO CHECK BEFORE THE DEPLOY` is something to look at on the day of the deploy (a block gas limit): a contract that
  is already deployed does not stop working because of it, and it sets no date. When unsure, write `TO CHECK`.

## 1. The surfaces that meet the roadmap

One line for each part of the code that touches what a fork can change. A part that is absent is said to be absent,
with the grep that shows it.

- **Entry points:** (how many; which lock they share; whether two of them can run in one transaction)
- **Calls out:** (tokens, other protocols, hooks, payees' wallets; which run code the project does not control)
- **Reads and probes:** (which token reads price or book a value; which facts are learned from a call)
- **Storage:** (one struct per id, or parallel mappings; the slots a hot path creates)
- **Clocks:** (what is measured in time, and its width in bits)
- **Identity and signatures:** (who is authorised, and by what)
- **Deploys:** (each runtime and its size; the children deployed while the contracts run)

## 2. The fifteen rules

One row per rule. "Where this project stands" names functions and says what the code does; "The test that pins it" is
a test id of `audit/TESTS-LIST.md`, or "none" with the reason. "It follows the rule" with no function named is not an
answer.

{{rules}}

## 3. The places that go on after a failed call

One row for every inner call whose failure does not make the transaction revert: every `try`, every low-level call
whose `ok == false` leads somewhere other than a revert, every `try*` helper on a path that moves or prices value. If
there is none, write "None: every inner call's failure reverts the transaction", with the greps that show it.

Read every row as "the caller may choose this branch": the sender picks the gas of its transaction and, in a frame
transaction (EIP-8141, scheduled for Hegotá, spec Draft), the budget for new state. The classes:

- **TOLERATED**: the branch is an outcome the caller could have chosen anyway, stores nothing that later calls trust,
  and leaves the value where a later call can still do the right thing. All three hold.
- **DECIDES FOR GOOD**: one of the three fails. It is a defect until the code changes, or until `audit/WHY.md` says
  why it stays.

A class is not a permission: each row names the `audit/WHY.md` entry that gives its reason.

{{tolerated}}

For each row, three answers in one line each:

1. **Who is refused if the call simply reverted?**
2. **Can the failure last?**
3. **Can the decision be taken before the call?**

## 4. The weak points

Each thing a scheduled or candidate change could make worse, or that rests on a Draft, one bullet each: a short name
in bold, its state line, then the change with its level and date, what would happen to whom, and the test or the
figure that shows it. A weak point that breaks a guarantee of `audit/SECURITY.md` is a finding: it goes to
`audit/FINDINGS.md`, and the bullet here names its id.

*not answered yet: the first weak point, or the sentence that says none was found and who looked.*

## 5. The exposures that are not opcodes

A grep for an instruction does not settle these. Answer each one, also when the answer is that it does not apply.

- **The deploy cost against the block gas limit.** STATE: TO CHECK BEFORE THE DEPLOY (nobody yet, YYYY-MM-DD): read
  each target chain's block gas limit on the day of the deploy. The largest runtime is (name), (len) bytes; its state
  gas is `(len + 120) * 1,530` [derived from EIP-8037, scheduled] = (figure), and its regular gas (figure, measured by
  which engine). The transaction's WHOLE gas limit must fit the state gas the block has left, so the block gas limit
  must be above (figure). The transaction's gas limit is set by hand from a rehearsal, not by a tool that adds a
  percentage to its estimate.
- **A shared caller anyone can act as.** STATE: TO CHECK (nobody yet, YYYY-MM-DD): decide whether the contracts refuse
  `0xaa` as an owner, a payee and a role, or leave it alone, and write the reason in `audit/WHY.md`. A DEFAULT frame
  of a frame transaction (EIP-8141, scheduled for Hegotá, spec Draft) calls as `0xaa`, and everybody can call as that
  address, so whatever it owns is anyone's. An address taken from a Draft is compared with the final text before a
  deploy.
- **Several entry points in one transaction.** STATE: TO CHECK (nobody yet, YYYY-MM-DD): run every ordered pair of
  entry points in one transaction, with a third party's action between them. A batching wallet can do it today and
  frame transactions make it routine. Each transient mark must be right whether transient storage is kept between two
  calls (several calls inside one frame, or a batching wallet) or discarded (the Draft's text, between frames).
- **The children the contracts deploy, and the addresses they predict.** STATE: TO CHECK (nobody yet, YYYY-MM-DD):
  list each child, the call that deploys it, and what stops if it can no longer be deployed. No path an existing user
  depends on (an exit, a claim) deploys anything. A child's creation code whose address is computed for another chain
  is frozen by a test that pins its hash. The one draft that would refuse such deployments is EIP-8488 (research
  direction, no fork).
- **The largest call nobody can split.** STATE: TO CHECK (nobody yet, YYYY-MM-DD): measure the largest regular gas
  among the calls a user must make and cannot make in parts. Ethereum allows a transaction 16,777,216 of it
  (EIP-7825). Say what the figure is after a long silence of the contract, and which call a user can make instead that
  walks nothing.

## 6. When to read this file again

- After any change that adds an inner call, a transient mark, a slot on a hot path, a clock, a role or a child.
- When a refresh of the roadmap changes a level or a date this file cites, and when a fork's scope is drawn. Read then
  also the skill's `references/forks/unsafe-if-adopted.md`: proposals on no fork that would change what an immutable
  contract relies on.
- On the day of a deploy: section 5's first two points, against the chain itself and against the EIPs' texts of that
  day.
