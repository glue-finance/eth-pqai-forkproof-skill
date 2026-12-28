// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Annex, Till, IGate, IPost, NotYours} from "../src/Till.sol";
import {Post} from "../lib/tools/Tools.sol";

interface Vm {
    function expectRevert(bytes4 what) external;
    function expectRevert() external;
    function expectEmit() external;
    function prank(address who) external;
    function skip(bool yes) external;
    function etch(address at, bytes calldata code) external;
    function mockCall(address at, bytes calldata data, bytes calldata answer) external;
    function deal(address who, uint256 n) external;
}

/// The other contract the till asks. It refuses with an error of the same name as one of the till's own.
contract Gate is IGate {
    bool public refuses;
    bool public noteFails;
    address public again;

    function set(bool refuses_, bool noteFails_, address again_) external {
        refuses = refuses_;
        noteFails = noteFails_;
        again = again_;
    }

    function check(address) external {
        if (refuses) revert NotYours();
        if (again != address(0)) {
            address to = again;
            again = address(0);
            Till(payable(to)).onPaid(5);
        }
    }

    function note(uint256) external view {
        require(!noteFails);
    }

    function count(uint256) external {}
}

/// A contract of the tests that calls the till for them.
contract Hand {
    function put(Till till, uint256 n) external returns (bytes4 got) {
        try till.put(n) {} catch (bytes memory why) {
            got = bytes4(why);
        }
    }

    function putHard(Till till, uint256 n) external {
        till.put(n);
    }
}

abstract contract World {
    event Put(address who, uint256 n);
    event Taken(address who, uint256 n);
    event Shut();
    event Coin(uint256 n);

    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    address constant ann = address(0xa11);
    Gate gate;
    Post post;
    Till till;
    Annex annex;
    Hand hand;

    function setUp() public virtual {
        gate = new Gate();
        post = new Post();
        till = new Till(gate, IPost(address(post)));
        annex = new Annex();
        hand = new Hand();
        till.put(100);
    }
}
