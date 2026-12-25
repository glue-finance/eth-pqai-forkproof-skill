// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {VaultWorld} from "../VaultWorld.sol";
import {GasMeter, VmEngine, MeterNoEdge, MeterFigureCut} from "../kit/GasMeter.sol";
import {Forwarder} from "../kit/HostileActors.sol";
import {Vault} from "../../src/Vault.sol";

/**
 * @title  Meets - A Contract That Reads Balances, Inside a Call That Reverts or Not
 * @notice Reads the balance of `who` in a call to itself, which reverts when the test says so, and then once more.
 */
contract Meets {
    /// @notice One word it writes in that inner call.
    uint256 public word;

    /// @dev The inner call: a write, a read of a balance, and a revert if asked.
    function inner(address who, bool undo) external returns (uint256 held) {
        word = 7;
        held = who.balance;
        if (undo) revert();
    }

    /// @notice The inner call, then the same balance again.
    function twice(address who, bool undo) external returns (uint256 held) {
        try this.inner(who, undo) returns (uint256 seen) {
            held = seen;
        } catch {}
        held += who.balance;
    }

    /// @notice Work that writes nothing and calls nobody.
    function work() external pure returns (bytes32 h) {
        for (uint256 i; i < 1_000; ++i) h = keccak256(abi.encode(h));
    }

    /// @notice Two inner calls, one after the other, that both revert.
    function apart(address who) external {
        try this.inner(who, true) {} catch {}
        try this.inner(who, true) {} catch {}
    }
}

/**
 * @title  VaultMeter - VK1-VK7: why a call costs what it costs, what a gas limit does to it, and the longest list
 * @notice The controls of what the meter says beside a figure: the counts are worked by hand and held against the
 *         engine's own prices, the recording behind them changes no figure, a transaction's gas limit is taken as a
 *         sender sets it, and the longest list is the one that lands, not the one whose gas is under 2^24.
 */
/// forge-config: default.isolate = true
contract VaultMeterTest is VaultWorld {
    /// @dev A wallet that is a contract, and the calls it makes in one transaction.
    Forwarder internal wallet;

    function setUp() public override {
        super.setUp();
        _deposit(alice, 1_000 * ONE);
        _deposit(bob, 1_000 * ONE);
        _harvest(100 * ONE);
        vm.warp(T0 + 1 hours);
        wallet = new Forwarder();
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE COUNTS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VK1: the recording behind the counts changes no figure: the same calls sent without it cost the same.
    function test_VK1_theRecordingChangesNoFigure() public {
        source.setReady(100 * ONE);
        address[3] memory who = [carol, alice, keeper];
        bytes[3] memory data = [
            abi.encodeCall(Vault.deposit, (ONE, address(0))),
            abi.encodeCall(Vault.withdraw, (vault.sharesOf(alice), address(0))),
            abi.encodeCall(Vault.harvest, ())
        ];
        uint256 id = _snap();
        // CONTROL: the calls the test sends itself, with nothing recorded, all of them before the meter runs once
        VmEngine.Gas[3] memory bare;
        for (uint256 i; i < who.length; ++i) {
            vm.prank(who[i], who[i]);
            (bool ok,) = address(vault).call(data[i]);
            bare[i] = VmEngine(address(vm)).lastFrameGas();
            assertTrue(ok, "VK1: control, the call lands");
            _back(id);
        }
        for (uint256 i; i < who.length; ++i) {
            (GasMeter.Gauge memory g,) = GasMeter.measure(who[i], address(vault), 0, data[i]);
            _back(id);
            assertTrue(g.counted && g.changed != 0, "VK1: control, this one was recorded");
            assertEq(g.regular, bare[i].gasTotalUsed, "VK1: regular gas");
            assertEq(int256(g.state), bare[i].gasStateUsed, "VK1: state gas");
            assertEq(int256(g.refund), bare[i].gasRefunded, "VK1: refund");
        }
    }

    /// @notice VK2: the counts of a first deposit, a further one and a last withdrawal are the ones worked by hand.
    function test_VK2_theCountsAreTheOnesWorkedByHand() public {
        bytes memory data = abi.encodeCall(Vault.deposit, (ONE, address(0)));
        (GasMeter.Gauge memory g,) = GasMeter.measure(carol, address(vault), 0, data);
        // The vault is the target and warm, the token is the one account it calls
        assertEq(g.cold, 1, "VK2: first deposit, accounts met cold");
        // Two balances of the token, the total of the shares and the total of the assets
        assertEq(g.changed, 4, "VK2: first deposit, slots changed");
        assertEq(g.created, 1, "VK2: first deposit, one slot created");
        assertEq(g.cleared, 0, "VK2: first deposit, nothing cleared");
        assertEq(g.fresh.length, 1, "VK2: and it is named");
        assertEq(g.fresh[0].account, address(vault), "VK2: a slot of the vault");
        assertEq(uint256(g.fresh[0].became), vault.sharesOf(carol), "VK2: that holds the shares of the new holder");

        (g,) = GasMeter.measure(carol, address(vault), 0, data);
        assertEq(g.changed, 5, "VK2: a further deposit changes the slot the first one created");
        assertEq(g.created, 0, "VK2: and creates none");

        data = abi.encodeCall(Vault.withdraw, (vault.sharesOf(carol), address(0)));
        (g,) = GasMeter.measure(carol, address(vault), 0, data);
        assertEq(g.changed, 4, "VK2: a last withdrawal, slots changed");
        assertEq(g.cleared, 1, "VK2: and the holder's slot cleared");
    }

    /// @notice VK3: an account first met inside a call that reverted counts twice, as the engine charges it.
    function test_VK3_anAccountMetInARevertedCallIsColdAgain() public {
        Meets m = new Meets();
        address who = address(0xC01D3);
        uint256 id = _snap();
        (GasMeter.Gauge memory kept,) =
            GasMeter.measure(alice, address(m), 0, abi.encodeCall(Meets.twice, (who, false)));
        _back(id);
        (GasMeter.Gauge memory lost,) = GasMeter.measure(alice, address(m), 0, abi.encodeCall(Meets.twice, (who, true)));
        assertEq(kept.cold, 1, "VK3: control, met once when the inner call lands");
        assertEq(lost.cold, 2, "VK3: met twice when it reverts");
        assertEq(kept.created, 1, "VK3: control, the inner write stays");
        assertEq(lost.created, 0, "VK3: and is no change when the call that made it reverts");
        _back(id);
        (GasMeter.Gauge memory apart,) = GasMeter.measure(alice, address(m), 0, abi.encodeCall(Meets.apart, (who)));
        assertEq(apart.cold, 2, "VK3: and once in each of two calls that revert");
        // The engine's own price says the same: a second cold access is dearer than a warm one by 2,000 or more
        (GasMeter.Gauge memory once,) =
            GasMeter.measure(alice, address(m), 0, abi.encodeCall(Meets.twice, (alice, true)));
        assertGt(lost.regular, once.regular + 4_000, "VK3: two cold accesses more than for a warm account");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // A GAS LIMIT
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice VK4: a transaction whose gas limit is exactly what its call used lands, and with one unit less it fails.
    function test_VK4_theGasLimitIsATransactionsAndNotACalls() public {
        // A read that calls nobody and writes nothing keeps no gas back, so what it uses is what it needs
        bytes memory data = abi.encodeCall(vault.sharesOf, (alice));
        (GasMeter.Gauge memory g, bytes memory answer) = GasMeter.measure(alice, address(vault), 0, data);
        assertTrue(g.ok && !g.cut, "VK4: control, it lands with ample gas and the figure is whole");
        (GasMeter.Gauge memory exact, bytes memory same) = GasMeter.measure(alice, address(vault), 0, data, g.regular);
        assertTrue(exact.ok, "VK4: the limit is the gas used: it lands");
        assertEq(same, answer, "VK4: with the same answer");
        (GasMeter.Gauge memory under,) = GasMeter.measure(alice, address(vault), 0, data, g.regular - 1);
        assertFalse(under.ok, "VK4: one unit under it: it runs out");
        // What the engine reports of the call at its limit is cut at the gas the call was given, and the meter says so
        assertTrue(exact.cut, "VK4: a figure taken at the limit is marked");
        assertLt(exact.regular, g.regular, "VK4: because it reads too low");
        (bool shown, bytes memory why) = address(this).call(abi.encodeCall(this.printed, (exact)));
        assertFalse(shown, "VK4: and it cannot be printed as a figure");
        assertEq(bytes4(why), MeterFigureCut.selector, "VK4: the meter's own refusal");
    }

    /// @dev A figure as the ledger prints it, behind an external call, so that a refusal can be caught.
    function printed(GasMeter.Gauge memory g) external view returns (string memory) {
        return GasMeter.line("VK4", "a figure", g);
    }

    /// @notice VK5: a gas limit under the floor on its calldata is a transaction no node accepts: nothing is sent.
    function test_VK5_aLimitUnderTheCalldataFloorSendsNothing() public {
        bytes memory much = new bytes(4_000);
        (GasMeter.Gauge memory g,) = GasMeter.measure(alice, stranger, 0, much);
        (GasMeter.Gauge memory at,) = GasMeter.measure(alice, stranger, 0, much, g.regular);
        assertTrue(at.ok, "VK5: control, at the floor it is sent and lands");
        (GasMeter.Gauge memory under,) = GasMeter.measure(alice, stranger, 0, much, g.regular - 1);
        assertFalse(under.ok, "VK5: one unit under it");
        assertEq(under.regular, 0, "VK5: nothing was sent, so nothing was used");
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // THE LONGEST LIST
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev One transaction that asks for the same work `n` times, sent through four contracts that only pass it on.
    function _nestedWork(uint256 n) internal returns (GasMeter.Sent memory sent) {
        Forwarder.Step[] memory steps = new Forwarder.Step[](n);
        address worker = address(new Meets());
        for (uint256 i; i < n; ++i) steps[i] = Forwarder.Step(worker, 0, abi.encodeCall(Meets.work, ()));
        sent = GasMeter.Sent(alice, address(wallet), 0, abi.encodeCall(Forwarder.batch, (steps)));
        for (uint256 i; i < 4; ++i) {
            sent.data = abi.encodeCall(Forwarder.forward, (sent.target, 0, sent.data));
            sent.target = address(new Forwarder());
        }
    }

    /// @notice VK6: a list whose gas is under 2^24 runs out all the same when its calls are nested.
    function test_VK6_aListUnderTheCapCanStillRunOut() public {
        (uint256 most, GasMeter.Gauge memory g) = GasMeter.longest(_nestedWork, 1, 400);
        assertTrue(g.ok, "VK6: control, the longest list that lands");
        GasMeter.Sent memory t = _nestedWork(most + 1);
        uint256 id = _snap();
        (g,) = GasMeter.measure(t.sender, t.target, 0, t.data);
        assertLt(g.regular, GasMeter.TX_CAP, "VK6: one item more uses less than a transaction may");
        _back(id);
        (GasMeter.Gauge memory full,) = GasMeter.measure(t.sender, t.target, 0, t.data, GasMeter.TX_CAP + g.state);
        assertTrue(g.ok && !full.ok, "VK6: and does not land in one, which ample gas does");
        _back(id);
        t = _nestedWork(most);
        (full,) = GasMeter.measure(t.sender, t.target, 0, t.data, GasMeter.TX_CAP);
        assertTrue(full.ok, "VK6: control, one item fewer lands");
        assertGt(full.regular, GasMeter.SURE_FIT, "VK6: control, above the figure that lands whatever is nested");
    }

    /// @dev The same read whatever the length: a call that lands with any.
    function _anyLength(uint256) internal view returns (GasMeter.Sent memory) {
        return GasMeter.Sent(alice, address(vault), 0, abi.encodeCall(vault.totalShares, ()));
    }

    /// @dev A search of it, behind an external call, so that its refusal can be caught.
    function searched() external returns (uint256 most) {
        (most,) = GasMeter.longest(_anyLength, 1, 2);
    }

    /// @notice VK7: a search whose longest list still lands has found the size of its world, and the meter refuses it.
    function test_VK7_anEdgeThatIsTheWorldsSizeIsRefused() public {
        // Sent by an account with no code, which the meter takes for the runner of the test
        vm.prank(alice);
        (bool ok, bytes memory why) = address(this).call(abi.encodeCall(this.searched, ()));
        assertFalse(ok, "VK7: refused");
        string memory reason = "the longest list lands too: give a longer one, in a larger world";
        assertEq(why, abi.encodeWithSelector(MeterNoEdge.selector, reason), "VK7: and the meter says what is missing");
    }
}
