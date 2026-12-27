// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IHost, Refused, Shut} from "./Desk.sol";
import {Tools} from "../lib/tools/Tools.sol";

// A fixture of the self-test: what the pages Tests, CROPS and Audit checks have to tell apart. Nothing here is meant to
// be deployed. Each function says in its comment what must be read.

error Empty();
error Missing();
error Busy();

/// A token standard. Any token can stand behind it, whatever the app itself declares.
interface IToken {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function balanceOf(address who) external view returns (uint256);
}

/// A token of the app's own, with the standard's functions and no inheritance of the interface.
contract Coupon {
    mapping(address => uint256) public balanceOf;

    function transfer(address to, uint256 amount) external returns (bool) {
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        return true;
    }
}

contract Shelf {
    IToken public immutable TOKEN;
    address public owner;
    address public treasury;                        // where the fee goes: set by the owner, chosen by no caller
    bool public closed;                             // the owner's switch: it stops `drop`, checked in a modifier
    uint256 private locked;                         // set and cleared inside one call: a lock, no switch anybody holds
    uint256 public fees;
    uint256 public round;
    mapping(uint256 => uint256) public boxes;       // an amount by id
    mapping(uint256 => address) public keeper;      // whose box it is
    mapping(uint256 => bool) public shut;           // one flag a box: `seal` works once a box, not once
    mapping(address => bool) public banned;
    mapping(address => uint256) public tips;       // booked by a plain transfer: `receive` is a call people send

    event Put(uint256 indexed id, uint256 amount);
    event Dropped(uint256 indexed id);
    event Listed(address indexed token);            // the address of a token, no person's
    event Paid(address indexed to, uint256 amount); // the address of a person

    modifier noReentry() {
        if (locked == 1) revert Busy();
        locked = 1;
        _;
        locked = 0;
    }

    modifier whileOpen() {
        if (closed) revert Shut();
        _;
    }

    constructor(IToken token) {
        TOKEN = token;
        owner = msg.sender;
        treasury = msg.sender;
    }

    /// A way in. `amount` is an amount: a part is cut from it and the rest is added to a balance. `id` is only a key.
    function put(uint256 id, uint256 amount) external noReentry {
        if (amount == 0) revert Empty();
        if (banned[msg.sender]) revert Refused();
        TOKEN.transferFrom(msg.sender, address(this), amount);
        uint256 fee = amount / 100;
        boxes[id] += amount - fee;
        fees += fee;
        keeper[id] = msg.sender;
        emit Put(id, amount);
    }

    /// A way out, and the owner's switch stops it. `id` is only a key, here and in the helper it is handed to.
    function drop(uint256 id) external noReentry whileOpen {
        if (keeper[id] != msg.sender) revert Refused();
        uint256 amount = _at(id);
        if (amount == 0) revert Missing();
        delete boxes[id];
        delete keeper[id];
        _pay(msg.sender, amount);
        emit Dropped(id);
    }

    /// Two ids and no amount.
    function move(uint256 from, uint256 to) external {
        if (keeper[from] != msg.sender) revert Refused();
        if (boxes[from] == 0) revert Missing();
        boxes[to] = boxes[from];
        keeper[to] = msg.sender;
        delete boxes[from];
        delete keeper[from];
    }

    /// It works once for each box, and as often as there are boxes.
    function seal(uint256 id) external {
        if (keeper[id] != msg.sender) revert Refused();
        if (shut[id]) revert Busy();
        shut[id] = true;
    }

    /// Anybody can press it and nobody waits for it: the fee goes to the address the owner set, to no caller.
    function sweep() external {
        uint256 amount = fees;
        fees = 0;
        _pay(treasury, amount);
    }

    /// A step by its name. No other function reads what it writes.
    function poke() external {
        round += 1;
    }

    /// It runs a dependency's function that is no `view`. The reader does not walk that code: this may write, and it must
    /// not be called a read.
    function note(uint256 word) external {
        Tools.stamp(word);
    }

    /// A step that pays whoever presses it.
    function settle() external {
        round += 1;
        _pay(msg.sender, 1);
    }

    /// A step that pays an address the code computes: the reader cannot name the receiver, and must say so.
    function rotate(bytes32 word) external {
        round += 1;
        _pay(address(uint160(uint256(keccak256(abi.encode(word, round))))), 1);
    }

    function list(address token) external {
        if (msg.sender != owner) revert Refused();
        if (IToken(token).balanceOf(address(this)) == 0) revert Empty();
        emit Listed(token);
    }

    function ban(address who, bool yes) external {
        if (msg.sender != owner) revert Refused();
        banned[who] = yes;
    }

    function setClosed(bool yes) external {
        if (msg.sender != owner) revert Refused();
        closed = yes;
    }

    function setTreasury(address to) external {
        if (msg.sender != owner) revert Refused();
        treasury = to;
    }

    /// The danger that is real: the owner sends any amount of the token to any address.
    function rescue(address to, uint256 amount) external {
        if (msg.sender != owner) revert Refused();
        TOKEN.transfer(to, amount);
    }

    function _at(uint256 id) private view returns (uint256) {
        return boxes[id];
    }

    /// One body pays a user and pays the treasury: who is paid is what the caller of this helper hands in.
    function _pay(address to, uint256 amount) private {
        TOKEN.transfer(to, amount);
        emit Paid(to, amount);
    }

    /// A plain transfer of the coin is booked for its sender: this `receive` changes state, and people send it.
    receive() external payable {
        tips[msg.sender] += msg.value;
    }
}

/// A second contract that unlocks the same host: the host calls back whoever unlocked it, and nobody else.
contract Router {
    IHost public immutable HOST;
    uint256 public last;

    constructor(IHost host) {
        HOST = host;
    }

    function go(uint256 n) external {
        HOST.unlock(abi.encode(n));
    }

    /// It keeps a price it read as a raw word of the host's storage: whoever moves that price inside one transaction
    /// moves what is kept here.
    function mark(bytes32 slot) external {
        last = uint256(HOST.extsload(slot));
    }

    function unlockCallback(bytes calldata data) external returns (bytes memory) {
        if (msg.sender != address(HOST)) revert Refused();
        last = abi.decode(data, (uint256));
        HOST.transfer(address(this), 0, last);      // the host calling back is no key: this is no power of a person
        return "";
    }
}

/// A narrowing of a number, with and without a bound the code shows.
library Narrow {
    /// The value is compared with the largest value of the width before it is cut: nothing can be lost.
    function bounded(uint256 x) internal pure returns (uint64) {
        if (x > type(uint64).max) revert Empty();
        return uint64(x);
    }

    /// The result is compared with the value it came from.
    function roundTrip(uint256 x) internal pure returns (uint64 y) {
        if ((y = uint64(x)) != x) revert Empty();
    }

    /// The high half of a word: the shift leaves 128 bits.
    function high(uint256 x) internal pure returns (uint128) {
        return uint128(x >> 128);
    }

    /// Nothing is compared: the high bits are cut without a word.
    function cut(uint256 x) internal pure returns (uint64) {
        return uint64(x);
    }

    /// A bound, and a wider one than the cast: a person has to read it.
    function wide(uint256 x) internal pure returns (uint64) {
        if (x > type(uint128).max) revert Empty();
        return uint64(x);
    }

    /// The bound is checked, then the value is written again before the cast.
    function moved(uint256 x, uint256 more) internal pure returns (uint64) {
        if (x > type(uint64).max) revert Empty();
        x += more;
        return uint64(x);
    }
}

contract Narrows {
    uint64 public kept;

    function narrow(uint256 a, uint256 b, uint256 c, uint256 d, uint256 e, uint256 g) external {
        kept = Narrow.bounded(a) + Narrow.roundTrip(b) + uint64(Narrow.high(c) >> 64) + Narrow.cut(d) + Narrow.wide(e) + Narrow.moved(g, 1);
    }
}

/// An address picked out of a list by a constant is ONE address, a key. One picked by an id the caller names belongs to
/// whoever holds that entry.
contract Seats {
    uint256 internal constant CHAIR = 0;
    mapping(uint256 => address) public seat;
    uint256 public agenda;

    constructor() {
        seat[CHAIR] = msg.sender;
    }

    function setAgenda(uint256 to) external {
        if (msg.sender != seat[CHAIR]) revert Refused();
        agenda = to;
    }

    function give(uint256 id, address to) external {
        if (msg.sender != seat[id]) revert Refused();
        seat[id] = to;
    }
}
