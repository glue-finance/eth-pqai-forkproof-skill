# 14. Cross-chain and deployed children

**What this file is for:** the design lessons to apply when money or a message crosses to another chain, or the
contract deploys children. Each one says what goes wrong without it and how to check it in your own code. **Open
next:** [../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

12 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- Compute the address that receives money on another chain: never have it typed
- Compare the reads of the two chains before the first transfer
- Refuse at the write everything that this chain can already tell is wrong
- Freeze the creation code and the salts that computed addresses depend on
- Fix the compiler version and drop the metadata when addresses come from bytecode
- Never name a record on another chain by a number that a stranger can take first
- A transport that cannot deliver reverts, and a later refund returns only to where the money came from
- A public router moves only what its caller has just given it
- An address that only holds money has no function of its own
- Give each flow of money its own address
- Use a fresh salt for each child you deploy
- Settings do not travel with the money

## Compute the address that receives money on another chain: never have it typed

**Without it.** Addresses differ from chain to chain. A copied one may belong to nobody there, and the money is gone.

**How to check.** The owner names the contract, the record and the slot on the other chain. The code derives the
address from them at each transfer. No setting holds a raw destination address.

## Compare the reads of the two chains before the first transfer

**Without it.** This chain cannot check the other one. A wrong name gives an address that nobody controls, and what is
sent there is lost.

**How to check.** The interface reads the derived address here and the real one there, on finalised state, and shows
both to the owner before money is sent. The first transfer is refused by the interface when they differ.

## Refuse at the write everything that this chain can already tell is wrong

**Without it.** An empty target, this chain's own contract as the target, or a slot number past the maximum is stored,
and the mistake shows after the money has left.

**How to check.** List the values that are wrong on any chain. Each is refused when the setting is written, not when
the first transfer runs.

## Freeze the creation code and the salts that computed addresses depend on

**Without it.** A later version changes one byte of the child contract. The addresses that older chains compute for it
are then wrong, and deliveries go to places where nothing can be deployed.

**How to check.** A test compares the child's creation code with a stored copy and recomputes known addresses. Any
change of the code, the salt formula or the compiler settings turns it red.

## Fix the compiler version and drop the metadata when addresses come from bytecode

**Without it.** The same source built on another machine gives other bytes, and the computed addresses do not match.

**How to check.** The build settings name one exact version and append no metadata. Build twice, on two machines, and
compare the bytes. Keep the deployment build's own standard JSON, because the bytes can also depend on which files are
compiled together, and an explorer needs that file to verify the source.

## Never name a record on another chain by a number that a stranger can take first

**Without it.** You send money to "vault number 41" of the other chain before it exists. A stranger creates vault 41
and receives everything.

**How to check.** Instructions that cross chains carry an address or a key derived from the creator's own data. In a
test, a stranger creates the next number first and gains nothing.

## A transport that cannot deliver reverts, and a later refund returns only to where the money came from

**Without it.** An adapter that sends the money back instead of reverting makes a failed transfer look like a success.
A refund to an address in the caller's data can be stolen.

**How to check.** Make the transport refuse in the same call: the whole call reverts. Make it fail later: the money
returns to the address that sent it, and to no other.

## A public router moves only what its caller has just given it

**Without it.** A router that holds one delivery in flight is called by a stranger with an order that names the
stranger as the refund address, and hands over the delivery.

**How to check.** Leave a balance in the router, then call it as a stranger who brings nothing. It moves nothing.

## An address that only holds money has no function of its own

**Without it.** Each function of a child contract is one more way to reach the money inside it, on every copy that was
deployed.

**How to check.** The child gives one allowance, to the contract that deployed it, and has no other code. The parent
spends that allowance by its own records only. State which tokens the address can move: any other token sent there
stays there.

## Give each flow of money its own address

**Without it.** Two payments in the same token arrive at one address, and nobody can tell which project or which
setting each belongs to.

**How to check.** Send two payments in the same token to two flows. Processing one moves nothing of the other. An
empty address is refused.

## Use a fresh salt for each child you deploy

**Without it.** A second creation with the same salt meets an address that is taken, and the whole call reverts.

**How to check.** Create twice with the same caller and the same salt: the second is refused and creates nothing. The
interface derives a new salt for each creation.

## Settings do not travel with the money

**Without it.** A project sets its split on one chain and expects it on the other. What arrives there follows the
receiving contract's own settings, or none.

**How to check.** For each amount that crosses, name the contract that decides what it becomes, on the receiving
chain, and test that contract there.
