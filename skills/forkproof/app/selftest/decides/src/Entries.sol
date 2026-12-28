// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// What the person who opens something can do to the people who join it, on cases that come in pairs. Every contract is
// small and invented for this test.

interface IToken {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

// ── anybody opens a pool, other people join it: the holder takes a cut of what they earn, within a limit ──
contract Pools {
    struct Pool {
        address holder;
        uint64 cut; // of 10,000
    }

    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Pool) public pools;
    mapping(uint256 => mapping(address => uint256)) public staked;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotHolder();
    error TooHigh();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function open(uint64 cut) external returns (uint256 id) {
        if (cut > 2_000) revert TooHigh();
        id = ++count;
        pools[id] = Pool({holder: msg.sender, cut: cut});
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != pools[id].holder) revert NotHolder();
        if (cut > 2_000) revert TooHigh();
        pools[id].cut = cut;
    }

    function renounce(uint256 id) external {
        if (msg.sender != pools[id].holder) revert NotHolder();
        pools[id].holder = address(0);
    }

    function join(uint256 id, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        staked[id][msg.sender] += amount;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function harvest(uint256 id) external {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * pools[id].cut / 10_000;
        coin.transfer(pools[id].holder, toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }

    function leave(uint256 id) external {
        uint256 amount = staked[id][msg.sender];
        staked[id][msg.sender] = 0;
        coin.transfer(msg.sender, amount);
    }
}

// ── the same pool, and its holder can shut the way out ──
contract PoolsShut {
    struct Pool {
        address holder;
        bool shut;
    }

    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Pool) public pools;
    mapping(uint256 => mapping(address => uint256)) public staked;

    error NotHolder();
    error Shut();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function open() external returns (uint256 id) {
        id = ++count;
        pools[id].holder = msg.sender;
    }

    function setShut(uint256 id, bool shut) external {
        if (msg.sender != pools[id].holder) revert NotHolder();
        pools[id].shut = shut;
    }

    function join(uint256 id, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        staked[id][msg.sender] += amount;
    }

    function leave(uint256 id) external {
        if (pools[id].shut) revert Shut();
        uint256 amount = staked[id][msg.sender];
        staked[id][msg.sender] = 0;
        coin.transfer(msg.sender, amount);
    }
}

// ── a locker only its holder fills: its settings concern nobody else ──
contract Lockers {
    struct Locker {
        address holder;
        address payout;
        uint256 held;
    }

    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Locker) public lockers;

    error NotHolder();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function open() external returns (uint256 id) {
        id = ++count;
        lockers[id].holder = msg.sender;
        lockers[id].payout = msg.sender;
    }

    function setPayout(uint256 id, address payout) external {
        if (msg.sender != lockers[id].holder) revert NotHolder();
        lockers[id].payout = payout;
    }

    function fill(uint256 id, uint256 amount) external {
        if (msg.sender != lockers[id].holder) revert NotHolder();
        coin.transferFrom(msg.sender, address(this), amount);
        lockers[id].held += amount;
    }

    function empty(uint256 id) external {
        if (msg.sender != lockers[id].holder) revert NotHolder();
        uint256 amount = lockers[id].held;
        lockers[id].held = 0;
        coin.transfer(lockers[id].payout, amount);
    }
}

// ── desks only the project's key opens: whoever holds one was named by the project, and other people join ──
contract Desks {
    struct Desk {
        address holder;
        uint64 cut; // of 10,000, no limit
    }

    address public owner;
    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Desk) public desks;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotOwner();
    error NotHolder();

    constructor(IToken coin_) {
        coin = coin_;
        owner = msg.sender;
    }

    function open(address holder) external returns (uint256 id) {
        if (msg.sender != owner) revert NotOwner();
        id = ++count;
        desks[id].holder = holder;
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != desks[id].holder) revert NotHolder();
        desks[id].cut = cut;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function harvest(uint256 id) external {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * desks[id].cut / 10_000;
        coin.transfer(desks[id].holder, toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }
}
