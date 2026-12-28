# Chance, secrets, votes and auctions

**What this file is for:** the bug classes of a contract whose result depends on luck, on something hidden until later,
on a vote, or on who bids last.

**Open next:** [08-oracles-flash-loans-amm.md](08-oracles-flash-loans-amm.md) for votes counted by a balance somebody
can borrow, [16-external-calls-and-payments.md](16-external-calls-and-payments.md) for paying a bidder back,
[15-centralisation-and-settings.md](15-centralisation-and-settings.md) for what an executed proposal may change, [the
index](../bug-classes.md).

**Applies when:** your contract draws a winner, an item or an order; stores a value that people must not know yet;
executes what holders voted for; or sells to the best bid before an end time.

**The section's lists.** Cyfrin `SOL-AM-FrA-4`, `SOL-AM-MA-2`, `SOL-Heuristics-15`, `SOL-Basics-VI-OVI-2`,
`SOL-Basics-VI-OVI-6`, `SOL-Basics-VI-OVI-14`; Trail of Bits `plugins/building-secure-contracts`; Zealynx Krait
`.claude/skills/krait/detector/heuristics-core.md`, `checklist/frameworks/scan/auction.json`; Pashov Audit Group
`fizz/agents/invariant-discovery/protocol-type-specialist.md`; Hexens
`skills/glider-query-writing/references/techniques.md`; Panther `defi/defi-auction-clm.md`; Auditmos
`skills/audit-auction`. Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above.

### Nothing that must stay unknown is written on the chain or sent to it

**The property.** No right, price or result depends on a value staying secret after it was stored in a contract or
placed in a transaction.

**How it breaks.** A `private` variable holds the answer, the seed or the reserve price. `private` stops other
contracts from reading it, and nobody else: every slot of every contract is public, and so is the data of every
transaction, before it lands too.

**How to test it.** Read the slot of each such variable with `vm.load`, as a stranger can, and play the whole flow with
that knowledge. Assert that the stranger ends no better than anybody else. The control: the same player without the
value.

**Raised by.** The section's lists.

### A random result can be neither known nor steered while people can still enter

**The property.** The value that decides a draw comes into being after the last entry, nobody who can enter chooses
it, and a draw somebody does not like cannot be undone or repeated.

**How it breaks.**
- The draw is made from `block.timestamp`, a recent `blockhash` or `block.prevrandao`. A contract computes the same
  number in the same call and enters only when it wins, and a block's proposer can hold back a block it does not like.
- The player's contract reverts when it loses, so only wins are ever recorded.
- The random value is asked from an outside service, and entries, or a second request, are still accepted before the
  answer arrives.
- `blockhash` of a block older than 256 blocks is zero, so whoever waits long enough knows the result.

**How to test it.** Write the attacker: a contract that computes the draw first and reverts unless it wins. Over 1,000
seeds assert that it wins no more often than an honest player. Then ask for the random value and try, before it
arrives, to enter, to change an entry and to ask again: each is refused. Let the answer never arrive: people take
their money back.

**Only with.** `random`

**Raised by.** The section's lists.

### A choice hidden first and opened later is tied to its author and to all its terms

**The property.** The stored hash covers the author's address, every term and a random salt, and the choice can be
opened only by its author, in the time the rules give.

**How it breaks.**
- The hash covers the choice alone. Somebody copies it, waits for the author to open it, and opens the same one.
- There is no salt and the choices are few (yes or no, a price between 1 and 100): anybody hashes all of them and
  reads the answer.
- Whoever does not open pays nothing, so a player opens only when it is good for them.

**How to test it.** Copy a hash from another address and open it with the author's values: refused. Hash every
possible choice without the salt: none matches. Open early, late and twice: refused. Never open: the documented cost
applies, and the others are not held up.

**Only with.** `reveal`

**Raised by.** The section's lists.

### What was voted for is what runs, once, and nobody can stand in the proposal's way

**The property.** An accepted proposal executes exactly the calls and the data the voters could read, one time, and no
stranger can stop it from being created or executed.

**How it breaks.**
- The lists of targets, values and data have unequal lengths, and the execution runs the short part.
- A proposal's id is the hash of its content. A stranger submits the same content first and cancels it: the real one
  can never be created.
- One call of the proposal fails, the others stay, and the proposal cannot run again.
- A target is an upgradeable contract whose code changes between the vote and the execution.
- The number of votes needed, or the delay, is changed while a vote runs, and the open proposal is judged by the new
  number; or that number counts tokens nobody can vote with, and no proposal can ever pass.

**How to test it.** Assert that a proposal with unequal lists is refused, and that the calls that run equal the
published ones byte for byte. As a stranger, copy a waiting proposal and cancel the copy: the original is still
created, and only its author can cancel it. Change the needed votes during a vote: the open proposal keeps the old
number. Make the third of three calls fail: nothing of the proposal stays. Execute
it twice: refused.

**Only with.** `vote`

**Raised by.** The section's lists.

### Votes are moved, never made or lost

**The property.** The votes of all people add up to the balances that carry them after every transfer, mint, burn and
delegation, one to oneself and one to the zero address included.

**How it breaks.** A delegation to oneself counts twice. A delegation to the zero address removes votes, and the next
transfer subtracts from a number that is already zero and reverts, so the tokens cannot move. A mint gives votes to
somebody who never delegated.

**How to test it.** Run an invariant campaign over delegate, transfer, mint and burn with the zero address and the
actor's own among the targets. After every call the sum of the votes equals the sum of the delegated balances. The
coverage walk shows that each of the odd delegations happened and was followed by a transfer.

**Only with.** `vote`

**Raised by.** The section's lists.

### An auction has a shortest and a longest length, and its last second gives no advantage

**The property.** Others have time to answer every bid, and the auction still ends by a date known when it began.

**How it breaks.**
- A length of zero or of one second is accepted: the seller's own account buys.
- A bid in the last second wins because nobody can answer.
- Each late bid adds ten minutes, with no latest end. The leader bids against itself and holds the item and the
  others' money for as long as it likes.
- The refund of the bidder who was beaten is sent inside the new bid, so a bidder that refuses the refund can never be
  beaten.

**How to test it.** Create auctions of 0 seconds, of 1 second and of 100 years: refused. Bid one second before the
end, 100 times, from one and from two accounts: each bid leaves the stated time to answer, and the end never passes the
stated date. Beat a bidder whose contract refuses every payment: the new bid lands, and the refused refund waits for
its owner.

**Only with.** `auction`

**Raised by.** The section's lists.
