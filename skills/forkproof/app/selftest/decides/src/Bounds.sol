// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// Who an app is open to, and where its boundary is, on cases that come in pairs. Every contract is small and invented for
// this test. The names of the contracts that are no part of the app come from the folder `lib`.

import {ICoin, IExchange} from "../lib/bases/Exchange.sol";

error NotOwner();
error NotListed();
error NotExchange();
error Banned();
error Early();

abstract contract Governed {
    address public owner = msg.sender;

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    function hand(address to) external onlyOwner {
        owner = to;
    }
}

// ── people an owner lists run the display; everybody uses the app ──
/// RIGHT: the list names who may write a banner. It keeps nobody out of the app.
contract Wall is Governed {
    mapping(address => bool) public editor;
    mapping(uint256 => string) public banner;
    mapping(address => string) public post;

    function setEditor(address who, bool yes) external onlyOwner {
        editor[who] = yes;
    }

    function setBanner(uint256 page, string calldata text) external {
        if (!editor[msg.sender]) revert NotListed();
        banner[page] = text;
    }

    function write(string calldata text) external {
        post[msg.sender] = text;
    }
}

/// DANGEROUS: the same list, and it stands in front of what a person does for themselves: a name of their own.
contract WallClosed is Governed {
    mapping(address => bool) public editor;
    mapping(address => string) public post;

    function setEditor(address who, bool yes) external onlyOwner {
        editor[who] = yes;
    }

    function write(string calldata text) external {
        if (!editor[msg.sender]) revert NotListed();
        post[msg.sender] = text;
    }

    function wipe() external {
        delete post[msg.sender];
    }
}

/// DANGEROUS: money goes in only for the people on the list, and is booked for the account they name.
contract Club is Governed {
    ICoin public immutable coin;
    mapping(address => bool) public member;
    mapping(address => uint256) public held;

    constructor(ICoin coin_) {
        coin = coin_;
    }

    function setMember(address who, bool yes) external onlyOwner {
        member[who] = yes;
    }

    function put(uint256 amount, address to) external {
        if (!member[msg.sender]) revert NotListed();
        coin.transferFrom(msg.sender, address(this), amount);
        held[to] += amount;
    }

    function take(uint256 amount) external {
        held[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

/// RIGHT: people the owner lists bring rewards in. They get nothing for it, and everybody uses the app.
contract Rewarded is Governed {
    ICoin public immutable coin;
    mapping(address => bool) public giver;
    mapping(address => uint256) public held;
    uint256 public pot;

    constructor(ICoin coin_) {
        coin = coin_;
    }

    function setGiver(address who, bool yes) external onlyOwner {
        giver[who] = yes;
    }

    function give(uint256 amount) external {
        if (!giver[msg.sender]) revert NotListed();
        coin.transferFrom(msg.sender, address(this), amount);
        pot += amount;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        held[msg.sender] += amount;
    }

    function take(uint256 amount) external {
        held[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

// ── an app that people reach through an exchange, which calls it back ──
/// RIGHT: no person calls it, and nothing in it chooses among them.
contract Counter is Governed {
    IExchange public immutable exchange;
    uint256 public trades;
    uint256 public step = 1;

    constructor(IExchange exchange_) {
        exchange = exchange_;
    }

    function setStep(uint256 to) external onlyOwner {
        step = to;
    }

    function afterTrade(address, uint256) external {
        if (msg.sender != address(exchange)) revert NotExchange();
        trades += step;
    }
}

/// DANGEROUS: the same, and the call back refuses the people a key shuts out.
contract CounterClosed is Governed {
    IExchange public immutable exchange;
    uint256 public trades;
    mapping(address => bool) public out;

    constructor(IExchange exchange_) {
        exchange = exchange_;
    }

    function setOut(address who, bool yes) external onlyOwner {
        out[who] = yes;
    }

    function afterTrade(address who, uint256) external {
        if (msg.sender != address(exchange)) revert NotExchange();
        if (out[who]) revert Banned();
        ++trades;
    }
}

/// DANGEROUS: the call back refuses everybody while a key says so.
contract CounterHeld is Governed {
    IExchange public immutable exchange;
    uint256 public trades;
    bool public closed;

    constructor(IExchange exchange_) {
        exchange = exchange_;
    }

    function setClosed(bool yes) external onlyOwner {
        closed = yes;
    }

    function afterTrade(address, uint256) external {
        if (msg.sender != address(exchange)) revert NotExchange();
        if (closed) revert Banned();
        ++trades;
    }
}

// ── two contracts of one app: a person calls the first, the first calls the second ──
/// RIGHT: the second contract answers the first one only, and refuses nobody a person can name.
contract Front {
    Back public immutable back = new Back();

    function put(uint256 amount) external {
        back.book(msg.sender, amount);
    }
}

contract Back {
    address public immutable front = msg.sender;
    mapping(address => uint256) public held;

    function book(address who, uint256 amount) external {
        if (msg.sender != front) revert NotListed();
        held[who] += amount;
    }
}

/// DANGEROUS: the same two contracts, and a deploy script creates the second one directly too: there its `front` is the
/// person who ran the script, who can then book anything for anybody.
contract FrontByHand {
    BackByHand public immutable back = new BackByHand();

    function put(uint256 amount) external {
        back.book(msg.sender, amount);
    }
}

contract BackByHand {
    address public immutable front = msg.sender;
    mapping(address => uint256) public held;

    function book(address who, uint256 amount) external {
        if (msg.sender != front) revert NotListed();
        held[who] += amount;
    }
}

/// DANGEROUS: the second contract refuses the people a key shut out, inside the call a person makes to the first.
contract FrontClosed {
    BackClosed public immutable back;

    constructor(BackClosed back_) {
        back = back_;
    }

    function put(uint256 amount) external {
        back.book(msg.sender, amount);
    }
}

contract BackClosed is Governed {
    FrontClosed public front;
    mapping(address => bool) public out;
    mapping(address => uint256) public held;

    function setFront(FrontClosed to) external onlyOwner {
        if (address(front) != address(0)) revert NotListed();
        front = to;
    }

    function setOut(address who, bool yes) external onlyOwner {
        out[who] = yes;
    }

    function book(address who, uint256 amount) external {
        if (msg.sender != address(front)) revert NotListed();
        if (out[who]) revert Banned();
        held[who] += amount;
    }
}

// ── the team disappears: does a person still leave? ──
/// RIGHT: anybody can press the step a payment waits for.
contract Turns {
    ICoin public immutable coin;
    uint256 public turn;
    mapping(address => uint256) public asked;
    mapping(address => uint256) public held;

    constructor(ICoin coin_) {
        coin = coin_;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        held[msg.sender] += amount;
        asked[msg.sender] = turn;
    }

    function advance() external {
        turn = turn + 1;
    }

    function take() external {
        if (turn <= asked[msg.sender]) revert Early();
        uint256 amount = held[msg.sender];
        held[msg.sender] = 0;
        coin.transfer(msg.sender, amount);
    }
}

/// DANGEROUS: the same, and only a key can press it: with nobody there, nobody leaves.
contract TurnsKeyed is Governed {
    ICoin public immutable coin;
    uint256 public turn;
    mapping(address => uint256) public asked;
    mapping(address => uint256) public held;

    constructor(ICoin coin_) {
        coin = coin_;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        held[msg.sender] += amount;
        asked[msg.sender] = turn;
    }

    function advance() external onlyOwner {
        turn = turn + 1;
    }

    function take() external {
        if (turn <= asked[msg.sender]) revert Early();
        uint256 amount = held[msg.sender];
        held[msg.sender] = 0;
        coin.transfer(msg.sender, amount);
    }
}

// ── a mark that says "opened": can a key set it for an entry nobody opened? ──
library Hash {
    function id(bytes calldata terms) internal pure returns (bytes32) {
        return keccak256(terms);
    }
}

/// RIGHT: the owner's call writes the day again, and only for a book somebody opened: it refuses every other one first.
contract Opened is Governed {
    struct Day {
        uint64 seen;
        uint64 fee;
    }

    mapping(bytes32 => Day) public day;

    function start(bytes calldata terms) external {
        bytes32 id = Hash.id(terms);
        require(day[id].seen == 0, "open");
        day[id].seen = uint64(block.timestamp);
    }

    function setDayFee(bytes calldata terms, uint64 fee) external onlyOwner {
        bytes32 id = Hash.id(terms);
        require(day[id].seen != 0, "closed");
        _touch(id);
        day[id].fee = fee;
    }

    function _touch(bytes32 id) internal {
        day[id].seen = uint64(block.timestamp);
    }
}

/// DANGEROUS: the check is of one book and the write is of another one the owner names: any book can be shut before it opens.
contract OpenedOther is Governed {
    struct Day {
        uint64 seen;
        uint64 fee;
    }

    mapping(bytes32 => Day) public day;

    function start(bytes calldata terms) external {
        bytes32 id = Hash.id(terms);
        require(day[id].seen == 0, "open");
        day[id].seen = uint64(block.timestamp);
    }

    function setDayFee(bytes calldata terms, bytes32 other) external onlyOwner {
        bytes32 id = Hash.id(terms);
        require(day[id].seen != 0, "closed");
        _touch(other);
    }

    function _touch(bytes32 id) internal {
        day[id].seen = uint64(block.timestamp);
    }
}

/// DANGEROUS: the write comes first, so the check that follows refuses nothing.
contract OpenedLate is Governed {
    struct Day {
        uint64 seen;
        uint64 fee;
    }

    mapping(bytes32 => Day) public day;

    function start(bytes calldata terms) external {
        bytes32 id = Hash.id(terms);
        require(day[id].seen == 0, "open");
        day[id].seen = uint64(block.timestamp);
    }

    function setDayFee(bytes32 id) external onlyOwner {
        day[id].seen = uint64(block.timestamp);
        require(day[id].seen != 0, "closed");
    }
}

// ── a function that ends early for one address: who may call? ──
interface IHook {
    function before(address who) external returns (bytes4);
}

library Calls {
    function ask(IHook hook, uint256 amount) internal returns (uint256, uint256) {
        if (msg.sender == address(hook)) return (amount, 0);
        hook.before(msg.sender);
        return (amount, 1);
    }
}

/// RIGHT: whoever moves names the hook of the entry. The hook's own calls skip the call back, everybody else goes on.
contract Swapped {
    using Calls for IHook;

    struct Key {
        IHook hook;
        uint24 fee;
    }

    mapping(address => uint256) public moved;

    function move(Key memory key, uint256 amount) external returns (uint256 out) {
        (out,) = key.hook.ask(amount);
        moved[msg.sender] += out;
    }
}

/// RIGHT: the relay pays no point, and nobody is refused.
contract Skipped is Governed {
    address public relay;
    mapping(address => uint256) public points;

    function setRelay(address to) external onlyOwner {
        relay = to;
    }

    function play(uint256 amount) external {
        _count(amount);
    }

    function _count(uint256 amount) internal {
        if (msg.sender == relay) return;
        points[msg.sender] += amount;
    }
}

/// DANGEROUS: the same early end, and whoever is not the relay is refused by the next line.
contract SkippedClosed is Governed {
    error NotYou();

    address public relay;
    mapping(address => uint256) public points;

    function setRelay(address to) external onlyOwner {
        relay = to;
    }

    function play(uint256 amount) external {
        _ask();
        points[msg.sender] += amount;
    }

    function _ask() internal view {
        if (msg.sender == relay) return;
        revert NotYou();
    }
}

/// DANGEROUS: the early end hands back a number, and the call refuses on that number.
contract SkippedAsked is Governed {
    address public relay;
    mapping(address => uint256) public points;

    function setRelay(address to) external onlyOwner {
        relay = to;
    }

    function play(uint256 amount) external {
        uint256 rank = _rank();
        require(rank == 2, "not you");
        points[msg.sender] += amount;
    }

    function _rank() internal view returns (uint256) {
        if (msg.sender == relay) return 2;
        return 0;
    }
}

// ── a payment only a key can make: whose money is it? ──
contract Drawer is Governed {
    ICoin public immutable coin;
    uint256 public pot;
    uint256 public share = 100;
    mapping(address => uint256) public held;

    constructor(ICoin coin_) {
        coin = coin_;
    }

    function leave(uint256 amount) external virtual {
        held[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

/// RIGHT: the counter grows by a share of what comes in, and the key takes what it counts.
contract DrawerShare is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 cut = amount * share / 10_000;
        pot += cut;
        held[msg.sender] += amount - cut;
    }

    function collect(address to) external onlyOwner {
        uint256 owed = pot;
        pot = 0;
        coin.transfer(to, owed);
    }
}

/// NOT DECIDED: the key takes what the counter holds, and what is counted is the whole of what somebody paid for a service.
contract DrawerPaid is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function buy(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        pot += amount;
    }

    function collect(address to, uint256 amount) external onlyOwner {
        pot -= amount;
        _send(to, amount);
    }

    function _send(address to, uint256 amount) internal {
        coin.transfer(to, amount);
    }
}

/// NOT DECIDED: a share is counted for the key, and the person is given the whole amount: one of the two is not there.
contract DrawerTwice is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 cut = amount * share / 10_000;
        pot += cut;
        held[msg.sender] += amount;
    }

    function collect(address to) external onlyOwner {
        uint256 owed = pot;
        pot = 0;
        coin.transfer(to, owed);
    }
}

/// DANGEROUS: the same collection, and the counter holds what people put in for themselves.
contract DrawerWhole is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        pot += amount;
        held[msg.sender] += amount;
    }

    function collect(address to) external onlyOwner {
        uint256 owed = pot;
        pot = 0;
        coin.transfer(to, owed);
    }
}

/// DANGEROUS: people are paid out of the same counter.
contract DrawerShared is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 cut = amount * share / 10_000;
        pot += cut;
        held[msg.sender] += amount - cut;
    }

    function leave(uint256 amount) external override {
        held[msg.sender] -= amount;
        pot -= amount;
        coin.transfer(msg.sender, amount);
    }

    function collect(address to, uint256 amount) external onlyOwner {
        pot -= amount;
        coin.transfer(to, amount);
    }
}

/// DANGEROUS: one amount is taken off the counter and another one is sent.
contract DrawerOther is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 cut = amount * share / 10_000;
        pot += cut;
        held[msg.sender] += amount - cut;
    }

    function collect(address to, uint256 amount, uint256 more) external onlyOwner {
        pot -= amount;
        coin.transfer(to, more);
    }
}

/// DANGEROUS: the taking is unchecked, so the counter stops nothing.
contract DrawerLoose is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 cut = amount * share / 10_000;
        pot += cut;
        held[msg.sender] += amount - cut;
    }

    function collect(address to, uint256 amount) external onlyOwner {
        unchecked {
            pot -= amount;
        }
        coin.transfer(to, amount);
    }
}

/// DANGEROUS: what is taken off once is sent to many.
contract DrawerMany is Drawer {
    constructor(ICoin coin_) Drawer(coin_) {}

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 cut = amount * share / 10_000;
        pot += cut;
        held[msg.sender] += amount - cut;
    }

    function collect(address[] calldata to, uint256 amount) external onlyOwner {
        pot -= amount;
        for (uint256 i; i < to.length; ++i) {
            coin.transfer(to[i], amount);
        }
    }
}

// ── several values in one word ──
type Word is bytes32;

library Words {
    function price(Word w) internal pure returns (uint160) {
        return uint160(uint256(Word.unwrap(w)));
    }

    function withFee(Word w, uint24 fee) internal pure returns (Word) {
        return Word.wrap(bytes32((uint256(Word.unwrap(w)) & type(uint160).max) | (uint256(fee) << 160)));
    }
}

/// NOT DECIDED: the key's call changes one part of the word, and the refusal reads another part.
contract WordPart is Governed {
    using Words for Word;

    mapping(uint256 => Word) public word;
    uint256 public moves;

    function open(uint256 id, uint160 price) external {
        word[id] = Word.wrap(bytes32(uint256(price)));
    }

    function setFee(uint256 id, uint24 fee) external onlyOwner {
        word[id] = word[id].withFee(fee);
    }

    function move(uint256 id) external {
        uint160 at = word[id].price();
        assembly ("memory-safe") {
            if iszero(at) { revert(0, 0) }
        }
        moves = moves + 1;
    }
}

/// DANGEROUS: the key writes the whole word.
contract WordWhole is Governed {
    using Words for Word;

    mapping(uint256 => Word) public word;
    uint256 public moves;

    function open(uint256 id, uint160 price) external {
        word[id] = Word.wrap(bytes32(uint256(price)));
    }

    function setWord(uint256 id, Word to) external onlyOwner {
        word[id] = to;
    }

    function move(uint256 id) external {
        uint160 at = word[id].price();
        assembly ("memory-safe") {
            if iszero(at) { revert(0, 0) }
        }
        moves = moves + 1;
    }
}
