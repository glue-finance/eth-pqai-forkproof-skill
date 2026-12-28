# Tokens as they really are

**What this file is for:** deciding how a contract treats the tokens it did not write: which behaviours it supports,
how it books them, how it reads them, and which hostile token of the test kit proves each answer. **Open next:**
[principles/04-tokens-as-they-really-are.md](principles/04-tokens-as-they-really-are.md) for the 21 lessons in full;
[../audit/bug-classes/03-measured-deltas-and-token-weirdness.md](../audit/bug-classes/03-measured-deltas-and-token-weirdness.md)
for the attacker's side; [../testing/worlds.md](../testing/worlds.md) for how the kit's tokens are aimed at an entry
point.

## Contents

1. A token is a program
2. The behaviours, and what each one breaks
3. The four decisions
4. Pulling: book what arrived
5. Paying: the payee's wallet is not your problem to solve by reverting
6. Reading a token
7. Admission: what you check once
8. The native coin
9. Approvals and permits
10. What to write in the documents
11. The test matrix

## 1. A token is a program

`transfer` is a call into somebody else's code. The standard says what that code should do. Tokens in circulation keep
a part of a transfer, return nothing, return `false` and move nothing, refuse an address, pause, change every balance
without a transfer, call the sender or the receiver in the middle, or are replaced by their issuer next year.

A contract that accepts "any ERC-20" has accepted all of that. So the first design decision is not how to call a
token. It is which behaviours the contract supports, and what it does with the rest.

## 2. The behaviours, and what each one breaks

The kit's token is the name of the contract in `test/kit/HostileTokens.sol` that models the behaviour.

| Behaviour | What breaks when the contract assumes the standard | Kit token |
| --- | --- | --- |
| Keeps a part of every transfer | books say more than the contract holds; the last one out is short | `FeeOnTransferToken` |
| Returns no data | a typed call reverts on decoding; the token cannot be used at all | `NoReturnToken` |
| Returns `false` and moves nothing | the contract books a transfer that did not happen | `FalseReturnToken` |
| Answers with fewer or more than 32 bytes, or with a word that is neither 0 nor 1 | code that reads the answer without checking its length takes bytes of its own memory for it, and can read a refusal as `true` | `OddAnswerToken` |
| Reverts on a transfer, a balance read or a supply read (always, or from one day on), with an error or with no data at all | every path through that call stops, the exit included; a revert with no data is taken for "the token answered nothing" by code that looks at the returned bytes only | `RevertingToken` |
| Changes balances without a transfer (rebases up or down) | booked amounts drift from the real balance in either direction | `RebasingToken` |
| Refuses an address (a blocklist) | one blocked payee stops a payment made to many | `BlocklistToken` |
| Pauses | every path that moves the token stops for as long as the issuer decides | `PausableToken` |
| Calls the sender before and the receiver after a transfer | a second call enters while the first is half written | `HookToken` |
| Takes a signed approval anyone can submit | a copied permit makes the user's own transaction revert | `PermitToken` |
| Unusual decimals (0, 2, 6, 24) | rounding that is dust at 18 decimals is a whole unit at 0; a formula with a fixed scale (`1e18`, `1e8`) is wrong by a power of ten for any other token or feed | `PlainToken` with the decimals set; `HostileFeed.setDecimals` |
| Very large or very small supply | a product overflows; a share rounds to zero | `PlainToken` with the supply set |

`PlainToken` does what the standard says. It is the control of every hostile test: the same test with `PlainToken`
shows what a correct token does, so that a hostile test that passes proves the contract and not a broken test.

## 3. The four decisions

For each behaviour of the table, one of four answers. Write them down (section 10).

1. **Supported:** the contract's promises hold with such a token. A test with the kit token proves each promise.
2. **Contained:** the token's holders bear what the token does, and nobody else loses anything. A test proves the
   containment: with a second, plain asset in the same contract, that asset's holders are paid in full.
3. **Refused at admission:** the contract checks once and does not accept the token (section 7).
4. **Not supported, said so:** the documents name the behaviour, and say what happens if somebody uses such a token
   anyway. This answer is honest only when the damage stays with the people who chose the token.

The rule behind all four: **a bad token harms only the people who chose it.** An app that keeps it has nothing left to
apologise for: that anybody can bring any token is what makes it open.

## 4. Pulling: book what arrived

```solidity
function _pull(IERC20 token, address from, uint256 amount) internal returns (uint256 arrived) {
    uint256 before = token.balanceOf(address(this));
    _call(token, abi.encodeCall(IERC20.transferFrom, (from, address(this), amount)));
    arrived = token.balanceOf(address(this)) - before;
    if (arrived == 0) revert NoFunds();
}
```

- Everything after the pull uses `arrived`: the shares minted, the bucket credited, the event.
- A pull that delivers nothing is a failure, also when the token said it succeeded.
- The two balance reads are strict: a token that does not answer stops the call.
- With a token that calls back (`HookToken`), the measured difference can include what a nested call booked for
  itself. Take the lock before the pull so that no nested entry exists, or subtract what nested calls booked.
- One wrapper (`_call` above) makes every token call: it refuses an address with no code, reverts when the call fails,
  accepts an empty answer, and requires a non-empty answer to be the word 1.

## 5. Paying: the payee's wallet is not your problem to solve by reverting

A payment can be refused by the token (a blocklist, a pause) or by the payee (a contract with no receive function, a
hook that reverts). What the contract does then depends on who chose the payee.

- **The caller pays itself or a recipient it named:** the call may revert. The caller chose, and can choose again.
  Better still, credit the amount as a balance the payee collects later, and let the call land.
- **A payee nobody in the call chose** (a fee receiver, the other members of a shared position, the owner of a position
  that somebody else settles): never push. Credit a balance the payee collects in its own transaction. One refusing
  wallet must not stop a call that pays many people.
- **A withdrawal** pays, or credits what arrived, or reverts with the principal untouched and the same call possible
  again. It never books the principal as paid when it was not.

After a payment, measure when the amount matters: a taxed token delivers less than was sent, and the event and the
return value carry what arrived.

## 6. Reading a token

- **Strict where a value is priced or booked.** A `balanceOf` or `totalSupply` that reverts, has no code behind it, or
  answers fewer than 32 bytes stops the call with `BadAsset`. A default of zero there turns a broken token into a
  wrong price.
- **A default only where the read bounds something and nothing is priced on it:** a view for a user interface, a
  name, a symbol. Give the reader a strict form and a default form, and choose by what the answer is for.
- **Read one word of the answer, whatever its size.** A token can answer megabytes; copying them is paid by your
  caller.
- **`try token.balanceOf()` in a function that changes state** is the pattern to distrust: the caller can make the
  inner call fail (by the gas it sends, among other ways), and so chooses the branch.
- **Metadata** (`name`, `symbol`, `decimals`) can be absent, a `bytes32`, or change. Never use a name as a key.

## 7. Admission: what you check once

When the contract lists an asset, it can ask it questions once, and refuse:

- decimals outside the band the contract's math was tested with;
- a token that does not answer the reads the price needs (`totalSupply`, `balanceOf`);
- the contract's own tokens and sister contracts as assets of the same app;
- the native coin's wrapper where the app treats it specially.

A fact learned from a probe is stored once. Let only that token's own path ask to learn it again, and decide what a
probe that is not answered means: "no" is the safe reading only when the token cannot later turn it into "yes" to its
advantage.

What admission cannot check: what the token will do tomorrow. An upgradeable token passes every check today. That is
why sections 4 to 6 hold for admitted tokens too.

## 8. The native coin

- A function takes exactly the coin it needs (`msg.value == amount`), and every other function takes none.
- Refuse coin that arrives with no call (`receive`), unless a named counterparty sends it.
- Never book from `address(this).balance`: coin can be forced into any address.
- Paying coin runs the payee's code. The rules of section 5 apply; a `.transfer()` with its fixed gas does not solve
  it and breaks when gas prices change.

## 9. Approvals and permits

- Give an outside contract the exact amount of this call, and no standing approval.
- Some tokens refuse to change one non-zero allowance into another: set it to zero first, or use the exact-amount
  pattern, which never leaves a non-zero allowance behind.
- A `permit` is public once it is in the pool of pending transactions: anyone can submit it first. A function that
  calls `permit` and then pulls must work when the allowance is already there. Tolerating the failed `permit` is safe
  only because the pull that follows fails by itself without the allowance.
- An approval is spent only in a call its giver makes: a function that pulls from an address other than its caller
  lets anyone spend that address's approval.

## 10. What to write in the documents

In `audit/SECURITY.md`, a table with one line per behaviour of section 2: the answer (supported, contained, refused,
not supported) and the test that proves it. In `audit/WHY.md`, one entry for each behaviour that is not supported:
what the code does, what would go wrong with such a token, and who bears it.

A user who brings an unusual token finds the answer in those two places before finding it with their funds.

## 11. The test matrix

For every entry point that moves value, one test per kit token, each beside its control with `PlainToken`:

| Kit token | The assertion |
| --- | --- |
| `FeeOnTransferToken` | the books follow what arrived; the last one out is paid in full |
| `NoReturnToken` | every flow works |
| `FalseReturnToken` | the call reverts and nothing is booked |
| `OddAnswerToken` (answers of 1, 31, 33 and 64 bytes; words other than 0 and 1) | the contract accepts or refuses each answer as its documents say, and books nothing on a refusal |
| `RevertingToken` (each function in turn; with an error, with no data, with a short answer) | a strict read stops the call with the typed error; no other asset's holders are affected; an exit that does not need the read still lands |
| `RebasingToken` (up, then down) | nobody is paid more than the contract holds; the documents say who gets or bears the difference |
| `BlocklistToken` (payee blocked) | the caller's own payment reverts or is credited; a payment to many still lands for the others |
| `PausableToken` | paths of other assets are untouched; state is unchanged after the revert |
| `HookToken` with the kit's `ReentrantActor` | every entry point refuses the nested call with `Reentrancy`, and the books are those of one call |
| `PermitToken`, permit submitted first by a stranger | the user's call still lands |
| `PlainToken` at 0, 2 and 6 decimals | rounding favours the contract and never blocks a payment |

`scripts/test_plan.py` lists these lines for each entry point the scan finds moving a token, and the review app shows
which are held.
