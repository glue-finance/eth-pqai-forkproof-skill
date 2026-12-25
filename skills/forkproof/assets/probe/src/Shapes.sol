// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

// A PROBE, NOT A PRODUCT. These contracts exist to be measured and tested: each one is the smallest code that has
// the shape in question. Nothing here checks an allowance, a zero amount or a rounding. Do not deploy them.

/// @notice A token with one balance word for each holder, which is what a payment in an ERC-20 writes.
contract ProbeToken {
    /// @notice The balance of each holder.
    mapping(address => uint256) public balanceOf;

    /// @notice Give `amount` to `to`.
    function mint(address to, uint256 amount) external {
        balanceOf[to] += amount;
    }

    /// @notice Move `amount` from the caller to `to`.
    function transfer(address to, uint256 amount) external returns (bool) {
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    /// @notice Move `amount` from `from` to `to`. A probe: no allowance is asked.
    function pull(address from, address to, uint256 amount) external returns (bool) {
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        return true;
    }
}

/// @notice A stake kept in one word or in three, and three ways to leave: what an exit and a return cost.
contract ProbeStaking {
    /// @notice A stake's record of three words.
    struct Stake {
        uint256 amount;
        uint256 rewardMark;
        uint256 since;
    }

    ProbeToken public immutable token;
    uint256 public total;
    mapping(address => uint256) public oneWord;
    mapping(address => Stake) public threeWords;
    uint256 private transient entered;

    error Reentrancy();

    /// @dev A lock in transient storage, released at the exit of the call that set it.
    modifier lock() {
        if (entered != 0) revert Reentrancy();
        entered = 1;
        _;
        entered = 0;
    }

    constructor(ProbeToken token_) {
        token = token_;
    }

    /// @notice Stake `amount`, recorded in one word.
    function stakeOne(uint256 amount) external lock {
        oneWord[msg.sender] += amount;
        total += amount;
        token.pull(msg.sender, address(this), amount);
    }

    /// @notice Stake `amount`, recorded in three words.
    function stakeThree(uint256 amount) external lock {
        threeWords[msg.sender] = Stake(threeWords[msg.sender].amount + amount, total + 1, block.timestamp);
        total += amount;
        token.pull(msg.sender, address(this), amount);
    }

    /// @notice Leave: the one word is cleared.
    function exitOne() external lock {
        uint256 amount = oneWord[msg.sender];
        delete oneWord[msg.sender];
        total -= amount;
        token.transfer(msg.sender, amount);
    }

    /// @notice Leave: all three words are cleared.
    function exitThreeCleared() external lock {
        uint256 amount = threeWords[msg.sender].amount;
        delete threeWords[msg.sender];
        total -= amount;
        token.transfer(msg.sender, amount);
    }

    /// @notice Leave: the amount is set to zero, and the two words nothing reads after an exit stay as written.
    function exitThreeAmountOnly() external lock {
        uint256 amount = threeWords[msg.sender].amount;
        threeWords[msg.sender].amount = 0;
        total -= amount;
        token.transfer(msg.sender, amount);
    }
}

/// @notice One counter behind a lock in transient storage.
contract ProbeLockTransient {
    uint256 private transient entered;
    uint256 public count = 1;

    /// @notice Add one, under the lock.
    function step() external {
        require(entered == 0);
        entered = 1;
        ++count;
        entered = 0;
    }
}

/// @notice The same counter behind a lock in ordinary storage (1 is open, 2 is taken).
contract ProbeLockStorage {
    uint256 private entered = 1;
    uint256 public count = 1;

    /// @notice Add one, under the lock.
    function step() external {
        require(entered == 1);
        entered = 2;
        ++count;
        entered = 1;
    }
}

/// @notice A keeper step guarded by "the caller is the account that signed". The probe shows what the guard lets in.
contract ProbeOriginGate {
    /// @notice How often each caller pressed.
    mapping(address => uint256) public pressed;

    error NoContracts();

    /// @notice Count one press, for a caller that is also the transaction's origin.
    function press() external {
        if (tx.origin != msg.sender) revert NoContracts();
        pressed[msg.sender] += 1;
    }
}

/// @notice A step anyone may press, written so that a second press is worth nothing: the bounty is a share of what
///         the press moves, a press needs a least amount, and the next one waits a shortest time.
contract ProbeKeeper {
    /// @dev EIP-8141's shared caller (`ENTRY_POINT`), an address everybody can act as. The EIP is a Draft: compare
    ///      the address with its final text before a deployment.
    address internal constant FRAME_ENTRY_POINT = address(0xaa);
    uint256 public constant MIN_INTERVAL = 1 hours;
    uint256 public constant MIN_MOVED = 100e18;
    uint256 public constant BOUNTY_BPS = 50;

    ProbeToken public immutable token;
    /// @notice What waits to be shared, what was shared, and when the step last ran.
    uint256 public pending;
    uint256 public forStakers;
    uint256 public lastPoke;

    error BadPayee();
    error TooSoon();
    error TooSmall();

    constructor(ProbeToken token_) {
        token = token_;
    }

    /// @notice Bring `amount` of the token in, to be shared by the next press.
    function add(uint256 amount) external {
        pending += amount;
        token.pull(msg.sender, address(this), amount);
    }

    /// @notice Share what waits, and pay the bounty to `payee` (zero: the caller).
    /// @param  payee Who is paid. The contract itself and the shared caller of frame transactions are refused.
    /// @return bounty What was paid.
    function poke(address payee) external returns (uint256 bounty) {
        address to = payee == address(0) ? msg.sender : payee;
        if (to == address(this) || to == FRAME_ENTRY_POINT) revert BadPayee();
        if (block.timestamp < lastPoke + MIN_INTERVAL) revert TooSoon();
        uint256 moved = pending;
        // a press of dust cannot start the wait
        if (moved < MIN_MOVED) revert TooSmall();
        lastPoke = block.timestamp;
        pending = 0;
        // a share of the value moved, never a fixed amount: gas prices change, and the bounty follows the work's worth
        bounty = moved * BOUNTY_BPS / 10_000;
        forStakers += moved - bounty;
        token.transfer(to, bounty);
    }
}

/// @notice A contract that presses a step several times in one transaction, as a farmer would.
contract ProbePresser {
    /// @notice Press `keeper` `times` times and count the presses that landed.
    function pressMany(ProbeKeeper keeper, uint256 times) external returns (uint256 landed) {
        for (uint256 i; i < times; ++i) {
            try keeper.poke(address(this)) {
                ++landed;
            } catch {}
        }
    }

    /// @notice Press `gate` `times` times. Run as the code of an account that has a key (EIP-7702).
    function farm(ProbeOriginGate gate, uint256 times) external {
        for (uint256 i; i < times; ++i) {
            gate.press();
        }
    }
}
