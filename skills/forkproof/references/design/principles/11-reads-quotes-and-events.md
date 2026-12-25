# 11. Reads, quotes and events

**What this file is for:** the design lessons to apply when you write a view, a quote, an event or the picture of a
position. Each one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

18 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- A preview runs the entry point's own functions
- A preview says what it cannot know
- A question about something that does not exist gets zeros, with a flag where zero can be true
- A preview of a call that would be refused answers zero
- Every answer that another contract needs is one call on your main contract
- Code that only answers reads is proven unable to write
- A fallback that forwards reads adds its own context last and hides no function
- Never price on a read made in the middle of somebody else's call
- Every figure you show already has the fee taken out
- Return values and events carry what happened, never what was asked
- One kind of event for one kind of fact, sent from one place
- Announce a refused payment, then its credit, with the amount that was really credited
- An action done for somebody sends the same events as that person's own action
- Events carry enough to rebuild every list that the contract does not keep
- A limit read before the first use equals the limit that the first use applies
- Show what was stored, not what was sent
- The picture and the attributes of a position show today's figures
- Announce a changed picture with the standard event

## A preview runs the entry point's own functions

**Without it.** A shortcut formula drifts away from the real one. People sign for one amount and receive another, and
a contract that trusts the preview can be drained by the difference.

**How to check.** Put the comparison into the shared test helper that sends each call: read the preview, send the call
in the same second, and assert that the two are equal. A step that the entry point runs first is run first by the
preview too.

## A preview says what it cannot know

**Without it.** What a token's transfer, a hook or an outside router will do is shown as if it were certain.

**How to check.** The documentation of each preview names the outside code it does not run. The exact answer for one
call is that call itself, simulated with the same arguments (`eth_call`).

## A question about something that does not exist gets zeros, with a flag where zero can be true

**Without it.** One dead id breaks a whole page or a batch of reads. Without the flag, "there is none" and "it is
zero" look the same.

**How to check.** Read every view with an unknown id, a closed id and an id of another kind. None reverts. Only a read
that the protocol prices on may revert, and its documentation says so.

## A preview of a call that would be refused answers zero

**Without it.** A figure above zero for a refused call invites people to pay gas for nothing.

**How to check.** For every refusal of the entry point, the late ones included, ask for the preview in that state: too
early, more than the supply, an asset named twice, no destination any more. Each answers zero.

## Every answer that another contract needs is one call on your main contract

**Without it.** Other contracts depend on a helper that can be replaced or that lags behind.

**How to check.** List the reads that an integrator needs to use each entry point safely. Each is answered at the
address it already trusts. A helper contract may group reads for apps, and it adds no figure of its own.

## Code that only answers reads is proven unable to write

**Without it.** A read that can write is an entry point without checks. This matters most for a library that the main
contract runs with DELEGATECALL, because it has the main contract's storage and money in its hands.

**How to check.** Every external function of the read library is `view`. A test walks the built bytecode and finds no
instruction that writes storage, sends value, creates a contract or emits a log. A control with one such instruction
makes the test fail.

## A fallback that forwards reads adds its own context last and hides no function

**Without it.** A caller who appends words of its own to the calldata replaces the addresses that the read library
trusts. A read whose selector equals one of the main contract's functions is never reached.

**How to check.** Send each read with extra bytes at the end: the answer is unchanged. Compare the selectors of the
two interfaces: none is in both, and each read is answered.

## Never price on a read made in the middle of somebody else's call

**Without it.** From inside a payment, a view shows what the running call has written so far. A lending market that
values a share at that moment uses a state that is half updated.

**How to check.** For each outside view your contract prices on, ask whether that protocol can be in the middle of a
call. Take the reading before or after, or confirm that its lock is closed. As the protocol, test each view from
inside each payment.

## Every figure you show already has the fee taken out

**Without it.** People see 100, receive 99.5 and report a bug.

**How to check.** For each view that shows a payment, compare it with the amount that arrives in the wallet. A figure
before fees has a name that says so.

## Return values and events carry what happened, never what was asked

**Without it.** An app that adds up the burned amounts from the events reports a supply that is wrong, and a price for
each token that is wrong too.

**How to check.** With a fee-on-transfer token, compare each event's figure with the measured change of balance or
supply. Where the amount asked is useful too, it has a field of its own.

## One kind of event for one kind of fact, sent from one place

**Without it.** An indexer that follows credits has to read ten different events, and misses the eleventh when it is
added.

**How to check.** For each fact that others track (a payment credited, a position changed), find where it is emitted.
There is one place, and it runs on every path that causes the fact. All events come from one address.

## Announce a refused payment, then its credit, with the amount that was really credited

**Without it.** The transaction shows as a success, the wallet is empty, and the person does not know that the money
waits in a balance.

**How to check.** Refuse a payment in a test and read the logs: one event names the payee, the asset and the refused
amount, and the next one names what was credited. The second amount is smaller for a token that takes a fee. The
interface shows both.

## An action done for somebody sends the same events as that person's own action

**Without it.** A keeper claims for a user, and the user's app shows nothing, because it listens only for the user's
own claim.

**How to check.** Compare the logs of an owner's claim with those of a claim by a third party. The owner's side is the
same, and the third party's fee has one event of its own.

## Events carry enough to rebuild every list that the contract does not keep

**Without it.** Either the contract stores a list of all stakers that no function needs, and each stake pays for it,
or nobody can list them at all.

**How to check.** Rebuild the stakers and their weights from the logs alone in a test, and compare them with the
contract's totals.

## A limit read before the first use equals the limit that the first use applies

**Without it.** The first call registers the token's facts on the way. A minimum that is read before that call is
computed from missing facts, and the first user is refused at the figure the view gave.

**How to check.** For a token that nobody has used yet, read the minimum and send the first call at exactly that
amount: it lands. For a token that would be refused, the view answers "not known".

## Show what was stored, not what was sent

**Without it.** Numbers that the contract rounds or packs are shown as the user typed them, and a schedule on the
screen differs from the one that will run.

**How to check.** After each write, the interface reads the record back and shows that. Test with three equal weights
that do not divide evenly.

## The picture and the attributes of a position show today's figures

**Without it.** A picture that was fixed at creation shows a full lock after it was emptied, and marketplaces sell by
the picture.

**How to check.** Withdraw part of a position and read its metadata again: the amount fell.

## Announce a changed picture with the standard event

**Without it.** Marketplaces keep a copy of the metadata. A position that was emptied this morning is offered this
afternoon with the picture of a full one.

**How to check.** Each call that takes value out of a position or changes its settings emits ERC-4906's
`MetadataUpdate` for that id. A change that affects every token emits `BatchMetadataUpdate`. Say which changes send no
event.
