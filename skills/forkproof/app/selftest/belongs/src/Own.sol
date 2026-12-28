// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IERC20} from "standards/IERC20.sol";

/* What looks like the app's own contract and is none, beside what is one. */

interface IGuestBookWrites {
    function sign(address guest, IGreeter greeter) external returns (uint256);
    function setGuide(IGuide next) external;
    function welcome(uint256 page) external;
}

interface IGuestBookReads {
    function guide() external view returns (IGuide);
    function pageOf(uint256 page) external view returns (IGreeter greeter, IGuide guide);
    function pagesInAll() external view returns (uint256);
}

/// Made of two parts. `GuestBook` inherits one of them, answers `pagesInAll` in its `fallback`, and is the contract every call of
/// this type goes to.
interface IGuestBook is IGuestBookWrites, IGuestBookReads {}

interface IGreeter {
    function greet(uint256 page) external;
}

interface IGuide {
    function lead(uint256 page) external;
}

contract GuestBook is IGuestBookWrites {
    struct Page {
        address guest;
        IGreeter greeter;
    }

    mapping(uint256 => Page) internal pages;
    uint256 public count;
    IGuide public guide;
    address public immutable owner = msg.sender;

    /// Anybody signs, and brings the contract that greets on the page.
    function sign(address guest, IGreeter greeter) external returns (uint256 page) {
        page = ++count;
        pages[page] = Page({guest: guest, greeter: greeter});
    }

    function setGuide(IGuide next) external {
        require(msg.sender == owner, "owner");
        guide = next;
    }

    function welcome(uint256 page) external {
        pages[page].greeter.greet(page);
    }

    function pageOf(uint256 page) external view returns (IGreeter, IGuide) {
        return (pages[page].greeter, guide);
    }

    fallback(bytes calldata) external returns (bytes memory) {
        return abi.encode(count);
    }
}

/* the two addresses of a page come back in one list: the first is the guest's, the second the owner's */
contract Tour {
    IGuestBook internal immutable book;
    address internal constant NOBODY = address(0);

    constructor(IGuestBook book_) {
        book = book_;
    }

    function visit(uint256 page) external {
        (IGreeter greeter, IGuide guide) = book.pageOf(page);
        greeter.greet(page);
        guide.lead(page);
    }

    function pages() external view returns (uint256) {
        return book.pagesInAll();
    }

    /// The zero address stands for "none": a call to it is a call to no contract.
    function ring(address bell) external {
        _ring(bell);
        _ring(NOBODY);
    }

    function _ring(address who) internal {
        (bool ok,) = who.call(abi.encodeWithSignature("ring()"));
        require(ok, "bell");
    }
}

/// The app's own token.
contract Pass is IERC20 {
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    function transfer(address to, uint256 amount) external returns (bool) {
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        allowance[from][msg.sender] -= amount;
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        allowance[msg.sender][spender] = amount;
        return true;
    }
}

/// Somebody else's token that also pays out. `Pass` is a token too, and that does not make it this one.
interface IDripping is IERC20 {
    function drip() external returns (uint256);
}

interface IStep {
    function step() external;
}

interface IRamp {
    function step() external;
}

/// Two inner functions that call each other: the address goes round and is the caller's in one, the app's in the other.
contract Stairs {
    IRamp internal immutable ramp;

    constructor(IRamp ramp_) {
        ramp = ramp_;
    }

    function climb(IStep first, uint256 floors) external {
        _up(first, floors);
        if (floors == 0) _up(IStep(address(0)), 0);
        _slide(ramp, floors);
    }

    function _up(IStep on, uint256 floors) internal {
        on.step();
        if (floors > 0) _down(on, floors - 1);
    }

    function _down(IStep on, uint256 floors) internal {
        if (floors > 0) _up(on, floors - 1);
    }

    function _slide(IRamp on, uint256 floors) internal {
        on.step();
        if (floors > 0) _slide(on, floors - 1);
    }
}

interface IMast {
    function raise(uint256 flag) external;
}

interface IFlag {
    function fly() external;
}

library Wire {
    function send(address to, bytes memory data) internal {
        (bool ok,) = to.call(data);
        require(ok, "wire");
    }
}

/// Calls whose bytes are built by hand and sent by one inner function: to the app's mast, and to whatever flag the caller names.
contract Signals {
    IMast internal immutable mast;

    constructor(IMast mast_) {
        mast = mast_;
    }

    function raise(uint256 flag) external {
        Wire.send(address(mast), abi.encodeCall(IMast.raise, (flag)));
    }

    function fly(address flag) external {
        Wire.send(flag, abi.encodeCall(IFlag.fly, ()));
    }

    function flyAll(bytes calldata data) external {
        IFlag flag = abi.decode(data, (IFlag));
        flag.fly();
    }
}

interface IChime {
    function chime() external view returns (uint256);
}

interface IGong {
    function sound() external;
}

library Reads {
    function chimeOf(IChime at) external view returns (uint256) {
        return at.chime();
    }
}

/// Every call it does not declare goes to `Reads` with the bytes of whoever calls, after the app's own gong.
contract Front {
    IGong internal immutable gong;

    constructor(IGong gong_) {
        gong = gong_;
    }

    fallback() external {
        _sound(gong);
        (bool ok,) = address(Reads).delegatecall(msg.data);
        require(ok, "reads");
    }

    function _sound(IGong at) internal {
        at.sound();
    }
}

interface ITide {
    function height() external view returns (uint256);
}

/// A stand-in for the tests, kept beside the code.
contract MockTide is ITide {
    uint256 public height;
}

contract Basin {
    IDripping internal immutable spring;
    ITide internal immutable tide;

    constructor(IDripping spring_, ITide tide_) {
        spring = spring_;
        tide = tide_;
    }

    function fill() external returns (uint256) {
        return spring.drip() + tide.height();
    }
}
