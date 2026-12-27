// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// A fixture of the self-test: what a reader has to follow to say who may call a function, what the function writes and
// which tests reach it. Nothing here is meant to be deployed. Each function says in its comment what must be read.

import {Tools} from "../lib/tools/Tools.sol";

error Refused();
error Shut();

/// An outside contract the app calls, and that calls the app back. It is no part of the app.
interface IHost {
    function unlock(bytes calldata data) external returns (bytes memory);
    function settle() external payable;
    function take(address currency, address to, uint256 amount) external;
    function transfer(address receiver, uint256 id, uint256 amount) external returns (bool);
    function balanceOf(address owner, uint256 id) external view returns (uint256);
    function extsload(bytes32 slot) external view returns (bytes32);
}

/// The app's own contract, called through an interface that no contract inherits.
interface IDesk {
    function setFee(uint256 fee) external;
    function open(uint256 amount) external returns (uint256 id);
}

/// The reads of the app, answered by a library behind the contract's fallback.
interface IDeskReads {
    function feeOf() external view returns (uint256);
}

struct Settings {
    address owner;
    address team;
    uint256 fee;
    uint256 emergency;      // a counter, whatever its name says
}

struct Slip {
    uint256 amount;
    uint64 at;
}

struct Main {
    Settings settings;
    mapping(uint256 => Slip) slips;
    mapping(address => uint256) terms;
    uint256 count;
}

/// The app's storage at one fixed slot (ERC-7201): every read and every write goes through this function.
function main() pure returns (Main storage $) {
    assembly {
        $.slot := 0x52c63247e1f47db19d5ce0460030c497f067ca4cebf71ba98eeadabe20bace00
    }
}

/// The caller, carried as a value: sent to the host, handed back in the host's callback, kept in transient storage for
/// the length of the call, read back by `actor()`.
library Who {
    bytes32 internal constant T_ACTOR = 0x0000000000000000000000000000000000000000000000000000000000000a01;
    bytes32 internal constant T_INSIDE = 0x0000000000000000000000000000000000000000000000000000000000000a02;

    function inside() internal view returns (bool yes) {
        bytes32 slot = T_INSIDE;
        assembly {
            yes := tload(slot)
        }
    }

    function relay(IHost host) internal {
        bytes memory r = host.unlock(abi.encode(msg.sender, msg.data));
        assembly {
            return(add(r, 0x20), mload(r))
        }
    }

    function dispatch(IHost host, bytes calldata data) internal returns (bytes memory out) {
        if (msg.sender != address(host)) revert Refused();
        (address who, bytes memory inner) = abi.decode(data, (address, bytes));
        bytes32 a = T_ACTOR;
        bytes32 i = T_INSIDE;
        assembly {
            tstore(a, who)
            tstore(i, 1)
        }
        bool ok;
        (ok, out) = address(this).call(inner);
        assembly {
            tstore(a, 0)
            tstore(i, 0)
        }
        if (!ok) revert Refused();
    }

    function actor() internal view returns (address a) {
        bytes32 slot = T_ACTOR;
        assembly {
            a := tload(slot)
        }
    }
}

library Rules {
    function onlyOwner(address actor) internal view {
        if (actor != main().settings.owner) revert Refused();
    }

    function setFee(address actor, uint256 fee) internal {
        onlyOwner(actor);
        main().settings.fee = fee;
    }

    function setTeam(address actor, address team) internal {
        onlyOwner(actor);
        main().settings.team = team;
    }

    function book(Slip storage s, uint256 amount) internal {
        s.amount += amount;
        s.at = uint64(block.timestamp);
    }
}

library Reads {
    function feeOf() external view returns (uint256) {
        return main().settings.fee;
    }

    /// A read that runs a dependency's `pure` function: the reader does not walk that code, and it still changes nothing.
    function mixOf(uint256 id) external view returns (uint256) {
        return Tools.mix(id, main().settings.fee);
    }

    /// A read of another contract. A call through the fallback reaches it, and still changes nothing.
    function heldOf(IHost host, uint256 id) external view returns (uint256) {
        return host.balanceOf(address(this), id);
    }
}

contract Desk {
    IHost public immutable HOST;
    address public immutable KEEPER;        // fixed at deployment: the code does not say who holds it
    address public guardian;                // a stored address that can change
    uint256 public mode;                    // 1 stops `leave`, under a name that says nothing
    mapping(address => Slip) public slips;

    event Left(address indexed who, uint256 amount);

    constructor(IHost host, address keeper) {
        HOST = host;
        KEEPER = keeper;
        guardian = msg.sender;
        main().settings.owner = msg.sender;
    }

    // ── who the caller is ──

    /// Only the owner. The caller is read back from transient storage and compared inside a library, as a parameter.
    function setFee(uint256 fee) external {
        if (!Who.inside()) Who.relay(HOST);
        Rules.setFee(Who.actor(), fee);
    }

    /// Only the owner, the same way. It writes through the storage function and nowhere else.
    function setTeam(address team) external {
        if (!Who.inside()) Who.relay(HOST);
        Rules.setTeam(Who.actor(), team);
    }

    /// ANYBODY: the address compared with the owner is an argument the caller chose.
    function setFeeFor(address who, uint256 fee) external {
        Rules.setFee(who, fee);
    }

    /// Anybody. It reads the actor and refuses nobody.
    function open(uint256 amount) external returns (uint256 id) {
        if (!Who.inside()) Who.relay(HOST);
        id = ++main().count;
        Slip storage P = main().slips[id];
        P.amount = amount;
        Rules.book(slips[Who.actor()], amount);
        main().terms[Who.actor()] = amount;
    }

    /// Only the guardian, through a helper that hands the caller back.
    function setMode(uint256 to) external {
        if (_sender() != guardian) revert Refused();
        mode = to;
    }

    function setGuardian(address to) external {
        if (_sender() != guardian) revert Refused();
        guardian = to;
    }

    function _sender() internal view returns (address) {
        return msg.sender;
    }

    // ── what kind of address is compared with the caller ──

    /// Only the host, calling back: a fixed outside contract, no key anybody holds.
    function unlockCallback(bytes calldata data) external returns (bytes memory) {
        return Who.dispatch(HOST, data);
    }

    /// Only an address fixed at deployment, whose holder the code does not say.
    function tend() external {
        if (msg.sender != KEEPER) revert Refused();
        main().settings.emergency += 1;
    }

    // ── a switch is a stored value that makes a call revert, whatever it is called ──

    /// A way out: it pays the caller what the app holds for it. `mode` can stop it; `emergency` cannot.
    function leave(uint256 id) external returns (uint256 amount) {
        if (mode == 1) revert Shut();
        amount = main().slips[id].amount + main().settings.emergency;
        delete main().slips[id];
        delete main().terms[msg.sender];
        HOST.take(address(0), msg.sender, amount);
        emit Left(msg.sender, amount);
    }

    /// No way out: it pays the coin INTO the host.
    function donate() external payable {
        HOST.settle{value: msg.value}();
    }

    /// The price of a pool, read as a raw word of the host's storage.
    function priceWord(bytes32 slot) external view returns (uint160) {
        return uint160(uint256(HOST.extsload(slot)));
    }

    /// A memory struct: nothing here is a write of storage.
    function inMemory(uint256 amount) external pure returns (uint256) {
        Slip memory s;
        s.amount = amount;
        return s.amount;
    }

    // ── calls the compiler cannot see ──

    /// Every call the contract does not declare runs the read library, in the contract's own storage. The library is
    /// linked: its address is fixed when the contract is built.
    fallback() external {
        address lib = address(Reads);
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), lib, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }

    /// The coin is accepted from the host only.
    receive() external payable {
        if (msg.sender != address(HOST)) revert Refused();
    }
}
