// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {GasMeter, VmEngine, MeterNotIsolated, MeterNotTopLevel} from "../kit/GasMeter.sol";
import {Forwarder} from "../kit/HostileActors.sol";
import {IERC20} from "../../src/Interfaces.sol";
import {Vault} from "../../src/Vault.sol";

/**
 * @title  VaultGas - VG1-VG21: what each entry point costs as a transaction of its own, and the controls of the meter
 * @notice Every figure is the engine's, read by the kit's meter in an isolated test and printed as one line,
 *         `GAS|<id>|<what>|<regular>|<state>|<refund>|<paid>|<accounts met cold>|<slots changed>|<created>|<cleared>`,
 *         with a line `+ <contract> <slot>` after it for each slot created. To print them alone:
 *         `forge test --match-path 'test/gas/*' -vv | grep -E 'GAS|^ *\+'`.
 *         A test here asserts that the call landed, that it fits one transaction, and a relation between figures that
 *         holds whatever the prices are. One test pins figures (`VG20`): the two a document quotes to its readers.
 *         The world is warm: other holders, a harvest whose yield is released in full, credits.
 */
/// forge-config: default.isolate = true
contract VaultGasTest is VaultWorld {
    function setUp() public override {
        super.setUp();
        _deposit(alice, 1_000 * ONE);
        _deposit(bob, 1_000 * ONE);
        _harvest(100 * ONE);
        vm.warp(T0 + 1 hours);
        source.setReady(100 * ONE);
    }

    /// @dev Price one call, print it, and hold it to what every entry point must respect.
    function _price(string memory id, string memory what, address who, address target, bytes memory data)
        internal
        returns (GasMeter.Gauge memory g)
    {
        (g,) = GasMeter.measure(who, target, 0, data);
        emit log_string(GasMeter.line(id, what, g));
        assertTrue(g.ok, _idMsg(id, "the priced call landed"));
        // Under 2^24 is not enough: each inner call keeps 1/64 of its gas. Three quarters of it is
        assertLe(g.regular, GasMeter.SURE_FIT, _idMsg(id, "it lands in one transaction (EIP-7825)"));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE CONTROLS OF THE METER
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VG1: the meter reads 21,000 for a plain transfer of the coin, the whole transaction and nothing else.
    function test_VG1_aPlainTransferReadsItsKnownPrice() public {
        vm.deal(alice, 1 ether);
        (GasMeter.Gauge memory g,) = GasMeter.measure(alice, stranger, 1, "");
        emit log_string(GasMeter.line("VG1", "coin transfer", g));
        assertTrue(g.ok, "VG1: it landed");
        assertEq(g.regular, 21_000, "VG1: the known price");
        assertEq(g.paid, 21_000, "VG1: nothing beside it");
    }

    /// @notice VG2: the meter's figures are those of the same call sent without it, whatever the test touched before.
    function test_VG2_theMeterChangesNoFigure() public {
        bytes memory data = abi.encodeCall(Vault.withdraw, (vault.sharesOf(alice), address(0)));
        // Control: the call sent by the test itself, and the engine's figures of it
        uint256 id = _snap();
        vm.prank(alice);
        (bool ok,) = address(vault).call(data);
        VmEngine.Gas memory sent = VmEngine(address(vm)).lastFrameGas();
        _back(id);
        assertTrue(ok, "VG2: control, the call lands");
        assertGt(sent.gasRefunded, 0, "VG2: control, and earns a refund, so every column is compared");

        // Touch every slot the call reads, then measure: a transaction starts cold all the same
        _books();
        (GasMeter.Gauge memory g,) = GasMeter.measure(alice, address(vault), 0, data);
        assertEq(g.regular, sent.gasTotalUsed, "VG2: regular gas");
        assertEq(int256(g.state), sent.gasStateUsed, "VG2: state gas");
        assertEq(int256(g.refund), sent.gasRefunded, "VG2: refund");
    }

    /// @dev The meter behind an external call.
    function meterInside() external {
        GasMeter.measure(alice, address(vault), 0, abi.encodeCall(Vault.harvest, ()));
    }

    /// @notice VG3: the meter refuses a test that is not isolated and names the line to add.
    /// forge-config: default.isolate = false
    function test_VG3_theMeterRefusesASharedTransaction() public {
        (bool ok, bytes memory answer) = address(this).call(abi.encodeCall(this.meterInside, ()));
        assertFalse(ok, "VG3: nothing is measured");
        assertEq(bytes4(answer), MeterNotIsolated.selector, "VG3: the meter's own refusal");
    }

    /// @notice VG4: the meter refuses to price a call from inside another call.
    function test_VG4_theMeterRefusesAnInnerCall() public {
        (bool ok, bytes memory answer) = address(this).call(abi.encodeCall(this.meterInside, ()));
        assertFalse(ok, "VG4: nothing is measured");
        assertEq(bytes4(answer), MeterNotTopLevel.selector, "VG4: the meter's own refusal");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE LEDGER
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VG5: the first deposit of an empty vault fits one transaction.
    function test_VG5_theFirstDepositOfAVault() public {
        (Vault fresh,) = _vaultOf(token);
        vm.label(address(fresh), "newVault");
        vm.prank(alice);
        token.approve(address(fresh), type(uint256).max);
        _price("VG5", "first deposit of a vault", alice, address(fresh), abi.encodeCall(Vault.deposit, (ONE, alice)));
    }

    /// @notice VG6: a holder's further deposit costs less than the first deposit of a new holder.
    function test_VG6_aFurtherDepositIsCheaperThanAFirst() public {
        bytes memory data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        GasMeter.Gauge memory first = _price("VG6", "deposit, new holder", carol, address(vault), data);
        GasMeter.Gauge memory again = _price("VG6", "deposit, same holder again", carol, address(vault), data);
        assertLt(again.paid, first.paid, "VG6: the holder's record exists by then");
        // EIP-8037: 64 bytes at 1,530 for the one slot a new holder needs, on an engine that charges state gas
        assertTrue(first.state == 97_920 || first.state == 0, "VG6: the state gas of one slot, or no state gas");
        assertEq(again.state, 0, "VG6: no slot, no state gas");
    }

    /// @notice VG7: a cap set by the owner makes a deposit dearer by the reading of the price, and by nothing larger.
    function test_VG7_theCapCostsOneReadingOfTheFeed() public {
        _deposit(carol, ONE);
        bytes memory data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        uint256 id = _snap();
        GasMeter.Gauge memory open = _price("VG7", "deposit, no cap", carol, address(vault), data);
        _back(id);
        _settings(1_000_000_000e8, false, source);
        feed.set(PRICE, T0 + 1 hours);
        GasMeter.Gauge memory capped = _price("VG7", "deposit, with a cap", carol, address(vault), data);
        assertGt(capped.paid, open.paid, "VG7: the feed is read");
        assertEq(capped.state, open.state, "VG7: and no state is written for it");
    }

    /// @notice VG8: a deposit with a signed approval costs less than an approval and a deposit in two transactions.
    function test_VG8_aSignedDepositIsCheaperThanTwoTransactions() public {
        vm.prank(carol);
        token.approve(address(vault), 0);
        uint256 deadline = T0 + 1 days;
        (uint8 v, bytes32 r, bytes32 s) =
            vm.sign(keyOf[carol], token.permitDigest(carol, address(vault), ONE, deadline));
        uint256 id = _snap();
        bytes memory data = abi.encodeCall(Vault.depositWithPermit, (ONE, address(0), deadline, v, r, s));
        GasMeter.Gauge memory signed = _price("VG8", "depositWithPermit, new holder", carol, address(vault), data);
        _back(id);
        data = abi.encodeCall(token.approve, (address(vault), ONE));
        GasMeter.Gauge memory approval = _price("VG8", "approve, by itself", carol, address(token), data);
        data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        GasMeter.Gauge memory plain = _price("VG8", "deposit after it", carol, address(vault), data);
        assertLt(signed.paid, approval.paid + plain.paid, "VG8: one transaction instead of two");
    }

    /// @notice VG9: a withdrawal of a part fits one transaction and creates no state.
    function test_VG9_aPartialWithdrawal() public {
        bytes memory data = abi.encodeCall(Vault.withdraw, (100 * ONE, address(0)));
        GasMeter.Gauge memory g = _price("VG9", "withdraw, a part", alice, address(vault), data);
        assertEq(g.state, 0, "VG9: no state gas on any engine");
    }

    /// @notice VG10: a withdrawal of everything earns a refund for the record it clears.
    function test_VG10_aFullWithdrawalClearsItsRecord() public {
        bytes memory data = abi.encodeCall(Vault.withdraw, (vault.sharesOf(alice), address(0)));
        GasMeter.Gauge memory g = _price("VG10", "withdraw, everything", alice, address(vault), data);
        assertGt(g.refund, 0, "VG10: the holder's shares are cleared");
    }

    /// @notice VG11: a harvest by a presser with no credit yet costs more than one by a presser who has one.
    function test_VG11_aPressersFirstHarvestIsTheDearest() public {
        bytes memory data = abi.encodeCall(Vault.harvest, ());
        uint256 id = _snap();
        GasMeter.Gauge memory first = _price("VG11", "harvest, new presser", carol, address(vault), data);
        _back(id);
        GasMeter.Gauge memory again = _price("VG11", "harvest, presser with a credit", keeper, address(vault), data);
        assertLt(again.paid, first.paid, "VG11: the presser's credit exists by then");
    }

    /// @notice VG12: a harvest's cost does not depend on how many holders the vault has.
    function test_VG12_aHarvestCostsTheSameForAnyNumberOfHolders() public {
        bytes memory data = abi.encodeCall(Vault.harvest, ());
        uint256 id = _snap();
        GasMeter.Gauge memory two = _price("VG12", "harvest, 2 holders", keeper, address(vault), data);
        _back(id);
        for (uint160 i = 1; i <= 50; ++i) {
            vm.prank(alice);
            vault.deposit(ONE, address(uint160(0xA0000) + i));
        }
        GasMeter.Gauge memory many = _price("VG12", "harvest, 52 holders", keeper, address(vault), data);
        // The figures of the sums differ, never the number of slots: a few gas of arithmetic at most
        assertApproxEqAbs(many.paid, two.paid, 300, "VG12: the same work");
    }

    /// @notice VG13: taking a credit fits one transaction.
    function test_VG13_takingACredit() public {
        _price("VG13", "takeCredit, new wallet", treasury, address(vault), abi.encodeCall(Vault.takeCredit, ()));
    }

    /// @notice VG14: each of the owner's entry points fits one transaction.
    function test_VG14_theOwnersEntryPoints() public {
        bytes memory data = abi.encodeCall(Vault.setSettings, (0.2e18, carol, 5e8, true, source));
        _price("VG14", "setSettings, every value", owner, address(vault), data);
        data = abi.encodeCall(Vault.offerOwnership, (carol));
        _price("VG14", "offerOwnership", owner, address(vault), data);
        _price("VG14", "acceptOwnership", carol, address(vault), abi.encodeCall(Vault.acceptOwnership, ()));
        _price("VG14", "renounceOwnership", carol, address(vault), abi.encodeCall(Vault.renounceOwnership, ()));
    }

    /// @notice VG15: a refused call is priced too, and costs its caller less than the call that lands.
    function test_VG15_aRefusedCallCostsLessThanTheOneThatLands() public {
        bytes memory data = abi.encodeCall(Vault.harvest, ());
        GasMeter.Gauge memory lands = _price("VG15", "harvest, on time", keeper, address(vault), data);
        (GasMeter.Gauge memory early,) = GasMeter.measure(keeper, address(vault), 0, data);
        emit log_string(GasMeter.line("VG15", "harvest, refused as too early", early));
        assertFalse(early.ok, "VG15: refused");
        assertLt(early.paid, lands.paid, "VG15: and cheaper");
    }

    /// @notice VG16: while a yield is released a call reads one slot more than after it, and creates no state.
    function test_VG16_theReleaseCostsOneReading() public {
        _harvest(100 * ONE);
        uint256 id = _snap();
        bytes memory data = abi.encodeCall(Vault.withdraw, (100 * ONE, address(0)));
        vm.warp(T0 + 1 hours + RELEASE / 2);
        GasMeter.Gauge memory during = _price("VG16", "withdraw, during a release", alice, address(vault), data);
        _back(id);
        vm.warp(T0 + 1 hours + RELEASE);
        GasMeter.Gauge memory later = _price("VG16", "withdraw, after it", alice, address(vault), data);
        assertGt(during.regular, later.regular, "VG16: the last yield is read");
        assertEq(during.state, 0, "VG16: and nothing is created");
        // One cold reading of the engine that runs, measured on a slot nobody touched
        uint256 cold = _coldReading();
        assertLt(during.regular - later.regular, 2 * cold, "VG16: one reading and its arithmetic, not two readings");
    }

    /// @dev What one more cold slot costs on the engine that runs: a call that reads two, less a call that reads one.
    function _coldReading() internal returns (uint256 gas_) {
        // PUSH1 1 SLOAD POP STOP, and the same after PUSH1 2 SLOAD POP
        (address one, address two) = (address(0xC01D1), address(0xC01D2));
        vm.etch(one, hex"6001545000");
        vm.etch(two, hex"60025450600154" hex"5000");
        (GasMeter.Gauge memory first,) = GasMeter.measure(alice, one, 0, "");
        (GasMeter.Gauge memory both,) = GasMeter.measure(alice, two, 0, "");
        gas_ = both.regular - first.regular;
        assertGt(gas_, 1_000, "VG16: control, a cold reading was measured");
    }

    /// @notice VG17: the price of every entry point is set by its work, never by the floor on its calldata.
    /// @dev    EIP-7976 charges at least 64 gas for each byte of calldata. A call that passes much data and does
    ///         little pays that floor, whatever it does. The floor is measured: the same data sent to an address with
    ///         no code costs no less than its floor, and a call that costs more than that pays for work of its own.
    function test_VG17_noEntryPointPaysTheCalldataFloor() public {
        address[9] memory who = [alice, alice, alice, keeper, treasury, owner, owner, carol, carol];
        bytes32 word = ~bytes32(0);
        bytes[9] memory data = [
            abi.encodeCall(Vault.deposit, (ONE, address(0))),
            abi.encodeCall(Vault.depositWithPermit, (ONE, address(0), type(uint256).max, 28, word, word)),
            abi.encodeCall(Vault.withdraw, (ONE, address(0))),
            abi.encodeCall(Vault.harvest, ()),
            abi.encodeCall(Vault.takeCredit, ()),
            abi.encodeCall(Vault.setSettings, (FEE, treasury, type(uint256).max, false, source)),
            abi.encodeCall(Vault.offerOwnership, (carol)),
            abi.encodeCall(Vault.acceptOwnership, ()),
            abi.encodeCall(Vault.renounceOwnership, ())
        ];
        for (uint256 i; i < data.length; ++i) {
            (GasMeter.Gauge memory idle,) = GasMeter.measure(who[i], stranger, 0, data[i]);
            (GasMeter.Gauge memory g,) = GasMeter.measure(who[i], address(vault), 0, data[i]);
            string memory call_ = string.concat("call ", vm.toString(i));
            assertTrue(g.ok, _idMsg("VG17", string.concat(call_, " landed")));
            // The refund comes off before the floor is applied
            assertGt(g.regular - g.refund, idle.regular, _idMsg("VG17", string.concat(call_, " pays for its work")));
        }
        // Control: with much data and little work the floor is the price, so the two figures are the same
        bytes memory much = new bytes(4_000);
        vm.etch(address(0xC01D1), hex"6001545000");
        (GasMeter.Gauge memory none,) = GasMeter.measure(alice, stranger, 0, much);
        (GasMeter.Gauge memory little,) = GasMeter.measure(alice, address(0xC01D1), 0, much);
        assertEq(little.regular, none.regular, "VG17: control, a call that pays the floor");
    }

    /// @notice VG18: a harvest creates the slot of its yield only when the harvest before it brought nothing.
    function test_VG18_aHarvestAfterAnEmptyOneCreatesASlot() public {
        bytes memory data = abi.encodeCall(Vault.harvest, ());
        uint256 id = _snap();
        GasMeter.Gauge memory after_ = _price("VG18", "harvest, after one with yield", keeper, address(vault), data);
        assertEq(after_.state, 0, "VG18: control, every slot it writes exists");
        _back(id);
        _harvest(0);
        vm.warp(T0 + 2 hours);
        source.setReady(100 * ONE);
        GasMeter.Gauge memory first = _price("VG18", "harvest, after an empty one", keeper, address(vault), data);
        assertGt(first.paid, after_.paid, "VG18: dearer");
        // EIP-8037: 64 bytes at 1,530 for one slot, on an engine that charges state gas
        assertTrue(first.state == 97_920 || first.state == 0, "VG18: by one slot");
    }

    /// @notice VG19: creating the vault fits one transaction, and the state it pays for is its code and two slots.
    function test_VG19_creatingTheVault() public {
        vm.prank(owner);
        Vault made = new Vault(IERC20(address(token)), feed, treasury);
        VmEngine.Gas memory used = VmEngine(address(vm)).lastFrameGas();
        GasMeter.Gauge memory g;
        (g.ok, g.regular, g.state) = (true, used.gasTotalUsed, uint256(int256(used.gasStateUsed)));
        (g.refund, g.paid) = (uint256(int256(used.gasRefunded)), g.regular + g.state);
        emit log_string(GasMeter.line("VG19", "creating the vault", g));

        assertEq(g.refund, 0, "VG19: it earns no refund");
        assertLe(g.regular, GasMeter.SURE_FIT, "VG19: it lands in one transaction (EIP-7825)");
        assertEq(address(made).code.length, address(vault).code.length, "VG19: control, a whole vault was created");
        // EIP-8037: 1,530 for each byte of the runtime, and a slot each for the owner and the treasury. The 120 bytes
        // of the account itself (183,600) are in the engine's figure for a creation inside a call, and forge 1.10.1
        // leaves them out for a creation sent as a transaction. Zero where no state gas is charged
        uint256 state = address(made).code.length * 1_530 + 2 * 97_920;
        bool derived = g.state == state || g.state == state + 183_600;
        assertTrue(derived || g.state == 0, "VG19: the state gas is the derived figure");
    }

    /// @notice VG20: the two figures `audit/FORK-EXPOSURE.md` quotes are the engine's, on the rules it quotes them for.
    /// @dev    The only figures the suite pins, because a reader of that file has no other way to know they are still
    ///         true. The width is under one cold reading of a slot (2,100, EIP-8038): a change of the compiler's output
    ///         passes, and one reading more on either path is red. When it is, measure again and correct the file.
    /// forge-config: default.hardfork = "amsterdam"
    function test_VG20_theFiguresTheExposureFileQuotes() public {
        uint256 width = 2_000;
        uint256 id = _snap();
        // A withdrawal while a yield is released, as in VG16
        _harvest(100 * ONE);
        vm.warp(T0 + 1 hours + RELEASE / 2);
        bytes memory data = abi.encodeCall(Vault.withdraw, (100 * ONE, address(0)));
        (GasMeter.Gauge memory g,) = GasMeter.measure(alice, address(vault), 0, data);
        assertTrue(g.ok, "VG20: control, the withdrawal landed");
        assertApproxEqAbs(g.regular, 92_260, width, "VG20: a withdrawal during a release");
        _back(id);
        // A harvest after one that brought nothing, as in VG18: the largest call of any user
        _harvest(0);
        vm.warp(T0 + 2 hours);
        source.setReady(100 * ONE);
        (g,) = GasMeter.measure(keeper, address(vault), 0, abi.encodeCall(Vault.harvest, ()));
        assertTrue(g.ok, "VG20: control, the harvest landed");
        assertApproxEqAbs(g.regular, 154_083, width, "VG20: a harvest after an empty one");
    }

    /// @dev The contract wallet of VG21.
    Forwarder internal wallet;

    /// @dev One transaction in which the wallet makes `n` deposits, each for a holder of its own.
    function _deposits(uint256 n) internal view returns (GasMeter.Sent memory sent) {
        Forwarder.Step[] memory steps = new Forwarder.Step[](n);
        for (uint256 i; i < n; ++i) {
            address holder = address(uint160(0xA0000 + i));
            steps[i] = Forwarder.Step(address(vault), 0, abi.encodeCall(Vault.deposit, (ONE, holder)));
        }
        sent = GasMeter.Sent(alice, address(wallet), 0, abi.encodeCall(Forwarder.batch, (steps)));
    }

    /// @notice VG21: how many deposits for new holders a contract wallet can put in one transaction.
    function test_VG21_theLongestBatchOfDeposits() public {
        wallet = new Forwarder();
        _fundOne(token, vault, address(wallet));
        (uint256 most, GasMeter.Gauge memory g) = GasMeter.longest(_deposits, 1, 1_500);
        emit log_string(GasMeter.capLine("VG21", "deposit, new holders, in a contract wallet's batch", most, g));
        assertTrue(g.ok, "VG21: it lands");
        assertGt(most, 50, "VG21: a wallet's batch of any ordinary size fits");
        // CONTROL: the edge is one of gas: at this length one item more is above what a transaction may use
        assertLe(g.regular, GasMeter.TX_CAP, "VG21: control, inside the cap");
        assertGt(g.regular + g.regular / most, GasMeter.TX_CAP, "VG21: control, and one more would not be");
    }
}
