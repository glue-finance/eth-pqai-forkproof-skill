# Gas costs

What each flow of the app costs, measured by the engine under Glamsterdam's rules, and the size of each contract. The
tables are generated (`scripts/gas_table.py` of the `forkproof` skill): write around them, never inside them.

## The ledger

Regular gas is what EIP-7825 caps at 16,777,216 a transaction. State gas is what EIP-8037 charges for the state a call
creates. Paid is what the sender pays after the refund. The last four columns say why a call costs what it does: the
accounts it met cold, and the storage slots it changed, created and cleared. The created slots are listed under each row of
`audit/gas/ledger.txt`. A row with empty columns was not sent through the meter (a creation).

<!-- gas-table:start -->
Measured under Glamsterdam's rules with: forge 1.10.1; hardfork `amsterdam`; solc 0.8.28; optimizer true, 200 runs; via_ir false.

| Id | What | Regular gas | State gas | Refund | Paid | Cold accounts | Slots changed | Slots created | Slots cleared |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| VG1 | coin transfer | 21,000 | 0 | 0 | 21,000 | 0 | 0 | 0 | 0 |
| VG5 | first deposit of a vault | 96,144 | 391,680 | 0 | 487,824 | 1 | 1 | 4 | 0 |
| VG6 | deposit, new holder | 96,460 | 97,920 | 0 | 194,380 | 1 | 4 | 1 | 0 |
| VG6 | deposit, same holder again | 96,460 | 0 | 0 | 96,460 | 1 | 5 | 0 | 0 |
| VG7 | deposit, no cap | 96,460 | 0 | 0 | 96,460 | 1 | 5 | 0 | 0 |
| VG7 | deposit, with a cap | 107,434 | 0 | 0 | 107,434 | 2 | 5 | 0 | 0 |
| VG8 | depositWithPermit, new holder | 130,810 | 195,840 | 10,000 | 316,650 | 1 | 4 | 2 | 0 |
| VG8 | approve, by itself | 30,165 | 97,920 | 0 | 128,085 | 0 | 0 | 1 | 0 |
| VG8 | deposit after it | 106,821 | 97,920 | 11,616 | 193,125 | 1 | 4 | 1 | 1 |
| VG9 | withdraw, a part | 89,758 | 0 | 0 | 89,758 | 1 | 5 | 0 | 0 |
| VG10 | withdraw, everything | 89,770 | 0 | 11,616 | 78,154 | 1 | 4 | 0 | 1 |
| VG11 | harvest, new presser | 144,083 | 97,920 | 21,616 | 220,387 | 2 | 5 | 1 | 1 |
| VG11 | harvest, presser with a credit | 144,083 | 0 | 21,616 | 122,467 | 2 | 6 | 0 | 1 |
| VG12 | harvest, 2 holders | 144,083 | 0 | 21,616 | 122,467 | 2 | 6 | 0 | 1 |
| VG12 | harvest, 52 holders | 144,083 | 0 | 21,616 | 122,467 | 2 | 6 | 0 | 1 |
| VG13 | takeCredit, new wallet | 60,828 | 97,920 | 11,616 | 147,132 | 1 | 1 | 1 | 1 |
| VG14 | setSettings, every value | 60,302 | 97,920 | 0 | 158,222 | 0 | 2 | 1 | 0 |
| VG14 | offerOwnership | 31,401 | 97,920 | 0 | 129,321 | 0 | 0 | 1 | 0 |
| VG14 | acceptOwnership | 40,999 | 0 | 8,199 | 32,800 | 0 | 1 | 0 | 1 |
| VG14 | renounceOwnership | 31,010 | 0 | 6,202 | 24,808 | 0 | 0 | 0 | 1 |
| VG15 | harvest, on time | 144,083 | 0 | 21,616 | 122,467 | 2 | 6 | 0 | 1 |
| VG15 | harvest, refused as too early | 19,988 | 0 | 0 | 19,988 | 0 | 0 | 0 | 0 |
| VG16 | withdraw, during a release | 92,260 | 0 | 0 | 92,260 | 1 | 5 | 0 | 0 |
| VG16 | withdraw, after it | 89,758 | 0 | 0 | 89,758 | 1 | 5 | 0 | 0 |
| VG18 | harvest, after one with yield | 144,083 | 0 | 21,616 | 122,467 | 2 | 6 | 0 | 1 |
| VG18 | harvest, after an empty one | 154,083 | 97,920 | 21,616 | 230,387 | 2 | 6 | 1 | 1 |
| VG19 | creating the vault | 509,312 | 9,833,310 | 0 | 10,342,622 | | | | |
<!-- gas-table:end -->

## What fits one transaction

<!-- gas-fits:start -->
The longest list that lands when its transaction carries all the regular gas one may use (EIP-7825: 16,777,216), with
the state gas it needs beside it. With one item more it does not land.

| Id | What | Longest list | Regular gas at that length |
| --- | --- | ---: | ---: |
| VG21 | deposit, new holders, in a contract wallet's batch | 605 | 16,761,587 |
<!-- gas-fits:end -->

## Sizes

<!-- sizes:start -->
Limits: eip-170 (24,576 bytes of runtime, 49,152 of creation code). Deploy state gas is `(bytes + 120) * 1,530`
(EIP-8037, derived from its constants: the code and the new account). The constructor's regular gas and 97,920 state gas for
each storage slot it creates come on top.

| Contract | Runtime (bytes) | Room left | Creation code (bytes) | Deploy state gas |
| --- | ---: | ---: | ---: | ---: |
| `Vault` | 6,299 | 18,277 | 7,487 | 9,821,070 |
| `Math512` | 85 | 24,491 | 135 | 313,650 |
<!-- sizes:end -->
