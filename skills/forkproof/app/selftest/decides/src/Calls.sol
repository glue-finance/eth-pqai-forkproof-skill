// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for the audit checks that ask what happens after a call: a flag, a `catch`, an address without code, a loop, a coin.
   Every function that is right has a neighbour that looks the same and is dangerous. */

error Refused();

interface ICoin {
    function transferFrom(address from, address to, uint256 x) external returns (bool);
    function accept() external payable;
}

interface IThing {
    function transferFrom(address from, address to, uint256 id) external;
}

interface IAnswer {
    function ask(uint256 x) external returns (uint256);
    function done(uint256 x) external returns (bool);
    function told(uint256 x) external;
}

/// CALL-2: the flag of a low-level call.
contract Flagged {
    uint256 public count;

    /// PROVED: handed to every caller, and every caller refuses.
    function _try(address to, bytes memory data) internal returns (bool ok) {
        (ok,) = to.call(data);
    }

    function first(address to) external {
        if (!_try(to, "")) revert Refused();
    }

    function second(address to) external {
        require(_try(to, "1"), "refused");
    }

    /// DANGEROUS: the same, and one of the callers drops it.
    function _tryOther(address to, bytes memory data) internal returns (bool ok) {
        (ok,) = to.call(data);
    }

    function third(address to) external {
        if (!_tryOther(to, "")) revert Refused();
    }

    function fourth(address to) external {
        _tryOther(to, "1");
        count++;
    }
}

/// CALL-1: what a `catch` does.
contract Caught {
    uint256 public got;

    /// PROVED: the `catch` reverts with a name of its own.
    function ask(IAnswer a, uint256 x) external {
        try a.ask(x) returns (uint256 r) {
            got = r;
        } catch {
            revert Refused();
        }
    }

    /// DANGEROUS: the `catch` reverts for one reason and goes on for the others.
    function askOn(IAnswer a, uint256 x) external {
        try a.ask(x) returns (uint256 r) {
            got = r;
        } catch (bytes memory why) {
            if (why.length > 4) revert Refused();
        }
    }

    /// DANGEROUS: the `catch` holds one line, and it goes to the next turn.
    function askAll(IAnswer[] calldata a, uint256 x) external {
        for (uint256 i; i < a.length; ++i) {
            try a[i].ask(x) returns (uint256 r) {
                got = r;
            } catch {
                continue;
            }
        }
    }

    /// DANGEROUS: the `catch` reverts, and an answer of `false` is not read.
    function tell(IAnswer a, uint256 x) external {
        try a.done(x) {
            got = x;
        } catch {
            revert Refused();
        }
    }
}

/// ID-2: does this address hold code?
contract Coded {
    address public kept;

    /// PROVED: an address without code is refused, and the address is used for this call alone.
    function use(address who, uint256 x) external {
        if (who.code.length == 0) revert Refused();
        IAnswer(who).told(x);
    }

    /// DANGEROUS: refuses an address WITH code, to keep contracts out.
    function humans(address who, uint256 x) external {
        if (who.code.length != 0) revert Refused();
        IAnswer(who).told(x);
    }

    /// DANGEROUS: the same refusal, and the address is written down for later calls.
    function keep(address who) external {
        if (who.code.length == 0) revert Refused();
        kept = who;
    }

    /// DANGEROUS: goes on without the call.
    function maybe(address who, uint256 x) external {
        if (who.code.length != 0) IAnswer(who).told(x);
    }
}

/// LIVE-2 and TOK-2: moves inside a loop, and pulls that are none.
contract Moves {
    IThing public immutable thing;
    IThing[] internal listed;
    mapping(address => uint256) public credit;

    constructor(IThing t) {
        thing = t;
    }

    function list(IThing t) external {
        listed.push(t);
    }

    /// PROVED (LIVE-2): every turn takes from the caller what the caller named.
    function bring(uint256[] calldata ids) external {
        for (uint256 i; i < ids.length; ++i) {
            thing.transferFrom(msg.sender, address(this), ids[i]);
        }
    }

    /// DANGEROUS (LIVE-2): the same loop over a list anybody can add to: one entry that refuses stops everybody.
    function bringListed(uint256 id) external {
        for (uint256 i; i < listed.length; ++i) {
            listed[i].transferFrom(msg.sender, address(this), id);
        }
    }

    /// PROVED (LIVE-2 and TOK-2): one payee, the caller's own list, and the tokens leave.
    function release(uint256[] calldata ids, address to) external {
        for (uint256 i; i < ids.length; ++i) {
            thing.transferFrom(address(this), to, ids[i]);
        }
    }

    /// DANGEROUS (LIVE-2): another payee at every turn.
    function releaseTo(uint256[] calldata ids, address[] calldata to) external {
        for (uint256 i; i < ids.length; ++i) {
            thing.transferFrom(address(this), to[i], ids[i]);
        }
    }

    /// DANGEROUS (TOK-2): a pull, credited as asked.
    function pull(ICoin coin, uint256 x) external {
        coin.transferFrom(msg.sender, address(this), x);
        credit[msg.sender] += x;
    }

    /// DANGEROUS (TOK-2): the tokens leave, and the receiver is told the amount that was asked.
    function pass(ICoin coin, address to, uint256 x) external {
        coin.transferFrom(address(this), to, x);
        IAnswer(to).told(x);
    }

    /// DANGEROUS (TOK-2): the same, and the receiver goes by a second name.
    function passBy(ICoin coin, address to, uint256 x) external {
        address who = to;
        coin.transferFrom(address(this), to, x);
        IAnswer(who).told(x);
    }
}

/// LIVE-3: the coin sent out.
contract Coins {
    ICoin public immutable chest;
    address public payee;
    uint256 public fee;

    constructor(ICoin c) {
        chest = c;
        payee = msg.sender;
    }

    function set(address to, uint256 x) external {
        if (msg.sender == payee) (payee, fee) = (to, x);
    }

    /// PROVED: a receiver fixed at creation, and the coin of this very call.
    function forward() external payable {
        chest.accept{value: msg.value}();
    }

    /// PROVED: the same with a bare call whose flag is tested.
    function forwardBare() external payable {
        (bool ok,) = address(chest).call{value: msg.value}("");
        if (!ok) revert Refused();
    }

    /// DANGEROUS: the coin of one call, sent once more at every turn: from the second on it is this contract's own.
    function forwardMany(uint256 n) external payable {
        for (uint256 i; i < n; ++i) {
            chest.accept{value: msg.value}();
        }
    }

    /// DANGEROUS: a refusal is caught, and the coin stays here.
    function forwardCaught() external payable {
        try chest.accept{value: msg.value}() {} catch {}
    }

    /// DANGEROUS: the flag is dropped, and the coin stays here.
    function forwardLost() external payable {
        (bool ok,) = address(chest).call{value: msg.value}("");
        ok;
    }

    /// DANGEROUS: the coin is not the one this call brought.
    function forwardFee() external payable {
        chest.accept{value: fee}();
    }

    /// DANGEROUS: the receiver is a stored address that can start to refuse.
    function forwardPayee() external payable {
        (bool ok,) = payee.call{value: msg.value}("");
        if (!ok) revert Refused();
    }
}
