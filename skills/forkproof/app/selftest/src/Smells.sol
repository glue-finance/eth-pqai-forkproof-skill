// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// THIS FILE IS WRONG ON PURPOSE. It is the fixture of the review app's self-test: each function does one thing a
// check of the app looks for, and `scripts/selftest.py` fails when a check stops firing on it. Never copy from it.

interface IToken {
    function transfer(address to, uint256 amount) external;
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function approve(address spender, uint256 amount) external returns (bool);
    function balanceOf(address who) external view returns (uint256);
    function permit(address owner, address spender, uint256 value, uint256 deadline, uint8 v, bytes32 r, bytes32 s) external;
}

interface IWallet {
    function isValidSignature(bytes32 hash, bytes calldata signature) external view returns (bytes4);
}

interface IHook {
    function poke() external;
}

interface IFeed {
    function latestRoundData() external view returns (uint80, int256, uint256, uint256, uint80);
}

interface IPool {
    function getReserves() external view returns (uint112, uint112, uint32);
}

contract Child {
    uint256 public x;
}

contract Smells {
    address public owner;
    address public guardian = address(0xBEEF);
    address public keeper;
    IToken public token;
    IHook public hook;
    IFeed public feed;
    IPool public pool;
    bool public locked;
    uint256 public total;
    uint256 public mark;
    address[] public payees;
    mapping(address => uint256) public owed;

    struct Slip {
        uint256 amount;
        uint256 at;
    }

    mapping(address => Slip) internal slips;

    // GAS-1: reads the gas left
    function readsGas() external view returns (uint256) {
        return gasleft();
    }

    // GAS-2: caps a child call's gas
    function capsGas(address to) external {
        (bool ok,) = to.call{gas: 50_000}("");
        require(ok);
    }

    // GAS-3: the 2,300 stipend
    function stipend(address payable to) external {
        to.transfer(1);
    }

    // GAS-4: gas in assembly, other than "all of it" to a call
    function yulGas() external view returns (uint256 g) {
        assembly {
            g := gas()
        }
    }

    // CALL-1: goes on after a failed call. CALL-3: writes in the catch branch
    function tolerates() external {
        try hook.poke() {} catch {
            mark = 1;
        }
    }

    // CALL-2: a low-level call whose result nobody tests
    function ignoresResult(address to) external {
        to.call("");
    }

    // CALL-4: a default for a token read that prices something
    function defaultRead() external returns (uint256 b) {
        try token.balanceOf(address(this)) returns (uint256 v) {
            b = v;
        } catch {
            b = 0;
        }
        total = b;
    }

    // ID-1: tx.origin decides who may act
    function byOrigin() external {
        require(tx.origin == owner);
        mark = 2;
    }

    // ID-2: "has no code" read as "is a person"
    function onlyPeople() external {
        require(msg.sender.code.length == 0);
        mark = 3;
    }

    // SIG-1: ecrecover, and a contract wallet's signature
    function recovers(bytes32 h, uint8 v, bytes32 r, bytes32 s) external pure returns (address) {
        return ecrecover(h, v, r, s);
    }

    function asksWallet(address w, bytes32 h, bytes calldata sig) external view returns (bool) {
        return IWallet(w).isValidSignature(h, sig) == 0x1626ba7e;
    }

    // SIG-2: a permit whose failure reverts the call
    function permits(uint256 amount, uint256 deadline, uint8 v, bytes32 r, bytes32 s) external {
        token.permit(msg.sender, address(this), amount, deadline, v, r, s);
    }

    // TIME-1: a duration counted in blocks. TIME-2: a narrowed timestamp. TIME-3: block hash as a random number
    function inBlocks() external view returns (bool) {
        return block.number > mark + 7200;
    }

    function narrowTime() external view returns (uint32) {
        return uint32(block.timestamp);
    }

    function lottery() external view returns (uint256) {
        return uint256(blockhash(block.number - 1)) ^ block.prevrandao;
    }

    // BAL-1: books from the contract's own native balance
    function ownBalance() external view returns (uint256) {
        return address(this).balance;
    }

    // STORE-1: transient storage. STORE-2: a lock in ordinary storage
    function transientMark() external {
        assembly {
            tstore(0, 1)
        }
    }

    function storageLock() external {
        locked = true;
        mark = 4;
        locked = false;
    }

    // DEPLOY-1: deploys a contract at run time
    function deploys() external returns (address) {
        return address(new Child());
    }

    // PRE-1: calls a precompile by its address
    function precompile(bytes calldata data) external view returns (bytes memory out) {
        (, out) = address(0x05).staticcall(data);
    }

    // SD-1
    function destroys() external {
        selfdestruct(payable(msg.sender));
    }

    // DELEG-1: a delegatecall to an address that is not fixed
    function delegates(address lib, bytes calldata data) external {
        (bool ok,) = lib.delegatecall(data);
        require(ok);
    }

    // TOK-1: the answer of an approve is thrown away
    function pays(address to, uint256 amount) external {
        token.approve(to, amount);
        token.transfer(to, amount);
    }

    // TOK-2: a pull that is not measured. TOK-4: the token's answer is decoded as a bool
    function pulls(uint256 amount) external {
        require(token.transferFrom(msg.sender, address(this), amount));
        total += amount;
    }

    // ACC-2: only the owner may call it, and it sends any amount of the token out
    function ownerTakes(uint256 amount) external {
        require(msg.sender == owner);
        token.transfer(owner, amount);
    }

    // ACC-3: only the owner may call it, and it replaces an address this contract calls
    function setHook(IHook next) external {
        require(msg.sender == owner);
        hook = next;
    }

    // ACC-4: the role is handed over in one call
    function handsOver(address next) external {
        require(msg.sender == owner);
        owner = next;
    }

    // ACC-5: the guardian is set at creation, and no function replaces it or gives it up
    function guardianOnly() external {
        require(msg.sender == guardian);
        mark = 6;
    }

    // ID-1 again: "the caller is the account that signed". It names no role, so `mark` stays open to anyone
    function noContracts() external {
        require(msg.sender == tx.origin);
        mark = 5;
    }

    // ORACLE-1: the time of the feed's answer is thrown away. ORACLE-2: the signed answer is cast unchecked.
    // ORACLE-4: the answer is scaled by a fixed 1e10, and nothing asks the feed for its decimals
    function feedPrice() external view returns (uint256) {
        (, int256 answer,,,) = feed.latestRoundData();
        return uint256(answer) * 1e10;
    }

    // ORACLE-3: a price read from a pool's reserves in the call that uses it
    function spotPrice() external view returns (uint256) {
        (uint112 a, uint112 b,) = pool.getReserves();
        return uint256(b) * 1e18 / a;
    }

    // TOK-3: one read of the contract's own token balance, used as a number
    function sweeps() external view returns (uint256) {
        return token.balanceOf(address(this)) - total;
    }

    // MATH-1 and MATH-2: a plain multiply-then-divide, and a divide before a multiply
    function plainMulDiv(uint256 a, uint256 b, uint256 d) external pure returns (uint256) {
        return a * b / d;
    }

    function divThenMul(uint256 a, uint256 b, uint256 d) external pure returns (uint256) {
        return a / d * b;
    }

    // MATH-3: a narrowing cast. MATH-4: unchecked arithmetic
    function narrows(uint256 a) external pure returns (uint128) {
        return uint128(a);
    }

    function uncheckedAdd(uint256 a, uint256 b) external pure returns (uint256 c) {
        unchecked {
            c = a + b;
        }
    }

    // LIVE-1: a loop over a list anyone can grow. LIVE-2: a call out inside it. LIVE-3: a payment to a stored address
    function join() external {
        payees.push(msg.sender);
    }

    function payAll() external {
        for (uint256 i = 0; i < payees.length; i++) {
            hook.poke();
        }
    }

    function payOwner() external {
        (bool ok,) = owner.call{value: 1}("");
        require(ok);
    }

    // RE-1: writes after the call out
    function writesAfter(uint256 amount) external {
        hook.poke();
        owed[msg.sender] = amount;
    }

    // ACC-1: an initialiser anyone can call again. HYG-2: no notice on an entry point
    function initialize(address owner_) external {
        owner = owner_;
    }

    // ACC-1: no initialiser by its name, and anyone who calls it becomes the owner
    function takesRole(address next) external {
        owner = next;
    }

    // silent for ACC-1: only the first call lands, which the read of `keeper` shows
    function setsOnce(address next) external {
        require(keeper == address(0));
        keeper = next;
    }

    function byKeeper() external {
        require(msg.sender == keeper);
        owed[msg.sender] = 0;
    }

    // open to anyone: no line refuses a caller. The first comparison only skips a write, the second one names an argument
    function namesNobody(address from) external {
        if (msg.sender != address(this)) owed[from] = 1;
        require(msg.sender == from);
    }

    // open to everybody but the one address each line refuses: the comparison names who may NOT call
    function refusesOne(uint256 a) external {
        if (a == 0 || msg.sender == address(0xaa)) revert();
        require(msg.sender != guardian);
        if (!(msg.sender != keeper)) revert();
        owed[msg.sender] = a;
    }

    // closed to everybody but the owner, said the long way round
    function ownerSaidTwice() external {
        if (!(msg.sender == owner)) revert();
        owed[msg.sender] = 0;
    }

    // a write through a storage reference, set here and handed back by another function
    function throughReferences(uint256 a) external {
        Slip storage mine = _slip(msg.sender);
        mine.amount = a;
        Slip storage first = slips[address(1)];
        first.at = 1;
    }

    function _slip(address who) private view returns (Slip storage s) {
        s = slips[who];
    }

    function onlyItself() external {
        require(msg.sender == address(this));
        owed[msg.sender] = 0;
    }

    // HYG-1: a string revert. HYG-4: abi.encodePacked of two dynamic values. HYG-5: assembly
    function strings(uint256 a) external pure {
        require(a != 0, "zero");
        if (a == 1) revert("one");
    }

    function packed(string calldata a, string calldata b) external pure returns (bytes32) {
        return keccak256(abi.encodePacked(a, b));
    }

    function assemblyBlock() external pure returns (uint256 r) {
        assembly {
            r := add(1, 2)
        }
    }

    // ACC-6: a stated limit, and the setter that never reads it. `MAX_LISTED` is read, so the check is silent there
    uint256 public constant MAX_CUT = 500;
    uint256 public constant MAX_LISTED = 50;
    uint256 public cut;

    function setCut(uint256 next) external {
        require(payees.length <= MAX_LISTED);
        cut = next;
    }

    // CALL-5: `_take` answers what arrived. `keepsAnswer` books that, `dropsAnswer` books what was asked
    function _take(uint256 amount) private returns (uint256 arrived) {
        uint256 before = token.balanceOf(address(this));
        require(token.transferFrom(msg.sender, address(this), amount));
        arrived = token.balanceOf(address(this)) - before;
    }

    function keepsAnswer(uint256 amount) external guarded {
        total += _take(amount);
    }

    function dropsAnswer(uint256 amount) external guarded {
        _take(amount);
        total += amount;
    }

    // RE-2: it pays without the lock that `keepsAnswer` and `dropsAnswer` carry. RE-1 again: the call out sits in `_give`
    uint256 private turn = 1;

    modifier guarded() {
        require(turn == 1);
        turn = 2;
        _;
        turn = 1;
    }

    function _give(address to, uint256 amount) private {
        token.transfer(to, amount);
    }

    function paysUnlocked() external {
        _give(msg.sender, owed[msg.sender]);
        owed[msg.sender] = 0;
    }

    // MATH-5: what a seat earned is `share * (grown - seen)`. `raises` changes the share and leaves the mark; `settles` does not
    struct Seat {
        address owner;
        uint256 share;
        uint256 seen;
    }

    mapping(uint256 => Seat) internal seats;
    uint256 internal shares;
    uint256 internal grown;

    function _earned(uint256 id) private view returns (uint256) {
        Seat storage s = seats[id];
        uint256 since = grown - s.seen;
        return s.share * since / 1e18;
    }

    function raises(uint256 id, uint256 by) external {
        seats[id].share += by;
    }

    function settles(uint256 id, uint256 by) external {
        owed[seats[id].owner] += _earned(id);
        seats[id].seen = grown;
        seats[id].share += by;
    }

    // MATH-6: the last seat to leave brings the total to zero, and the next line divides by it. `leavesLast` asks first.
    // Both are open to anyone, each for the seat it owns: `seats[id].owner` is no role
    function leaves(uint256 id) external {
        require(msg.sender == seats[id].owner);
        shares -= seats[id].share;
        delete seats[id];
        grown += uint256(1e18) / shares;
    }

    function leavesLast(uint256 id) external {
        require(msg.sender == seats[id].owner);
        shares -= seats[id].share;
        delete seats[id];
        if (shares != 0) grown += uint256(1e18) / shares;
    }

    receive() external payable {}
}
