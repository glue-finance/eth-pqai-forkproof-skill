// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IPier, IRoles} from "pier-pool/interfaces/IPier.sol";
import {IBuoy} from "pier-pool/Buoy.sol";
import {PierMath} from "pier-pool/PierMath.sol";
import {IERC20, IWrapped} from "standards/IERC20.sol";
import {Named} from "standards/PlainToken.sol";

/* The other contracts an app works with, one of each kind (`belongs.py`). The library named in `.gitmodules` declares `IPier` and
   holds the contract that implements it. `IHarbour` is written here by hand. The coin is fixed at the creation and is any token. */

/// @title The harbour's exchange, by the people of Harbour
interface IHarbour {
    function exchange(address give, address take, uint256 amount) external returns (uint256);
}

/// The app's own second contract, called through an interface.
interface ILedger {
    function note(address who, uint256 amount) external;
}

contract Ledger is ILedger {
    mapping(address => uint256) public noted;

    function note(address who, uint256 amount) external {
        noted[who] += amount;
    }
}

contract Dock is Named {
    using PierMath for uint256;

    IPier public immutable pier;
    IBuoy public buoy;
    IRoles internal immutable registry;
    IERC20 public immutable coin;
    IWrapped internal immutable wrapped;
    ILedger internal immutable ledger;
    /// The exchange every sale goes through.
    IHarbour public harbour;
    address internal immutable relay;
    address public immutable owner = msg.sender;
    address payable public treasury;

    constructor(IPier pier_, IBuoy buoy_, IRoles registry_, IERC20 coin_, IWrapped wrapped_, IHarbour harbour_, address relay_) {
        pier = pier_;
        buoy = buoy_;
        registry = registry_;
        coin = coin_;
        wrapped = wrapped_;
        harbour = harbour_;
        relay = relay_;
        ledger = new Ledger();
        treasury = payable(msg.sender);
    }

    function setHarbour(IHarbour next) external {
        require(msg.sender == owner, "owner");
        harbour = next;
    }

    function moor(uint256 berth, uint256 amount) external returns (uint256) {
        require(registry.holds(msg.sender), "role");
        coin.transferFrom(msg.sender, address(this), amount);
        ledger.note(msg.sender, amount);
        buoy.report(berth, amount);
        return pier.moor(berth, amount.part(PierMath.ONE));
    }

    function depths(uint256 berths) external view returns (uint256) {
        return PierMath.total(pier, berths);
    }

    /// Whoever calls brings the token: it is nobody's the app depends on.
    function sell(IERC20 token, uint256 amount) external returns (uint256) {
        token.transferFrom(msg.sender, address(this), amount);
        IHarbour by = harbour;
        return _through(by, address(token), amount);
    }

    /// And here whoever calls brings the exchange too, through the same inner function.
    function sellAt(IHarbour any, IERC20 token, uint256 amount) external returns (uint256) {
        return _through(any, address(token), amount);
    }

    function _through(IHarbour at, address token, uint256 amount) internal returns (uint256) {
        return at.exchange(token, address(coin), amount);
    }

    function wrap() external payable {
        wrapped.deposit{value: msg.value}();
    }

    /// Bytes built here, sent to an address the app keeps: a contract of somebody, with no interface.
    function tell(uint256 value) external {
        (bool ok,) = relay.call(abi.encodeWithSignature("told(uint256)", value));
        require(ok, "relay");
    }

    /// A plain payment to an address: no contract is called for what it does.
    function pay() external {
        (bool ok,) = treasury.call{value: address(this).balance}("");
        require(ok, "pay");
    }
}
