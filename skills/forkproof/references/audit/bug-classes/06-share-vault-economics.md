# Share-vault economics

**What this file is for:** the bug classes of assets that many people hold through shares: who gains when somebody
deposits, donates, leaves first or leaves last.
**Open next:** [07-dos-and-griefing.md](07-dos-and-griefing.md), or
[11-staking-and-rewards.md](11-staking-and-rewards.md) when the shares earn a stream of rewards.

**Applies when:** your contract mints shares, units or a wrapped token against assets it holds, or pays a redemption
as a fraction of what it holds (an ERC-4626 vault, a pool of liquidity, a wrapper of an NFT collection, a redeemable
token).

**The section's lists.** Cyfrin (`SOL-AM-DA-1`, `SOL-Defi-General-3`, `4`, `7` and `8`, `SOL-Defi-FlashLoan-2`);
Pashov (`economic-security-agent.md`, `fizz/agents/invariant-discovery/conservation-auditor.md`); Zealynx Krait
(`.claude/skills/krait/detector/modules/erc4626-vault-deep.md`); Panther (DEFI-11 to DEFI-13 in
`defi/defi-staking.md`); QuillShield (`plugins/oracle-flashloan-analysis/references/flash-loan-vectors.md`, vault
share price manipulation). Repositories and licences are in [ATTRIBUTION.md](ATTRIBUTION.md).

**"Raised by" in short.** "The section's lists": the firms above. "This skill": the class was added here, and no
firm's checklist is cited for it. "No single firm cited": the class sits in the area of the lists above, and no firm
is named for this exact shape.

## Shares against assets

### The first depositor cannot take the second one's deposit

**The property.** A deposit into an empty or almost empty vault receives shares worth what was paid in, less at most a
stated rounding, whatever was sent to the vault before it.

**How it breaks.** The attacker deposits one unit and receives one share, then sends a large amount straight to the
vault. One share is now worth that amount. The next user's deposit is smaller, or not a multiple of it, and rounds
down to zero shares or to one. The attacker redeems and takes part of the user's money.
**A design that removes it.** Count assets in a stored number and not in the balance, or give the vault virtual shares
and assets, or lock a first deposit that nobody can redeem.

**How to test it.** From an empty vault: the attacker deposits one unit and donates D, a user deposits V, both redeem.
Sweep D and V over many orders of magnitude and assert that the user's loss is at most the stated rounding and that
the attacker never ends with more than it spent. Control: the user alone.

**Only with.** `shares`, `trade`, `lending`

**Raised by.** The section's lists.

### A donation moves no value between holders beyond their shares

**The property.** Assets sent to the contract without a call either belong to every holder in proportion, or are
counted nowhere. They never help one holder against another, and they never mint shares.

**How it breaks.** A donation just before somebody's withdrawal, or just after the donor's own deposit, changes the
price that a rounding, a cap, a health check or a performance fee reads.

**How to test it.** Snapshot, let a victim redeem (the control), revert, donate and let the victim redeem again.
Assert that the victim receives at least the control's amount and that no other holder's redemption fell. Repeat with
the donation of one unit and of a very large amount, in every asset the contract reads a balance of.

**Raised by.** The section's lists.

### The last holder can leave, and takes what is left

**The property.** The last share redeems everything that remains (less the stated fee), and one unit of supply left
behind never blocks a large holder.

**How it breaks.** Every earlier exit rounded in favour of the vault, so the books show a little more or a little less
than the balance, and the last subtraction underflows. Or a minimum supply rule refuses the exit that would leave
dust.

**How to test it.** Let many users of very different sizes enter, accrue and leave in random order. Assert that the
last one's exit lands, that it receives the remaining assets by independent arithmetic, and that the books end at zero
or at the stated dust. Then leave exactly one unit of supply in a stranger's hands and assert that the large holder
still leaves. Control: a single holder who enters and leaves.

**Raised by.** The section's lists.

### Entering and leaving in one block earns nothing that was already pending

**The property.** A holder who enters just before a gain is booked and leaves just after it takes no part of the gain
that belongs to the time before its entry.

**How it breaks.** The vault books a harvest in one step. A flash loan deposits, triggers the harvest, and redeems in
one transaction with most of the gain.
**A design that removes it.** Stream the gain over time after it is booked, or book it before the deposit is counted.

**How to test it.** With a gain pending, do the whole move in one transaction from a helper contract that borrows the
deposit. Assert that it ends with at most what it began with, and that the holders who were there receive what the
control without it pays them.

**Raised by.** The section's lists.

## Who came first, who came last

### Nothing earned waits for the last one out, or for a newcomer

**The property.** What the members of a shared position earned is booked to them when it is earned. What is left for
the last member out is at most the rounding of the steps, and a new member shares only in what is earned after it
joined.

**How it breaks.**
- "The last one out takes the dust" invites a squatter: a member with one unit waits until everyone else has left and
  takes whatever has piled up. The more there is, the longer it is worth waiting.
- The mirror of it, at the other end: a member joins while earnings wait to be booked (or while a balance waits for a
  later reinvestment), and shares value it was not there for.

**A design that removes it.** Book before anyone joins or leaves, and keep no balance for a later step; or give each
user a position of its own, so that there is nothing to share.

**How to test it.** One snapshot, two runs. In the first, a member of one unit waits to be the last one out. Assert
that it receives its own earnings plus at most the stated dust (one unit per member per booking). In the second, a
member joins in the block of a harvest and assert that it is owed nothing of it. Control: the honest members' payouts
equal those of the run without the squatter.

**Raised by.** This skill.

### A redemption divides by everything that has a claim

**The property.** The number a redemption divides by counts every unit that has a claim on the backing, not only the
units that have shown up so far.

**How it breaks.** A wrapper mints fungible units only for the NFTs people have wrapped, and a redemption divides the
backing by the wrapped units. The backing was meant for the whole collection of a hundred; the first holder to wrap
one NFT redeems all of it. Units wrapped just before somebody else's redemption take the difference.
**How to find it.** Ask three questions: what is the denominator, who can raise or lower it at no cost, and does an
item outside it have a claim in the documents?

**How to test it.** Fund the backing, wrap one item of a hundred, redeem, and assert a hundredth of the backing,
whoever wraps first. Read the denominator from inside the NFT transfer of a wrap too, when the item has moved and its
units do not exist yet, and assert that it is still the whole. Control: every item wrapped.

**Raised by.** No single firm cited.

### A final redemption lets the caller name the least it accepts

**The property.** A burn for a share of a backing is final, so the caller can say "at least this amount, or nothing",
or the documents name the tokens for which the share can be moved by others.

**How it breaks.** The share depends on a supply that other people can change in the same block. With a token anyone
can mint and return at par, a stranger mints around the victim's call: the victim's share is computed on the larger
supply, it is paid less than the quote it read, and its tokens are gone.

**How to test it.** With a token that can be minted and returned at par, read the quote, mint around the victim's
call, return after it, and measure what the victim is paid against the quote. Assert that its minimum protects it (the
call is refused and its tokens are still its own), or that the documents name this kind of token as unfit. Control: no
mint.

**Raised by.** No single firm cited.

### Units nobody can ever spend are left out of the supply once, and only once

**The property.** A share computed on a token's supply leaves out what sits on addresses nobody can spend from,
exactly when the token still counts it.

**How it breaks.** Two opposite mistakes:
- A token lets anybody send units to address zero and keeps them in `totalSupply()`. Every share computed on that
  supply is too small, for ever.
- A token lowers its supply on such a transfer and still shows the balance. Code that subtracts the balance without
  asking takes the same units out twice, and every share is too large.

The same question holds for EVERY address whose balance you subtract, a dead address included: a token whose own
`totalSupply()` already leaves that address out, and still shows its balance, has the units taken out twice.
**What must hold.** The answer is learned from what happened (send one unit, read the supply before and after) and
never from what the token says about itself. A token that refuses the question refuses nothing else. One unit never
stands for the rest. Nothing is subtracted before there is an answer. A refusal is no answer while units already sit
there: it may be a pause.

**How to test it.** Send units to each unspendable address on both kinds of token and assert the share against an
independent count. Repeat with a token that refuses the transfer, with one that burns a tax on it, and with one whose
fee is rounded up and eats the one unit sent. Control: nothing on the unspendable addresses.

**Raised by.** No single firm cited.

### A forgiven rounding is written down and taken back

**The property.** A tolerance that releases an asset to a holder who is short by a few units is counted, and the
shortfall is taken from the next issue.

**How it breaks.** A wrapper releases the last item to a holder who is short by up to N units, so that a lost unit
never locks the item. Those N units stay in circulation, and they still have a price. Repeating the round trip creates
N more each time, and they are redeemed.

**How to test it.** Repeat wrap, redeem dust, unwrap many times and add up what it paid. Assert that the sum is at
most one tolerance, and that the units in circulation match the items held. Control: a round trip with the exact
amount, which pays nothing extra.

**Raised by.** No single firm cited.
