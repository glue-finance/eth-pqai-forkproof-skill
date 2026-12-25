# 13. Wrappers, NFTs and derived supply

**What this file is for:** the design lessons to apply when you wrap an asset, or divide a reserve by a supply. Each
one says what goes wrong without it and how to check it in your own code. **Open next:**
[../principles.md](../principles.md) for the other groups, and [../../audit/bug-classes.md](../../audit/bug-
classes.md) for the same ground seen from the attacker's side.

10 lessons. A lesson is a default, not a law: when your design departs from one, write the reason in `audit/WHY.md`
together with what the choice leaves open.

**Contents**

- To share out something indivisible, wrap it at a fixed rate
- Divide a reserve by the whole class it belongs to, not only by the wrapped part
- Decide what an asset means that arrives without a deposit
- Decide what happens when an issuer destroys an asset you hold
- Let the last holder leave when only dust is missing
- A shortfall that was forgiven once is remembered and charged to the next deposit
- Assets that are already present at creation are counted once, in the call that creates
- Wrapping and using the units is one call with one approval
- A supply made of two numbers is not read while one of them has moved
- Never share out a reserve by a supply that anybody can raise and lower at no cost

## To share out something indivisible, wrap it at a fixed rate

**Without it.** An NFT cannot be divided, so it cannot be redeemed for a share, staked in parts or paired in a pool.

**How to check.** One item always gives the same number of units, and that number brings an item back. Decide and
state who picks which item, and what happens to an item whose units were burned.

## Divide a reserve by the whole class it belongs to, not only by the wrapped part

**Without it.** The first owner to wrap one item of a hundred and redeem it receives nearly the whole reserve.
Somebody who wraps many items just before your redemption makes yours smaller.

**How to check.** Redeem with 1% of the items wrapped and with 90% wrapped: a holder of one item is paid the same.
Wrapping and unwrapping never change anybody's share.

## Decide what an asset means that arrives without a deposit

**Without it.** An NFT sent straight to the wrapper has no units that stand for it. If the code counts it in one place
and not in another, the first person who notices takes it.

**How to check.** Send an asset with a plain transfer and with the NFT standard's safe transfer. No units are minted,
every view agrees on what the asset now counts as, and the documents warn the sender.

## Decide what happens when an issuer destroys an asset you hold

**Without it.** The collection burns an NFT inside your wrapper. A subtraction that expected it goes below zero, and
every redemption reverts.

**How to check.** Let the collection destroy one held item. The other calls still work, each holder's share is
unchanged, and the documents say who finds no item at the end.

## Let the last holder leave when only dust is missing

**Without it.** Fractions of a unit that trading scattered over old wallets keep the last item inside for ever.

**How to check.** Scatter dust over many addresses, then redeem the last item with a little less than the full price.
It is released under a stated maximum, and only when nothing else is inside.

## A shortfall that was forgiven once is remembered and charged to the next deposit

**Without it.** Somebody takes the last item out a tenth of a unit short, deposits it again for the full amount and
keeps that tenth, as often as it likes.

**How to check.** Repeat the last exit and the next deposit in a loop. The person's balance never grows.

## Assets that are already present at creation are counted once, in the call that creates

**Without it.** A project that wants to start with a whole collection inside sends one transfer for each item through
the deposit function: thousands of calls, or more than one transaction can hold.

**How to check.** Put assets at the computed address, then create. The creator receives units for them once. An asset
that arrives later gives nothing by itself. The two steps are done in one transaction, because the units go to whoever
creates.

## Wrapping and using the units is one call with one approval

**Without it.** The same thing takes four transactions, and a helper contract appears to join them: one more address
that people have to trust with their assets.

**How to check.** The wrapper's own function wraps and then stakes, locks or redeems for its caller, and keeps no unit
afterwards. If a transfer skips the approval for this, it covers only the wrapper's own units, minted in the same
call.

## A supply made of two numbers is not read while one of them has moved

**Without it.** During a deposit the collection's balance already counts the new item, and the wrapper's units are not
minted yet. A price that is read from inside the transfer uses one new number and one old one.

**How to check.** From inside the asset's transfer callback, read the supply and every quote. They equal the value
before the call or after it, never a mix.

## Never share out a reserve by a supply that anybody can raise and lower at no cost

**Without it.** When anyone can mint a token and give it back at the same price (a wrapper of another token, a vault's
share), somebody mints much of it just before your redemption and gives it back just after. You are paid a small part
of your share.

**How to check.** Mint a hundred times the supply, let a victim redeem, and give the units back in one transaction. If
the victim is paid less, refuse such tokens or let the caller name a minimum. If neither is built, say it in the
documents.
