// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IPilot} from "pier-pool/Pilot.sol";
import {IPier, IGauge} from "pier-shapes/interfaces/IPier.sol";
import {IEscort} from "pier-shapes/Escort.sol";

/* Addresses somebody writes down. Each rule has two contracts: one where the people who use the app bring the contract, and one that
   looks the same and where the app itself depends on it. */

interface IScale {
    function weigh(uint256 id) external view returns (uint256);
}

interface IClock {
    function hour() external view returns (uint256);
}

interface ILamp {
    function lit() external view returns (bool);
}

/* anybody opens a stall and names its scale; the clock of all stalls is set by one key */
contract Stalls {
    struct Stall {
        address owner;
        IScale scale;
    }

    mapping(uint256 => Stall) public stalls;
    uint256 public count;
    address public immutable owner = msg.sender;
    IClock public clock;

    function open(IScale scale) external returns (uint256 id) {
        id = ++count;
        stalls[id] = Stall(msg.sender, scale);
    }

    function change(uint256 id, IScale scale) external {
        require(stalls[id].owner == msg.sender, "owner");
        stalls[id].scale = scale;
    }

    function weight(uint256 id) external view returns (uint256) {
        Stall memory stall = stalls[id];
        return stall.scale.weigh(id);
    }

    function setClock(IClock next) external {
        require(msg.sender == owner, "owner");
        clock = next;
    }

    function hour() external view returns (uint256) {
        return clock.hour();
    }
}

interface IWinch {
    function pull() external;
}

interface IValve {
    function drain() external;
}

/* the same record as a stall's, and here it is the owner who writes the first one: the winch of a slip is the app's until its holder
   changes it */
contract Quay {
    struct Slip {
        address holder;
        IWinch winch;
    }

    mapping(uint256 => Slip) public slips;
    /// Anybody offers one, and the owner can put another one in its place: the one that is there can be either's.
    IValve public valve;
    address public immutable owner = msg.sender;

    function lay(uint256 id, address holder, IWinch winch) external {
        require(msg.sender == owner, "owner");
        slips[id] = Slip(holder, winch);
    }

    function change(uint256 id, IWinch winch) external {
        require(slips[id].holder == msg.sender, "holder");
        slips[id].winch = winch;
    }

    function offer(IValve next) external {
        valve = next;
    }

    function setValve(IValve next) external {
        require(msg.sender == owner, "owner");
        valve = next;
    }

    function drain() external {
        valve.drain();
    }

    function pull(uint256 id) external {
        slips[id].winch.pull();
    }
}

interface IBell {
    function strike() external;
}

interface IRope {
    function tie() external;
}

interface IHorn {
    function blow() external;
}

/* three places nobody holds a key to: anybody hangs a bell and ties a rope, and the horn is the one the harbour was built with */
contract Mole {
    struct Post {
        uint256 since;
        IRope rope;
    }

    mapping(uint256 => IBell) public bells;
    mapping(uint256 => Post) public posts;
    IHorn public horn;

    constructor(IHorn first) {
        horn = first;
    }

    function hang(uint256 id, IBell bell) external {
        bells[id] = bell;
    }

    function moor(uint256 id, IRope rope) external {
        Post storage post = posts[id];
        post.since = block.timestamp;
        post.rope = rope;
    }

    function warn(uint256 id) external {
        bells[id].strike();
        posts[id].rope.tie();
        horn.blow();
    }
}

/* anybody creates a kiosk and brings its lamp; the gauge of every kiosk is the shop's own */
contract Kiosk {
    ILamp public immutable lamp;
    IGauge public immutable gauge;

    constructor(ILamp lamp_, IGauge gauge_) {
        lamp = lamp_;
        gauge = gauge_;
    }

    function open() external view returns (bool) {
        return lamp.lit() && gauge.level() > 0;
    }
}

contract KioskShop {
    IGauge internal immutable level;

    constructor(IGauge level_) {
        level = level_;
    }

    function create(ILamp lamp) external returns (Kiosk) {
        return new Kiosk(lamp, level);
    }
}

/* two interfaces made of a token's and of something more: the first library holds the contract, the second holds another token */
contract Pilotage {
    IPilot internal immutable pilot;
    IEscort internal immutable tug;

    constructor(IPilot pilot_, IEscort tug_) {
        pilot = pilot_;
        tug = tug_;
    }

    function enter(uint256 ship) external {
        pilot.lead(ship);
        tug.escort(ship);
    }
}

/* the pool's interface out of a library that only declares it */
contract Ferry {
    IPier public immutable landing;

    constructor(IPier landing_) {
        landing = landing_;
    }

    function land(uint256 berth) external returns (uint256) {
        return landing.leave(berth);
    }
}
