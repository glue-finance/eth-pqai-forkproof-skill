# Signatures and replay

**What this file is for:** the bug classes of a contract that acts on a signed message: permits, signed orders,
meta-transactions, claims by voucher, attestations of an off-chain service.

**Open next:** rule 9 of [forkproof-rules.md](../../forks/forkproof-rules.md) for what the coming forks change for
`ecrecover` and for accounts, [14-cross-chain.md](14-cross-chain.md) for replay between chains, [the
index](../bug-classes.md).

**Applies when:** your contract calls `ecrecover`, a signature library, `permit`, or `isValidSignature`. If it
authorises by `msg.sender` alone, the whole file is N/A: write that with its reason. Authorising by `msg.sender` is
also the design that removes every class below, so ask first whether the signature is needed.

**The section's lists.** QuillShield `plugins/signature-replay-analysis`; Cyfrin `SOL-Signature-1` to
`SOL-Signature-5`, `SOL-AM-ReplayAttack-1`, `SOL-AM-ReplayAttack-2`; Panther `defi/defi-signatures.md`; Hexens, the
`ecrecover` data-flow recipe (`skills/glider-query-writing/references/navigation.md`). They raise the classes below
together. Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

What a signed message holds, as a checklist for an EIP-712 struct:

| Part | Fields | What goes wrong without it |
| --- | --- | --- |
| Domain | the name and version of the app, `chainId`, `verifyingContract` | the message is valid on another chain or on another contract |
| Who | the account whose permission it is | the recovered address is compared with nothing |
| What | the action, and every value the contract acts on (asset, amount, recipient, fee, route) | whoever submits the message chooses the missing value |
| Once | a nonce, or a digest that is marked as used | the message is executed again |
| Until | a deadline | the message is executed when the signer has forgotten it |

### A signed message is executed once

**The property.** After a message was executed or cancelled, no call executes it again.

**How it breaks.**
- The struct has no nonce, and nothing marks its digest as used.
- The mark is written after an external call, and the message is replayed from inside that call.
- The mark is keyed on the bytes of the signature and not on the digest (see "One message has one accepted form").
- A failed inner action consumes the nonce in one path and not in another.

**How to test it.** Execute a message, then send exactly the same call again: refused with the typed error, nothing
moved. Send it again from inside the token hook of the first execution (`test/kit/HostileTokens.sol`): refused. Cancel
a message and execute it: refused. The honest control is the next nonce of the same signer: it lands.

**Only with.** `signature`

**Raised by.** The section's lists.

### A signed message is valid on one chain and on one contract

**The property.** A message signed for this contract on this chain is refused everywhere else.

**How it breaks.**
- The digest has no `chainId` or no `verifyingContract`, so the message works on every deployment of the app.
- The domain separator is computed once in the constructor. After a split of the chain, both sides accept it.
- An app deployed at the same address on several chains uses record ids that repeat between them, and a message names
  only the id.

**How to test it.** Sign a message, change the chain with `vm.chainId`, submit it: refused. Deploy a second instance
and submit the message there: refused. Assert that the domain separator changes with the chain id.

**Only with.** `signature`

**Raised by.** The section's lists.

### A signed message expires

**The property.** After its deadline a message is refused, and the signer chose the deadline.

**How it breaks.** The struct has no deadline. Or the deadline is an argument that is not part of the signed struct,
so whoever submits the message sets it. A forgotten order then executes a year later at a price nobody would accept.

**How to test it.** Submit at the deadline and one second after it: the first lands and the second is refused, or
whichever side of the boundary your documents state. Submit with a deadline that differs from the signed one: refused.

**Only with.** `signature`

**Raised by.** The section's lists.

### One message has one accepted form

**The property.** Nobody can derive a second valid signature from a first one and use it as something new.

**How it breaks.** For an ECDSA signature `(r, s, v)`, the pair with `n - s` and the other `v` recovers the same
signer. A contract that marks the signature bytes as used accepts the second form as a new message.

**How to test it.** Take a valid signature, compute the other form, submit it before and after the first one was
executed: refused in both cases, or it counts as the same message. Mark digests, not signature bytes, and accept only
the lower half of `s`.

**Only with.** `signature`

**Raised by.** The section's lists.

### A failed recovery is never an account

**The property.** Whatever the recovery returns when it fails is a refusal.

**How it breaks.** `ecrecover` answers the zero address for a malformed signature. The contract compares that with a
stored signer that was never set, which is also the zero address, and the check passes. The same happens when the
answer of the precompile is empty and the code reads the empty answer as a zero.

```solidity
address signer = ecrecover(digest, v, r, s);
if (signer == address(0) || signer != expected) revert Unauthorized();
```

**How to test it.** Submit a random signature, an empty one and one with an invalid `v`, for an account whose signer
is set and for one whose signer was never set: refused each time. For accounts that are contracts, test the ERC-1271
path with a wallet that answers the magic value, another value, a short answer, nothing, and a revert: only the first
is accepted.

**Only with.** `signature`

**Raised by.** The section's lists.

### A signature is judged by the terms that were signed

**The property.** The terms under which a message executes are those the signer saw.

**How it breaks.** The message holds the order and not the fee, the route or the policy version, and the contract
reads those from its live settings at the execution. The owner raises the fee, and every open order pays it.
Decide the opposite case as well: whether a message still executes after its signer lost the permission it was signed
with.

**How to test it.** Sign, change every setting the execution reads, execute. Assert that the outcome is the signed one
or a refusal, never the new terms. Withdraw the signer's role and execute an open message: assert the outcome your
documents state.

**Only with.** `signature`

**Raised by.** The section's lists.
