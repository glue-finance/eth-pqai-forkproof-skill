// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// Two more rules of what a key can really do, on cases that come in pairs. A group of values built in memory and
// handed from function to function keeps each field apart; and a value handed to another contract is not followed
// there. Every contract is small and invented for this test.

interface IMoney {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

interface IClerk {
    function settle(address token, address to, uint256 amount) external;
    function note(uint256 figure) external;
}

abstract contract Keyed {
    address public owner;

    error NotOwner();

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }
}

// ── the fee of a deposit is shared between the team and a pile kept per token; the caller and the token travel in
//    one group of values, and the pile is picked by the token ──
contract Grouped is Keyed {
    struct Put {
        address actor;
        address token;
        uint256 amount;
    }

    uint256 internal constant FEE = 50;              // 0.5% of 10,000
    uint256 internal constant SCALE = 10_000;
    address public team;
    uint256 public teamShare = 5_000;                // of the fee
    mapping(address => uint256) public backing;      // per token: the app's own pile
    mapping(address => mapping(address => uint256)) public held;

    error BadShare();

    constructor() {
        team = msg.sender;
    }

    function setTeamShare(uint256 next) external onlyOwner {
        if (next < 5_000 || next > SCALE) revert BadShare();
        teamShare = next;
    }

    function put(address token, uint256 amount) external {
        IMoney(token).transferFrom(msg.sender, address(this), amount);
        _book(_make(token, amount));
    }

    function _make(address token, uint256 amount) internal view returns (Put memory p) {
        p = Put({actor: msg.sender, token: token, amount: amount});
    }

    function _book(Put memory p) internal {
        uint256 fee = p.amount * FEE / SCALE;
        uint256 toTeam = fee * teamShare / SCALE;
        IMoney(p.token).transfer(team, toTeam);
        backing[p.token] += fee - toTeam;
        held[p.token][p.actor] += p.amount - fee;
    }
}

// ── looks the same: the rest of the fee is put on a place picked by the caller, so the share decides what a person
//    is given ──
contract GroupedWrong is Keyed {
    struct Put {
        address actor;
        address token;
        uint256 amount;
    }

    uint256 internal constant FEE = 50;
    uint256 internal constant SCALE = 10_000;
    address public team;
    uint256 public teamShare = 5_000;
    mapping(address => uint256) public bonus;        // per person
    mapping(address => mapping(address => uint256)) public held;

    error BadShare();

    constructor() {
        team = msg.sender;
    }

    function setTeamShare(uint256 next) external onlyOwner {
        if (next < 5_000 || next > SCALE) revert BadShare();
        teamShare = next;
    }

    function put(address token, uint256 amount) external {
        IMoney(token).transferFrom(msg.sender, address(this), amount);
        _book(_make(token, amount));
    }

    function _make(address token, uint256 amount) internal view returns (Put memory p) {
        p = Put({actor: msg.sender, token: token, amount: amount});
    }

    function _book(Put memory p) internal {
        uint256 fee = p.amount * FEE / SCALE;
        uint256 toTeam = fee * teamShare / SCALE;
        IMoney(p.token).transfer(team, toTeam);
        bonus[p.actor] += fee - toTeam;              // a person's own balance: it shrinks when the team's share grows
        held[p.token][p.actor] += p.amount - fee;
    }
}

// ── an address a key names: one receives a transfer of the app's own fee, the other is handed to another contract,
//    and what that contract does with it is not in this code ──
contract Handed is Keyed {
    IClerk public immutable clerk;
    IMoney public immutable coin;
    address public payee;
    address public sink;
    mapping(address => uint256) public held;

    constructor(IClerk clerk_, IMoney coin_) {
        clerk = clerk_;
        coin = coin_;
    }

    function setPayee(address next) external onlyOwner {
        payee = next;
    }

    function setSink(address next) external onlyOwner {
        sink = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 fee = amount / 100;
        coin.transfer(payee, fee / 2);
        clerk.settle(address(coin), sink, fee - fee / 2);
        held[msg.sender] += amount - fee;
    }
}

// ── a charge kept under a limit, as in `Charged`, and the same figure is also handed to another contract: the limit
//    is proved, the other contract's use of the figure is not ──
contract HandedOn is Keyed {
    IClerk public immutable clerk;
    IMoney public immutable coin;
    uint256 public bps;
    mapping(address => uint256) public held;

    error TooHigh();

    constructor(IClerk clerk_, IMoney coin_) {
        clerk = clerk_;
        coin = coin_;
    }

    function setBps(uint256 next) external onlyOwner {
        if (next > 500) revert TooHigh();
        bps = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        held[msg.sender] += amount;
    }

    function take(uint256 amount) external {
        held[msg.sender] -= amount;
        uint256 fee = amount * bps / 10_000;
        coin.transfer(msg.sender, amount - fee);
        clerk.note(bps);
    }
}

// ── looks like `Handed.payee`, an address that only receives: here a call only the key can make sends the whole
//    balance there, the deposits of everybody included ──
contract Swept is Keyed {
    IMoney public immutable coin;
    address public vault;
    mapping(address => uint256) public held;

    constructor(IMoney coin_) {
        coin = coin_;
    }

    function setVault(address next) external onlyOwner {
        vault = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        held[msg.sender] += amount;
    }

    function sweep(uint256 amount) external onlyOwner {
        coin.transfer(vault, amount);
    }
}
