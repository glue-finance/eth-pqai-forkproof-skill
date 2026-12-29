# Mutation record

**What this file is for:** showing that the tests can fail. A bug is planted in a private copy of the project, alone, and
this file says which test turned red. A bug that no test notices names a promise that nothing checks.
**Open next:** [`TESTS-LIST.md`](TESTS-LIST.md) for every test by id, and [`SECURITY.md`](SECURITY.md) section 4 for
the promises those tests hold.

The bugs are listed in [`mutants.json`](mutants.json). `mutate.py --propose` read them off the contracts: a check that is
gone, half of a check, another payee, a write or a step left out, the other rounding, a boundary, an event that says
something else. `mutate.py` ran them on Glamsterdam's rules, with solc 0.8.28 and the settings of `foundry.toml`, and
wrote what stands between the two markers below. Each run stopped at its first red test, so the record names one test for
each bug, not all of them.

## The bugs, and what noticed each one

<!-- mutate.py:start -->
Measured by `scripts/mutate.py` of the `forkproof` skill on 2026-12-25, with forge 1.10.1 and the fuzz seed 0x1, on a copy where 226 tests ran and none was red. A kill is a fact about the code of that day: the script runs a bug again when its file changed.

172 bugs in the list: 2 equivalent, 170 killed.

### Not killed

| Bug | Where | What is planted | Result | Why |
| --- | --- | --- | --- | --- |
| P10 | `Vault._pull` | Vault._pull: `_call(abi.encodeCall(IERC20.transferFrom, (from, address(this), amount)))` uses `msg.sender` in place of `from` | EQUIVALENT | `_pull` has one caller, `deposit`, which hands it `msg.sender`: the two are one address |
| P112 | `Math512.mulDiv` | Math512.mulDiv: `hi == 0` counts as false every time | EQUIVALENT | the branch is a shortcut: with a high half of zero the long way below it gives the same quotient, for more gas (`VM1` runs both ways against the reference) |

### Killed

| Bug | Where | What is planted | Turned red |
| --- | --- | --- | --- |
| P1 | `Vault.deposit` | Vault.deposit: `if (capUsd != 0 && usdOf(totalAssets + arrived) > capUsd) revert BadState()` uses `assets` in place of `arrived` | `VX32` |
| P2 | `Vault.withdraw` | Vault.withdraw: `totalAssets -= assets` uses `shares` in place of `assets` | `VR14` |
| P3 | `Vault.constructor` | Vault.constructor: `_write(0, treasury_, 0, false, IYieldSource(address(0)))` uses `msg.sender` in place of `treasury_` | `VO13` |
| P4 | `Vault.deposit` | Vault.deposit: `sharesOf[receiver] += shares` uses `msg.sender` in place of `receiver` | `VD28` |
| P5 | `Vault.depositWithPermit` | Vault.depositWithPermit: `return deposit(assets, receiver)` uses `msg.sender` in place of `receiver` | `VD28` |
| P6 | `Vault.withdraw` | Vault.withdraw: `_push(receiver, assets)` uses `msg.sender` in place of `receiver` | `VR18` |
| P7 | `Vault.setSettings` | Vault.setSettings: `_write(fee_, treasury_, capUsd_, depositsPaused_, yieldSource_)` uses `msg.sender` in place of `treasury_` | `VG13` |
| P8 | `Vault.offerOwnership` | Vault.offerOwnership: `pendingOwner = next` uses `msg.sender` in place of `next` | `VG14` |
| P9 | `Vault._write` | Vault._write: `treasury = treasury_` uses `msg.sender` in place of `treasury_` | `VG13` |
| P11 | `Vault._push` | Vault._push: `_call(abi.encodeCall(IERC20.transfer, (to, amount)))` uses `msg.sender` in place of `to` | `VR18` |
| P12 | `Vault._credit` | Vault._credit: `uint256 balance = creditOf[payee] + amount` uses `msg.sender` in place of `payee` | `VS10`, `VH3` |
| P13 | `Math512.mulDiv` | Math512.mulDiv: the check `d == 0` is gone | `VM6` |
| P14 | `Math512.mulDivUp` | Math512.mulDivUp: the check `r == type(uint256).max` is gone | `VM7` |
| P15 | `Vault.constructor` | Vault.constructor: the check `address(asset_) == address(0) \|\| address(feed_) == address(0)` is gone | `VO13` |
| P16 | `Vault.onlyOwner` | Vault.onlyOwner: the check `msg.sender != owner` is gone | `VO10` |
| P17 | `Vault.lock` | Vault.lock: the check `held != 0` is gone | `VX17` |
| P18 | `Vault.deposit` | Vault.deposit: the check `depositsPaused` is gone | `VD20` |
| P19 | `Vault.withdraw` | Vault.withdraw: the check `shares == 0 \|\| receiver == address(this)` is gone | `VS14` |
| P20 | `Vault.harvest` | Vault.harvest: the check `address(yieldSource) == address(0)` is gone | `VH9` |
| P21 | `Vault.takeCredit` | Vault.takeCredit: the check `amount == 0` is gone | `VR19`, `VX28` |
| P22 | `Vault.offerOwnership` | Vault.offerOwnership: the check `next == address(this)` is gone | `VO9` |
| P23 | `Vault.acceptOwnership` | Vault.acceptOwnership: the check `msg.sender != pendingOwner` is gone | `VO10` |
| P24 | `Vault.usdOf` | Vault.usdOf: the check `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE` is gone | `VD14` |
| P25 | `Vault._write` | Vault._write: the check `fee_ > MAX_FEE \|\| treasury_ == address(0) \|\| treasury_ == address(this)` is gone | `VO13` |
| P26 | `Vault._pull` | Vault._pull: the check `arrived == 0` is gone | `VD13` |
| P27 | `Vault._call` | Vault._call: the check `address(asset).code.length == 0` is gone | `VX10` |
| P28 | `Vault.constructor` | Vault.constructor: the check `address(asset_) == address(0) \|\| address(feed_) == address(0)` lost `address(asset_) == address(0)` | `VO13` |
| P29 | `Vault.deposit` | Vault.deposit: the check `assets == 0 \|\| receiver == address(this)` lost `assets == 0` | `VD10` |
| P30 | `Vault.withdraw` | Vault.withdraw: the check `shares == 0 \|\| receiver == address(this)` lost `shares == 0` | `VW11` |
| P31 | `Vault.usdOf` | Vault.usdOf: the check `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE` lost `price <= 0` | `VD14` |
| P32 | `Vault._write` | Vault._write: the check `fee_ > MAX_FEE \|\| treasury_ == address(0) \|\| treasury_ == address(this)` lost `fee_ > MAX_FEE` | `VO4` |
| P33 | `Vault._call` | Vault._call: the check `ret.length < 32 \|\| word != 1` lost `ret.length < 32` | `VX29` |
| P34 | `Vault.deposit` | Vault.deposit: `lock` is gone from it | `VX17` |
| P35 | `Vault.withdraw` | Vault.withdraw: `lock` is gone from it | `VX19` |
| P36 | `Vault.harvest` | Vault.harvest: `lock` is gone from it | `VX19` |
| P37 | `Vault.takeCredit` | Vault.takeCredit: `lock` is gone from it | `VX19` |
| P38 | `Vault.setSettings` | Vault.setSettings: `onlyOwner` is gone from it | `VO1` |
| P39 | `Vault.offerOwnership` | Vault.offerOwnership: `onlyOwner` is gone from it | `VO10` |
| P40 | `Vault.renounceOwnership` | Vault.renounceOwnership: `onlyOwner` is gone from it | `VO15` |
| P41 | `Math512.mulDiv` | Math512.mulDiv: `if (hi == 0) return lo / d`: one unit more after the division | `VM1` |
| P44 | `Vault.constructor` | Vault.constructor: `_write(0, treasury_, 0, false, IYieldSource(address(0)))` is skipped | `VG19` |
| P45 | `Vault.withdraw` | Vault.withdraw: `_push(receiver, assets)` is skipped | `VK2` |
| P46 | `Vault.harvest` | Vault.harvest: `yieldSource.harvest()` is skipped | `VD29` |
| P47 | `Vault.takeCredit` | Vault.takeCredit: `_push(msg.sender, amount)` is skipped | `VX14` |
| P48 | `Vault.setSettings` | Vault.setSettings: `_write(fee_, treasury_, capUsd_, depositsPaused_, yieldSource_)` is skipped | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P49 | `Vault._pull` | Vault._pull: `_call(abi.encodeCall(IERC20.transferFrom, (from, address(this), amount)))` is skipped | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P50 | `Vault._push` | Vault._push: `_call(abi.encodeCall(IERC20.transfer, (to, amount)))` is skipped | `VK2` |
| P51 | `Vault.constructor` | Vault.constructor: `owner = msg.sender` is not written | `setUp of VaultBlocksTest`, `setUp of VaultDepositTest`, `setUp of VaultGasTest`, `setUp of VaultHarvestTest` and 8 more |
| P52 | `Vault.deposit` | Vault.deposit: `totalAssets += arrived` is not written | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P53 | `Vault.withdraw` | Vault.withdraw: `sharesOf[msg.sender] -= shares` is not written | `VK2` |
| P54 | `Vault.harvest` | Vault.harvest: `lastHarvest = uint64(block.timestamp)` is not written | `VD29` |
| P55 | `Vault.takeCredit` | Vault.takeCredit: `creditOf[msg.sender] = 0` is not written | `VR19` |
| P56 | `Vault.offerOwnership` | Vault.offerOwnership: `pendingOwner = next` is not written | `VG14` |
| P57 | `Vault.acceptOwnership` | Vault.acceptOwnership: `owner = msg.sender` is not written | `VG14` |
| P58 | `Vault.renounceOwnership` | Vault.renounceOwnership: `owner = address(0)` is not written | `VO10` |
| P59 | `Vault._write` | Vault._write: `fee = fee_` is not written | `VD29` |
| P60 | `Vault._credit` | Vault._credit: `creditOf[payee] = balance` is not written | `VG11` |
| P61 | `Math512.mulDiv` | Math512.mulDiv: `hi == 0` counts as true every time | `VM1` |
| P62 | `Math512.mulDivUp` | Math512.mulDivUp: `mulmod(a, b, d) != 0` counts as true every time | `VM3` |
| P63 | `Vault.deposit` | Vault.deposit: `receiver == address(0)` counts as true every time | `VD28` |
| P64 | `Vault.withdraw` | Vault.withdraw: `receiver == address(0)` counts as true every time | `VX13` |
| P65 | `Vault.previewDeposit` | Vault.previewDeposit: `totalShares == 0` counts as true every time | `VD29` |
| P66 | `Vault.previewWithdraw` | Vault.previewWithdraw: `totalShares == 0` counts as true every time | `VK2` |
| P67 | `Vault._credit` | Vault._credit: `amount == 0` counts as true every time | `VG11` |
| P68 | `Vault._locked` | Vault._locked: `elapsed >= HARVEST_EVERY` counts as true every time | `VD29` |
| P69 | `Vault._call` | Vault._call: `ret.length != 0` counts as true every time | `VX4` |
| P70 | `Math512.mulDiv` | Math512.mulDiv: `d <= hi`: `<=` became `<` | `VM5` |
| P71 | `Vault.constructor` | Vault.constructor: `d < 6 \|\| d > 18`: `<` became `<=` | `setUp of VaultBlocksTest`, `setUp of VaultDepositTest`, `setUp of VaultGasTest`, `setUp of VaultHarvestTest` and 8 more |
| P72 | `Vault.deposit` | Vault.deposit: `capUsd != 0 && usdOf(totalAssets + arrived) > capUsd`: `>` became `>=` | `VD16` |
| P73 | `Vault.withdraw` | Vault.withdraw: `sharesOf[msg.sender] < shares`: `<` became `<=` | `VK1` |
| P74 | `Vault.harvest` | Vault.harvest: `block.timestamp < uint256(lastHarvest) + HARVEST_EVERY`: `<` became `<=` | `VK1` |
| P75 | `Vault.usdOf` | Vault.usdOf: `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE`: `<=` became `<` | `VD14` |
| P76 | `Vault._write` | Vault._write: `fee_ > MAX_FEE \|\| treasury_ == address(0) \|\| treasury_ == address(this)`: `>` became `>=` | `VG14` |
| P77 | `Vault._locked` | Vault._locked: `elapsed >= HARVEST_EVERY`: `>=` became `>` | `VG16` |
| P78 | `Vault._call` | Vault._call: `ret.length < 32 \|\| word != 1`: `<` became `<=` | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P79 | `Vault.constructor` | Vault.constructor: OwnerChanged is not announced | `VS13` |
| P80 | `Vault.deposit` | Vault.deposit: Deposited is not announced | `VD1` |
| P81 | `Vault.withdraw` | Vault.withdraw: Withdrawn is not announced | `VS25` |
| P82 | `Vault.harvest` | Vault.harvest: Harvested is not announced | `VH1` |
| P83 | `Vault.takeCredit` | Vault.takeCredit: CreditTaken is not announced | `VS25` |
| P84 | `Vault.offerOwnership` | Vault.offerOwnership: OwnershipOffered is not announced | `VS13` |
| P85 | `Vault.acceptOwnership` | Vault.acceptOwnership: OwnerChanged is not announced | `VO6` |
| P86 | `Vault.renounceOwnership` | Vault.renounceOwnership: OwnerChanged is not announced | `VO15` |
| P87 | `Vault._write` | Vault._write: SettingsChanged is not announced | `VO3` |
| P88 | `Vault._credit` | Vault._credit: Credited is not announced | `VG20` |
| P89 | `Vault.deposit` | Vault.deposit: `shares = previewDeposit(arrived)` uses `assets` in place of `arrived` | `VX1` |
| P90 | `Vault.withdraw` | Vault.withdraw: `_push(receiver, assets)` uses `shares` in place of `assets` | `VR17` |
| P91 | `Vault._credit` | Vault._credit: `creditOf[payee] = balance` uses `msg.sender` in place of `payee` | `VG13` |
| P92 | `Math512.mulDiv` | Math512.mulDiv: the check `d <= hi` is gone | `VM1` |
| P93 | `Vault.constructor` | Vault.constructor: the check `d < 6 \|\| d > 18` is gone | `VO14` |
| P94 | `Vault.deposit` | Vault.deposit: the check `assets == 0 \|\| receiver == address(this)` is gone | `VD10` |
| P95 | `Vault.withdraw` | Vault.withdraw: the check `sharesOf[msg.sender] < shares` is gone | `VR18` |
| P96 | `Vault.harvest` | Vault.harvest: the check `block.timestamp < uint256(lastHarvest) + HARVEST_EVERY` is gone | `VG15` |
| P97 | `Vault._write` | Vault._write: the check `address(yieldSource_) == address(this)` is gone | `VS12` |
| P98 | `Vault._call` | Vault._call: the check `!ok` is gone | `VR7` |
| P99 | `Vault.constructor` | Vault.constructor: the check `address(asset_) == address(0) \|\| address(feed_) == address(0)` lost `address(feed_) == address(0)` | `VO13` |
| P100 | `Vault.deposit` | Vault.deposit: the check `assets == 0 \|\| receiver == address(this)` lost `receiver == address(this)` | `VD11` |
| P101 | `Vault.withdraw` | Vault.withdraw: the check `shares == 0 \|\| receiver == address(this)` lost `receiver == address(this)` | `VS14` |
| P102 | `Vault.usdOf` | Vault.usdOf: the check `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE` lost `updatedAt > block.timestamp` | `VS6` |
| P103 | `Vault._write` | Vault._write: the check `fee_ > MAX_FEE \|\| treasury_ == address(0) \|\| treasury_ == address(this)` lost `treasury_ == address(0)` | `VO13` |
| P104 | `Vault._call` | Vault._call: the check `ret.length < 32 \|\| word != 1` lost `word != 1` | `VX29` |
| P105 | `Vault.harvest` | Vault.harvest: `_credit(msg.sender, toPresser)` is skipped | `VG11` |
| P106 | `Vault.deposit` | Vault.deposit: `sharesOf[receiver] += shares` is not written | `VK1`, `VD29` |
| P107 | `Vault.withdraw` | Vault.withdraw: `totalShares -= shares` is not written | `VK2` |
| P108 | `Vault.harvest` | Vault.harvest: `lockedYield = gained - feeTaken` is not written | `VD29` |
| P109 | `Vault.acceptOwnership` | Vault.acceptOwnership: `pendingOwner = address(0)` is not written | `VO6` |
| P110 | `Vault.renounceOwnership` | Vault.renounceOwnership: `pendingOwner = address(0)` is not written | `VO10` |
| P111 | `Vault._write` | Vault._write: `treasury = treasury_` is not written | `VG13` |
| P113 | `Math512.mulDivUp` | Math512.mulDivUp: `mulmod(a, b, d) != 0` counts as false every time | `VD29`, `VM3` |
| P114 | `Vault.deposit` | Vault.deposit: `receiver == address(0)` counts as false every time | `VK1`, `VD29` |
| P115 | `Vault.withdraw` | Vault.withdraw: `receiver == address(0)` counts as false every time | `VK2` |
| P116 | `Vault.previewDeposit` | Vault.previewDeposit: `totalShares == 0` counts as false every time | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P117 | `Vault.previewWithdraw` | Vault.previewWithdraw: `totalShares == 0` counts as false every time | `VW6`, `VI1` |
| P118 | `Vault._credit` | Vault._credit: `amount == 0` counts as false every time | `VH22` |
| P119 | `Vault._locked` | Vault._locked: `elapsed >= HARVEST_EVERY` counts as false every time | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest` |
| P120 | `Vault._call` | Vault._call: `ret.length != 0` counts as false every time | `VX29` |
| P121 | `Vault.constructor` | Vault.constructor: `d < 6 \|\| d > 18`: `>` became `>=` | `VO14` |
| P122 | `Vault.usdOf` | Vault.usdOf: `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE`: `>` became `>=` | `VD14` |
| P123 | `Vault.constructor` | Vault.constructor: OwnerChanged says another `owner` | `VS13` |
| P124 | `Vault.deposit` | Vault.deposit: Deposited says another `from` | `VD1` |
| P125 | `Vault.withdraw` | Vault.withdraw: Withdrawn says another `from` | `VS25` |
| P126 | `Vault.harvest` | Vault.harvest: Harvested says another `presser` | `VH1` |
| P127 | `Vault.takeCredit` | Vault.takeCredit: CreditTaken says another `payee` | `VS25` |
| P128 | `Vault.offerOwnership` | Vault.offerOwnership: OwnershipOffered says another `next` | `VS13` |
| P129 | `Vault.acceptOwnership` | Vault.acceptOwnership: OwnerChanged says another `owner` | `VO6` |
| P130 | `Vault.renounceOwnership` | Vault.renounceOwnership: OwnerChanged says another `owner` | `VO15` |
| P131 | `Vault._write` | Vault._write: SettingsChanged says another `fee` | `VO3` |
| P132 | `Vault._credit` | Vault._credit: Credited says another `payee` | `VH1` |
| P133 | `Vault.deposit` | Vault.deposit: `totalAssets += arrived` uses `assets` in place of `arrived` | `VX11` |
| P134 | `Vault.deposit` | Vault.deposit: the check `capUsd != 0 && usdOf(totalAssets + arrived) > capUsd` is gone | `VD14` |
| P135 | `Vault._call` | Vault._call: the check `ret.length < 32 \|\| word != 1` is gone | `VX29` |
| P136 | `Vault.constructor` | Vault.constructor: the check `d < 6 \|\| d > 18` lost `d < 6` | `VO14` |
| P137 | `Vault.deposit` | Vault.deposit: the check `capUsd != 0 && usdOf(totalAssets + arrived) > capUsd` lost `capUsd != 0` | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P138 | `Vault.usdOf` | Vault.usdOf: the check `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE` lost `block.timestamp - updatedAt > MAX_PRICE_AGE` | `VD15` |
| P139 | `Vault._write` | Vault._write: the check `fee_ > MAX_FEE \|\| treasury_ == address(0) \|\| treasury_ == address(this)` lost `treasury_ == address(this)` | `VO13` |
| P140 | `Vault.harvest` | Vault.harvest: `_credit(treasury, feeTaken - toPresser)` is skipped | `VG13` |
| P141 | `Vault.withdraw` | Vault.withdraw: `totalAssets -= assets` is not written | `VK2` |
| P142 | `Vault.harvest` | Vault.harvest: `totalAssets += gained - feeTaken` is not written | `VD29` |
| P143 | `Vault._write` | Vault._write: `capUsd = capUsd_` is not written | `VD14` |
| P144 | `Vault.deposit` | Vault.deposit: `totalShares == 0` counts as true every time | `VK2` |
| P145 | `Vault.usdOf` | Vault.usdOf: `price <= 0 \|\| updatedAt > block.timestamp \|\| block.timestamp - updatedAt > MAX_PRICE_AGE`: `>` became `>=` | `VD15` |
| P146 | `Vault.deposit` | Vault.deposit: Deposited says another `receiver` | `VD1` |
| P147 | `Vault.withdraw` | Vault.withdraw: Withdrawn says another `receiver` | `VW1` |
| P148 | `Vault.harvest` | Vault.harvest: Harvested says another `gained` | `VH1` |
| P149 | `Vault.takeCredit` | Vault.takeCredit: CreditTaken says another `amount` | `VS25` |
| P150 | `Vault._write` | Vault._write: SettingsChanged says another `treasury` | `VO3` |
| P151 | `Vault._credit` | Vault._credit: Credited says another `amount` | `VH1` |
| P152 | `Vault.deposit` | Vault.deposit: the check `shares == 0` is gone | `VD18` |
| P153 | `Vault.constructor` | Vault.constructor: the check `d < 6 \|\| d > 18` lost `d > 18` | `VO14` |
| P154 | `Vault.deposit` | Vault.deposit: the check `capUsd != 0 && usdOf(totalAssets + arrived) > capUsd` lost `usdOf(totalAssets + arrived) > capUsd` | `VD14` |
| P155 | `Vault._write` | Vault._write: `depositsPaused = depositsPaused_` is not written | `VD20` |
| P156 | `Vault.deposit` | Vault.deposit: `totalShares == 0` counts as false every time | `VD29` |
| P157 | `Vault.deposit` | Vault.deposit: Deposited says another `assets` | `VD1` |
| P158 | `Vault.withdraw` | Vault.withdraw: Withdrawn says another `assets` | `VS25` |
| P159 | `Vault.harvest` | Vault.harvest: Harvested says another `feeTaken` | `VH1` |
| P160 | `Vault._write` | Vault._write: SettingsChanged says another `capUsd` | `VG17` |
| P161 | `Vault._credit` | Vault._credit: Credited says another `balance` | `VH1` |
| P162 | `Vault._write` | Vault._write: `yieldSource = yieldSource_` is not written | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VD29` |
| P163 | `Vault.deposit` | Vault.deposit: Deposited says another `shares` | `VD1` |
| P164 | `Vault.withdraw` | Vault.withdraw: Withdrawn says another `shares` | `VS25` |
| P165 | `Vault._write` | Vault._write: SettingsChanged says another `depositsPaused` | `VO3` |
| P166 | `Vault._write` | Vault._write: SettingsChanged says another `yieldSource` | `VO3` |
| P42 | `Math512.mulDivUp` | Math512.mulDivUp: `mulDiv` became `mulDivUp` | `setUp of VaultGasTest`, `setUp of VaultMeterTest`, `setUp of VaultTouchTest`, `VM3` |
| P43 | `Vault.harvest` | Vault.harvest: `mulDivUp` became `mulDiv` | `VD29` |
| P167 | `Vault.previewDeposit` | Vault.previewDeposit: `mulDiv` became `mulDivUp` | `VD29` |
| P168 | `Vault.previewWithdraw` | Vault.previewWithdraw: `mulDiv` became `mulDivUp` | `VH14` |
| P169 | `Vault.usdOf` | Vault.usdOf: `mulDiv` became `mulDivUp` | `VD32` |
| P170 | `Vault._locked` | Vault._locked: `mulDivUp` became `mulDiv` | `VH17` |
| P171 | `Vault.harvest` | Vault.harvest: `mulDiv` became `mulDivUp` | `VH3` |
| P172 | `Vault._locked` | Vault._locked: `mulDiv` became `mulDivUp` | `VD29` |

### Where no bug is planted

Nothing here says whether a test would notice a mistake in these functions. A reviewer begins with them.

- `src/Vault.sol`: `Vault.liveAssets`.
<!-- mutate.py:end -->

## How to read it

- **Killed:** the test named beside the bug is green on the contracts and red on the bug.
- **Survived:** every test stayed green. A test is missing, or the change can be observed by nobody: then its reason is
  written in `mutants.json`, and it is listed as equivalent.
- **Line gone:** the function is still there and the line the bug was planted in is not. It counts as no result until
  somebody writes the bug on the line of today.
- **Where no bug is planted** is the best place for a reviewer to begin.
