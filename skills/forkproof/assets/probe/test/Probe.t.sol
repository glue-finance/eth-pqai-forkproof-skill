// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import {
    ProbeToken,
    ProbeStaking,
    ProbeLockTransient,
    ProbeLockStorage,
    ProbeOriginGate,
    ProbeKeeper,
    ProbePresser
} from "../src/Shapes.sol";

/// @dev The cheatcodes the probe uses, declared here so that the folder needs no library (forge 1.10.1 or newer).
interface VmProbe {
    struct Gas {
        uint64 gasLimit;
        uint64 gasTotalUsed;
        uint64 gasMemoryUsed;
        int64 gasRefunded;
        uint64 gasRemaining;
        int64 gasStateUsed;
    }

    function lastFrameGas() external view returns (Gas memory);
    function isIsolateMode() external view returns (bool);
    function prank(address sender, address origin) external;
    function warp(uint256 time) external;
    function addr(uint256 key) external returns (address);
    function signAndAttachDelegation(address implementation, uint256 key) external;
    function toString(uint256 value) external pure returns (string memory);
}

abstract contract ProbeBase {
    VmProbe internal constant vm = VmProbe(address(uint160(uint256(keccak256("hevm cheat code")))));

    event log(string line);

    address internal constant ALICE = address(0xA11CE);
    address internal constant BOB = address(0xB0B);
    address internal constant CAROL = address(0xCA401);

    ProbeToken internal token;
    ProbeStaking internal staking;

    function setUp() public virtual {
        token = new ProbeToken();
        staking = new ProbeStaking(token);
        // Bob stays in, so that the total never returns to zero; Alice keeps one unit in her wallet, Carol stakes all
        token.mint(BOB, 5e18);
        token.mint(ALICE, 2e18 + 1);
        token.mint(CAROL, 1e18);
        vm.prank(BOB, BOB);
        staking.stakeOne(5e18);
        vm.prank(ALICE, ALICE);
        staking.stakeOne(1e18);
        vm.prank(ALICE, ALICE);
        staking.stakeThree(1e18);
        vm.prank(CAROL, CAROL);
        staking.stakeOne(1e18);
    }

    /// @dev Whether a call's answer is exactly the error `err`, with no arguments.
    function _is(bytes memory answer, bytes4 err) internal pure returns (bool) {
        return answer.length == 4 && bytes4(answer) == err;
    }

    /// @dev One call sent by `sender` as a transaction of its own, and the engine's figures for it, as one line:
    ///      `GAS|<what>|<regular>|<state>|<refund>|<paid>`, where paid = regular + state - refund.
    function _price(string memory what, address sender, address target, bytes memory data) internal {
        require(vm.isIsolateMode(), "price a call in an isolated test: /// forge-config: default.isolate = true");
        vm.prank(sender, sender);
        (bool ok,) = target.call(data);
        require(ok, what);
        VmProbe.Gas memory g = vm.lastFrameGas();
        uint256 regular = g.gasTotalUsed;
        uint256 state = uint256(uint64(g.gasStateUsed));
        uint256 refund = uint256(uint64(g.gasRefunded));
        emit log(
            string.concat(
                "GAS|", what, "|", vm.toString(regular), "|", vm.toString(state), "|", vm.toString(refund), "|",
                vm.toString(regular + state - refund)
            )
        );
    }
}

/// @notice What an exit and a return cost. Each test prices one call, sent as a transaction of its own.
/// forge-config: default.isolate = true
contract ProbeGasTest is ProbeBase {
    /// @notice P1: an exit that clears a record of one word.
    function test_P1_exitOneWord() public {
        _price("exit, one word cleared", ALICE, address(staking), abi.encodeCall(ProbeStaking.exitOne, ()));
    }

    /// @notice P2: an exit that clears a record of three words.
    function test_P2_exitThreeWordsCleared() public {
        _price("exit, three words cleared", ALICE, address(staking), abi.encodeCall(ProbeStaking.exitThreeCleared, ()));
    }

    /// @notice P3: an exit that sets the amount to zero and leaves the two other words.
    function test_P3_exitThreeWordsAmountOnly() public {
        _price("exit, amount zeroed, two words left", ALICE, address(staking), abi.encodeCall(ProbeStaking.exitThreeAmountOnly, ()));
    }

    /// @notice P4: the same exit as P1 for a staker whose wallet holds none of the token: the payment creates a word.
    function test_P4_exitOneWordToAnEmptyWallet() public {
        _price("exit, one word cleared, wallet held none", CAROL, address(staking), abi.encodeCall(ProbeStaking.exitOne, ()));
    }

    /// @notice P5: staking again after the exit that cleared three words.
    function test_P5_stakeAgainAfterThreeWordsCleared() public {
        vm.prank(ALICE, ALICE);
        staking.exitThreeCleared();
        _price("stake again, after three words cleared", ALICE, address(staking), abi.encodeCall(ProbeStaking.stakeThree, (1e18)));
    }

    /// @notice P6: staking again after the exit that zeroed the amount only.
    function test_P6_stakeAgainAfterAmountOnly() public {
        vm.prank(ALICE, ALICE);
        staking.exitThreeAmountOnly();
        _price("stake again, after amount zeroed", ALICE, address(staking), abi.encodeCall(ProbeStaking.stakeThree, (1e18)));
    }

    /// @notice P7: one step under a lock in transient storage, and the same step under a lock in ordinary storage.
    function test_P7_transientLockAndStorageLock() public {
        address t = address(new ProbeLockTransient());
        address s = address(new ProbeLockStorage());
        _price("a step under a transient lock", ALICE, t, abi.encodeCall(ProbeLockTransient.step, ()));
        _price("a step under a storage lock", ALICE, s, abi.encodeCall(ProbeLockStorage.step, ()));
    }
}

/// @notice What the shapes do. Not isolated: the calls of one test share one transaction.
contract ProbeBehaviourTest is ProbeBase {
    ProbeKeeper internal keeper;

    function setUp() public override {
        super.setUp();
        keeper = new ProbeKeeper(token);
        token.mint(address(this), 1_000e18);
        keeper.add(1_000e18);
        vm.warp(10 hours);
    }

    /// @notice P10: two calls in one transaction pass a transient lock that is released at the exit of each call.
    function test_P10_twoCallsInOneTransactionPassTheLock() public {
        vm.prank(ALICE, ALICE);
        staking.exitOne();
        vm.prank(ALICE, ALICE);
        staking.exitThreeCleared();
        require(token.balanceOf(ALICE) == 2e18 + 1, "the second call met a lock the first one left");
    }

    /// @notice P11: an account with a key and delegated code (EIP-7702) passes `tx.origin == msg.sender` and runs a
    ///         loop behind it.
    function test_P11_anAccountWithCodePassesTheOriginGate() public {
        ProbeOriginGate gate = new ProbeOriginGate();
        ProbePresser code = new ProbePresser();
        address account = vm.addr(0xBEEF);
        vm.signAndAttachDelegation(address(code), 0xBEEF);
        vm.prank(account, account);
        ProbePresser(account).farm(gate, 5);
        require(account.code.length != 0, "the account carries no code");
        require(gate.pressed(account) == 5, "the gate stopped the account");
    }

    /// @notice P12: the same gate refuses a keeper that calls through a contract.
    function test_P12_theOriginGateRefusesACallerThroughAContract() public {
        ProbeOriginGate gate = new ProbeOriginGate();
        ProbePresser wallet = new ProbePresser();
        vm.prank(ALICE, ALICE);
        (bool ok, bytes memory answer) = address(wallet).call(abi.encodeCall(ProbePresser.farm, (gate, 1)));
        require(!ok && _is(answer, ProbeOriginGate.NoContracts.selector), "the gate let a contract through");
    }

    /// @notice P13: a contract presses the open step ten times in one transaction and is paid once.
    function test_P13_tenPressesInOneTransactionAreWorthOne() public {
        ProbePresser farmer = new ProbePresser();
        uint256 landed = farmer.pressMany(keeper, 10);
        require(landed == 1, "more than one press landed");
        require(token.balanceOf(address(farmer)) == 1_000e18 * 50 / 10_000, "the bounty is not one share of what moved");
        require(keeper.forStakers() == 1_000e18 - 5e18, "the rest did not reach the stakers");
    }

    /// @notice P14: a press of dust is refused and does not start the wait.
    function test_P14_aPressOfDustDoesNotStartTheWait() public {
        keeper.poke(address(0));
        vm.warp(block.timestamp + 2 hours);
        token.mint(address(this), 1e18);
        keeper.add(1e18);
        uint256 before = keeper.lastPoke();
        (bool ok, bytes memory answer) = address(keeper).call(abi.encodeCall(ProbeKeeper.poke, (address(0))));
        require(!ok && _is(answer, ProbeKeeper.TooSmall.selector), "a press of dust landed");
        require(keeper.lastPoke() == before, "a refused press moved the clock");
    }

    /// @notice P15: the bounty is never paid to the address everybody can act as, nor to the keeper contract itself.
    function test_P15_theSharedCallerIsNoPayee() public {
        bytes4 bad = ProbeKeeper.BadPayee.selector;
        (bool ok, bytes memory answer) = address(keeper).call(abi.encodeCall(ProbeKeeper.poke, (address(0xaa))));
        require(!ok && _is(answer, bad), "the shared caller was paid");
        vm.prank(address(0xaa), address(0xaa));
        (ok, answer) = address(keeper).call(abi.encodeCall(ProbeKeeper.poke, (address(0))));
        require(!ok && _is(answer, bad), "a call made as the shared caller, naming no payee, was paid");
        (ok, answer) = address(keeper).call(abi.encodeCall(ProbeKeeper.poke, (address(keeper))));
        require(!ok && _is(answer, bad), "the keeper contract paid itself");
    }
}
