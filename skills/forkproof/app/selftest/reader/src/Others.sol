// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IDesk, IDeskReads, IHost, Refused, Shut} from "./Desk.sol";

interface INft {
    function transferFrom(address from, address to, uint256 id) external;
}

/// A second contract of the same app. Only the first one may mint here.
contract Cards {
    address public immutable DEPLOYER;
    INft public immutable NFT;
    address public desk;                    // written once, by `bind`
    mapping(uint256 => address) public holder;

    constructor(INft nft) {
        DEPLOYER = msg.sender;
        NFT = nft;
    }

    /// A setup key that is used up: the deployer, and only while nothing is bound.
    function bind(address to) external {
        if (msg.sender != DEPLOYER) revert Refused();
        if (desk != address(0)) revert Shut();
        desk = to;
    }

    /// Only the app's own contract: `desk` is the address this contract calls as the app's interface.
    function mint(address to, uint256 id) external {
        if (msg.sender != desk) revert Refused();
        holder[id] = to;
    }

    function feeNow() external view returns (uint256) {
        return IDeskReads(desk).feeOf();
    }

    /// No way out: it takes the caller's NFT in.
    function wrap(uint256 id) external {
        NFT.transferFrom(msg.sender, address(this), id);
        holder[id] = msg.sender;
    }

    /// A way out: it gives the NFT the contract holds to the address the caller names.
    function unwrap(uint256 id, address to) external {
        if (holder[id] != msg.sender) revert Refused();
        delete holder[id];
        NFT.transferFrom(address(this), to, id);
    }
}

/// A third contract: it calls the first through an interface that nothing inherits.
contract Launcher {
    IDesk public immutable DESK;
    IHost public immutable HOST;

    constructor(IDesk desk, IHost host) {
        DESK = desk;
        HOST = host;
    }

    function launch(uint256 amount) external returns (uint256 id) {
        id = DESK.open(amount);
        HOST.transfer(msg.sender, id, amount);
    }

    function held(uint256 id) external view returns (uint256) {
        return HOST.balanceOf(address(this), id);
    }

    receive() external payable {
        if (msg.sender != address(HOST)) revert Refused();
    }
}

/// The danger that is real: the code this contract runs is at an address its admin can change.
contract Swappable {
    address public implementation;
    address public admin;

    constructor() {
        admin = msg.sender;
    }

    function point(address to) external {
        if (msg.sender != admin) revert Refused();
        implementation = to;
    }

    fallback() external payable {
        address to = implementation;
        assembly {
            calldatacopy(0, 0, calldatasize())
            let ok := delegatecall(gas(), to, 0, calldatasize(), 0, 0)
            returndatacopy(0, 0, returndatasize())
            if iszero(ok) { revert(0, returndatasize()) }
            return(0, returndatasize())
        }
    }
}

/// A target the reader cannot place: it is read from the call's own data.
contract Forwards {
    fallback() external {
        assembly {
            let to := shr(96, calldataload(0))
            let ok := delegatecall(gas(), to, 0, 0, 0, 0)
            if iszero(ok) { revert(0, 0) }
        }
    }
}

/// Two keys kept in one struct. Every function reaches them through a pointer and reads them into a local variable of the
/// same name, so the name in the comparison says nothing: the place in storage does.
contract Pointed {
    struct Chairs {
        address chair;
        address clerk;
    }

    uint256 public filed;

    constructor() {
        Chairs storage c = _chairs();
        c.chair = msg.sender;
        c.clerk = msg.sender;
    }

    function _chairs() private pure returns (Chairs storage c) {
        assembly {
            c.slot := 0x9d1b6c2e5a7f3048
        }
    }

    /// The chair hands its key over in one call.
    function pass(address next) external {
        _seat(next);
    }

    /// The chair gives its key up: the same body, and no argument of the caller's.
    function leave() external {
        _seat(address(0));
    }

    function _seat(address next) private {
        Chairs storage c = _chairs();
        address who = c.chair;
        if (msg.sender != who) revert Refused();
        c.chair = next;
    }

    /// The clerk is set at creation, and no function replaces it.
    function file(uint256 word) external {
        Chairs storage c = _chairs();
        address who = c.clerk;
        if (msg.sender != who) revert Refused();
        filed = word;
    }
}
