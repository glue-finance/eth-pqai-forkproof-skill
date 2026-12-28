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

// ── the same, and anybody clears a desk whose time is over: clearing makes nobody a holder ──
contract DesksCleared {
    struct Desk {
        address holder;
        uint64 cut; // of 10,000, no limit
        uint64 until;
    }

    address public owner;
    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Desk) public desks;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotOwner();
    error NotHolder();
    error TooEarly();

    constructor(IToken coin_) {
        coin = coin_;
        owner = msg.sender;
    }

    function open(address holder) external returns (uint256 id) {
        if (msg.sender != owner) revert NotOwner();
        id = ++count;
        desks[id].holder = holder;
        desks[id].until = uint64(block.timestamp + 365 days);
    }

    function clear(uint256 id) external {
        if (block.timestamp < desks[id].until) revert TooEarly();
        desks[id].holder = address(0);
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

// ── rooms only the project's key opens, kept in a struct named as the one of the pools anybody opens ──
contract Rooms {
    struct Pool {
        address holder;
        uint64 cut; // of 10,000, no limit
    }

    address public owner;
    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Pool) public rooms;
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
        rooms[id].holder = holder;
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != rooms[id].holder) revert NotHolder();
        rooms[id].cut = cut;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function harvest(uint256 id) external {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * rooms[id].cut / 10_000;
        coin.transfer(rooms[id].holder, toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }
}

// ── two contracts share the code that keeps the holders: in one anybody opens an entry, in the other the deployment
//    names the only holder. What the first one does says nothing about the second ──
abstract contract Halls {
    struct Hall {
        address holder;
        uint64 cut; // of 10,000, no limit
    }

    IToken public immutable coin;
    mapping(uint256 => Hall) public halls;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotHolder();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function _harvest(uint256 id) internal {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * halls[id].cut / 10_000;
        coin.transfer(halls[id].holder, toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }
}

contract HallsOpen is Halls {
    uint256 public count;

    constructor(IToken coin_) Halls(coin_) {}

    function open() external returns (uint256 id) {
        id = ++count;
        halls[id].holder = msg.sender;
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != halls[id].holder) revert NotHolder();
        halls[id].cut = cut;
    }

    function harvest(uint256 id) external {
        _harvest(id);
    }
}

contract HallsBorn is Halls {
    constructor(IToken coin_, address first) Halls(coin_) {
        halls[1].holder = first;
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != halls[id].holder) revert NotHolder();
        halls[id].cut = cut;
    }

    function harvest(uint256 id) external {
        _harvest(id);
    }
}

// ── a person's own stake: a keeper's call for it reads the terms its holder set, and it pays the holder. Its holder can
//    hand it over, and a step every caller runs keeps its time ──
contract Stakes {
    struct Stake {
        address holder;
        uint64 fee; // of 10,000
        uint64 wait;
        uint128 held;
        uint64 since;
        uint64 turn;
        uint256 due;
    }

    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Stake) public stakes;

    error NotHolder();
    error TooHigh();
    error TooEarly();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function open(uint128 amount) external returns (uint256 id) {
        coin.transferFrom(msg.sender, address(this), amount);
        id = ++count;
        stakes[id].holder = msg.sender;
        stakes[id].held = amount;
        stakes[id].since = uint64(block.timestamp);
    }

    function _settle(uint256 id) internal {
        Stake storage s = stakes[id];
        s.due += uint256(s.held) * (block.timestamp - s.since) / 365 days;
        s.since = uint64(block.timestamp);
        s.turn = uint64(id % 7);
    }

    function setTerms(uint256 id, uint64 fee, uint64 wait) external {
        if (msg.sender != stakes[id].holder) revert NotHolder();
        if (fee > 1_000) revert TooHigh();
        _settle(id);
        stakes[id].fee = fee;
        stakes[id].wait = wait;
    }

    function hand(uint256 id, address to) external {
        if (msg.sender != stakes[id].holder) revert NotHolder();
        stakes[id].holder = to;
    }

    function claimFor(uint256 id) external {
        Stake storage s = stakes[id];
        if (block.timestamp < s.since + s.wait) revert TooEarly();
        _settle(id);
        uint256 due = s.due;
        s.due = 0;
        uint256 toKeeper = due * s.fee / 10_000;
        coin.transfer(msg.sender, toKeeper);
        coin.transfer(s.holder, due - toKeeper);
    }
}

// ── anybody opens a stall, and whoever holds one writes a cut that every stall shares ──
contract Stalls {
    IToken public immutable coin;
    uint256 public count;
    uint64 public cutOfAll; // of 10,000, no limit
    mapping(uint256 => address) public stalls;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotHolder();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function open() external returns (uint256 id) {
        id = ++count;
        stalls[id] = msg.sender;
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != stalls[id]) revert NotHolder();
        cutOfAll = cut;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function harvest(uint256 id) external {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * cutOfAll / 10_000;
        coin.transfer(stalls[id], toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }
}

// ── the holder writes a price through the same line another person's payment writes it through: the holder hands in the
//    number, so it is a setting, and no step everybody runs ──
contract Prices {
    struct Shelf {
        address holder;
        uint128 price;
    }

    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Shelf) public shelves;

    error NotHolder();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function open() external returns (uint256 id) {
        id = ++count;
        shelves[id].holder = msg.sender;
    }

    function _put(uint256 id, uint128 price) internal {
        shelves[id].price = price * 2;
    }

    function setPrice(uint256 id, uint128 price) external {
        if (msg.sender != shelves[id].holder) revert NotHolder();
        _put(id, price);
    }

    function outbid(uint256 id, uint128 price) external {
        coin.transferFrom(msg.sender, address(this), price);
        _put(id, price);
    }

    function buy(uint256 id) external {
        coin.transferFrom(msg.sender, shelves[id].holder, shelves[id].price);
    }
}

// ── kiosks another contract of the app opens: who may ask that contract for one is its own rule ──
contract Kiosks {
    struct Kiosk {
        address holder;
        uint64 cut; // of 10,000, no limit
    }

    KioskDoor public immutable door;
    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => Kiosk) public kiosks;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotDoor();
    error NotHolder();

    constructor(IToken coin_) {
        coin = coin_;
        door = new KioskDoor(msg.sender);
    }

    function open(address holder) external returns (uint256 id) {
        if (msg.sender != address(door)) revert NotDoor();
        id = ++count;
        kiosks[id].holder = holder;
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != kiosks[id].holder) revert NotHolder();
        kiosks[id].cut = cut;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function harvest(uint256 id) external {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * kiosks[id].cut / 10_000;
        coin.transfer(kiosks[id].holder, toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }
}

contract KioskDoor {
    address public immutable keeper;

    error NotKeeper();

    constructor(address keeper_) {
        keeper = keeper_;
    }

    function openFor(Kiosks kiosks, address holder) external returns (uint256) {
        if (msg.sender != keeper) revert NotKeeper();
        return kiosks.open(holder);
    }
}

// ── the holder of a booth is kept in one word with its cut: what each call leaves in that word is not one value ──
contract Booths {
    uint256 internal constant MASK = type(uint160).max;

    IToken public immutable coin;
    uint256 public count;
    mapping(uint256 => uint256) public heads;
    mapping(uint256 => mapping(address => uint256)) public earned;

    error NotHolder();
    error TooHigh();

    constructor(IToken coin_) {
        coin = coin_;
    }

    function holderOf(uint256 id) public view returns (address) {
        return address(uint160(heads[id]));
    }

    function open() external returns (uint256 id) {
        id = ++count;
        heads[id] = uint160(msg.sender);
    }

    function setCut(uint256 id, uint64 cut) external {
        if (msg.sender != holderOf(id)) revert NotHolder();
        if (cut > 1_000) revert TooHigh();
        heads[id] = (heads[id] & MASK) | (uint256(cut) << 160);
    }

    function leaveIt(uint256 id) external {
        if (msg.sender != holderOf(id)) revert NotHolder();
        heads[id] = heads[id] & ~MASK;
    }

    function reward(uint256 id, address who, uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        earned[id][who] += amount;
    }

    function harvest(uint256 id) external {
        uint256 due = earned[id][msg.sender];
        earned[id][msg.sender] = 0;
        uint256 toHolder = due * (heads[id] >> 160) / 10_000;
        coin.transfer(holderOf(id), toHolder);
        coin.transfer(msg.sender, due - toHolder);
    }
}
