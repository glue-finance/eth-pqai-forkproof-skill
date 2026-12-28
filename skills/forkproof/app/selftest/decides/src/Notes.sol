// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one question: does an event say something about a person that the call does not already show?
   Each case that adds nothing has a neighbour that looks the same and does. */

/// ADDS NOTHING: who calls, what the call was given, a constant, and a value a public function returns.
contract PlainNotes {
    uint256 public constant KIND = 3;
    mapping(address => uint256) public heldBy;

    event Put(address indexed who, uint256 amount, uint256 held, uint256 kind);

    function put() external payable {
        heldBy[msg.sender] += msg.value;
        emit Put(msg.sender, msg.value, heldBy[msg.sender], KIND);
    }
}

/// DANGEROUS: the event links the caller to a second address and to a note, both stored, that nothing else shows.
contract LinkedNotes {
    mapping(address => address) private _friend;
    mapping(address => bytes32) private _note;
    bytes32 private immutable _salt;

    event Paid(address indexed who, address friend, bytes32 note, uint256 amount);

    constructor(bytes32 salt) {
        _salt = salt;
    }

    function join(address code, bytes32 note) external {
        _friend[msg.sender] = address(uint160(code) ^ uint160(uint256(_salt)));
        _note[msg.sender] = note ^ _salt;
    }

    function pay() external payable {
        emit Paid(msg.sender, _friend[msg.sender], _note[msg.sender], msg.value);
    }
}

/// DANGEROUS: a public function returns the second address, and only to the keeper.
contract VeiledNotes {
    address public immutable keeper;
    mapping(address => address) private _friend;

    event Sent(address indexed who, address friend, uint256 amount);

    constructor() {
        keeper = msg.sender;
    }

    function join(address code) external {
        _friend[msg.sender] = address(uint160(code) ^ uint160(keeper));
    }

    function friendOf(address who) external view returns (address) {
        require(msg.sender == keeper, "not the keeper");
        return _friend[who];
    }

    function pay() external payable {
        emit Sent(msg.sender, _friend[msg.sender], msg.value);
    }
}

/// ADDS NOTHING: the second address is stored with no public function, and an event said it when it was written.
contract ToldNotes {
    mapping(address => address) private _friend;

    event Joined(address indexed who, address friend);
    event Tipped(address indexed who, address friend, uint256 amount);

    function join(address friend) external {
        _friend[msg.sender] = friend;
        emit Joined(msg.sender, friend);
    }

    function pay() external payable {
        emit Tipped(msg.sender, _friend[msg.sender], msg.value);
    }
}
