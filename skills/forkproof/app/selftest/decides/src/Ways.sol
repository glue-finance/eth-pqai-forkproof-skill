// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one question: can a person get out with no website, with every argument read on the chain?
   Each case that is placed has a neighbour that looks the same and is not. */

/// PLACED: an amount with a public function that shows it, an address to pay, a time, a yes or no.
contract Till {
    mapping(address => uint256) public heldBy;

    event Left(address indexed who, uint256 amount);

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount, address to, uint256 deadline, bool loud) external {
        require(block.timestamp <= deadline, "late");
        heldBy[msg.sender] -= amount;
        if (loud) emit Left(msg.sender, amount);
        payable(to).transfer(amount);
    }
}

/// PLACED: the number of a ticket is told by the event of the call that makes it, under the holder's own address.
contract Tickets {
    struct Ticket {
        address holder;
        uint96 worth;
    }

    uint256 private _last;
    mapping(uint256 => Ticket) private _tickets;

    event Bought(uint256 indexed id, address indexed holder, uint256 worth);

    function buy() external payable returns (uint256 id) {
        id = ++_last;
        _tickets[id] = Ticket(msg.sender, uint96(msg.value));
        emit Bought(id, msg.sender, msg.value);
    }

    function redeem(uint256 id, address to) external {
        Ticket memory t = _tickets[id];
        require(t.holder == msg.sender, "not yours");
        delete _tickets[id];
        payable(to).transfer(t.worth);
    }
}

/// DANGEROUS: the same tickets, and the event does not say the number.
contract QuietTickets {
    uint256 private _last;
    mapping(uint256 => address) private _holder;
    mapping(uint256 => uint256) private _worth;

    event Sold(address indexed holder, uint256 worth);

    function buy() external payable returns (uint256 id) {
        id = ++_last;
        _holder[id] = msg.sender;
        _worth[id] = msg.value;
        emit Sold(msg.sender, msg.value);
    }

    function redeem(uint256 id) external {
        require(_holder[id] == msg.sender, "not yours");
        uint256 worth = _worth[id];
        _worth[id] = 0;
        payable(msg.sender).transfer(worth);
    }
}

/// DANGEROUS: the event says the number, and only when the buyer asks for it.
contract SometimesTickets {
    uint256 private _last;
    mapping(uint256 => address) private _holder;
    mapping(uint256 => uint256) private _worth;

    event Told(uint256 indexed id, address indexed holder);

    function buy(bool loud) external payable returns (uint256 id) {
        id = ++_last;
        _holder[id] = msg.sender;
        _worth[id] = msg.value;
        if (loud) emit Told(id, msg.sender);
    }

    function redeem(uint256 id) external {
        require(_holder[id] == msg.sender, "not yours");
        uint256 worth = _worth[id];
        _worth[id] = 0;
        payable(msg.sender).transfer(worth);
    }
}

/// PLACED: the terms of a market are hashed into its key; the event of a deposit tells the key, a public function the terms.
contract Markets {
    struct Terms {
        address keeper;
        uint256 rate;
    }

    mapping(bytes32 => Terms) public termsOf;
    mapping(bytes32 => mapping(address => uint256)) public shareOf;

    event Opened(bytes32 indexed key, address keeper, uint256 rate);
    event Added(bytes32 indexed key, address indexed who, uint256 amount);

    function open(Terms calldata terms) external {
        bytes32 key = keccak256(abi.encode(terms));
        require(termsOf[key].rate == 0, "open");
        termsOf[key] = terms;
        emit Opened(key, terms.keeper, terms.rate);
    }

    function add(Terms calldata terms) external payable {
        bytes32 key = keccak256(abi.encode(terms));
        require(termsOf[key].rate != 0, "none");
        shareOf[key][msg.sender] += msg.value;
        emit Added(key, msg.sender, msg.value);
    }

    function take(Terms calldata terms, uint256 amount) external {
        bytes32 key = keccak256(abi.encode(terms));
        require(termsOf[key].rate != 0, "none");
        shareOf[key][msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}

/// DANGEROUS: the same terms, and the event carries them as an indexed struct: the log holds only a hash of them.
contract HashedMarkets {
    struct Terms {
        address keeper;
        uint256 rate;
    }

    mapping(bytes32 => mapping(address => uint256)) public shareOf;

    event Added(Terms indexed terms, address indexed who, uint256 amount);

    function put(Terms calldata terms) external payable {
        shareOf[keccak256(abi.encode(terms))][msg.sender] += msg.value;
        emit Added(terms, msg.sender, msg.value);
    }

    function take(Terms calldata terms, uint256 amount) external {
        shareOf[keccak256(abi.encode(terms))][msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}

/// PLACED: three amounts the person chooses, and one line refuses some combinations of them.
contract SplitTill {
    mapping(address => uint256) public heldBy;

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount, uint256 kept, uint256 given, address other) external {
        require(kept + given == amount, "not the whole");
        heldBy[msg.sender] -= amount;
        payable(msg.sender).transfer(kept);
        payable(other).transfer(given);
    }
}

/// PLACED: the payment is made by a function of the contract's own.
contract HelpedTill {
    mapping(address => uint256) public heldBy;

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount) external {
        heldBy[msg.sender] -= amount;
        _pay(msg.sender, amount);
    }

    function _pay(address to, uint256 amount) internal {
        payable(to).transfer(amount);
    }
}

/// DANGEROUS: the way out asks for a signature the project's server makes.
contract SignedTill {
    address public immutable signer;
    mapping(address => uint256) public heldBy;

    constructor(address s) {
        signer = s;
    }

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount, uint8 v, bytes32 r, bytes32 s) external {
        bytes32 digest = keccak256(abi.encode(address(this), msg.sender, amount));
        require(ecrecover(digest, v, r, s) == signer, "not signed");
        heldBy[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}

/// DANGEROUS: the way out asks for a proof against a stored root, and no event carries the list behind it.
contract Drop {
    bytes32 public immutable root;
    mapping(address => bool) public taken;

    constructor(bytes32 r) payable {
        root = r;
    }

    function claim(uint256 amount, bytes32[] calldata proof) external {
        require(!taken[msg.sender], "taken");
        bytes32 node = keccak256(abi.encode(msg.sender, amount));
        for (uint256 i = 0; i < proof.length; i++) {
            node = node < proof[i] ? keccak256(abi.encode(node, proof[i])) : keccak256(abi.encode(proof[i], node));
        }
        require(node == root, "not in the list");
        taken[msg.sender] = true;
        payable(msg.sender).transfer(amount);
    }
}

interface IGate {
    function right(uint256 amount, uint256 code) external view returns (bool);
    function run(bytes calldata route) external;
}

/// DANGEROUS: another contract says whether a code is right, and a route is worked out by a server.
contract GatedTill {
    IGate public immutable gate;
    mapping(address => uint256) public heldBy;

    constructor(IGate g) {
        gate = g;
    }

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave(uint256 amount, uint256 code) external {
        require(gate.right(amount, code), "wrong code");
        heldBy[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }

    function leaveBy(uint256 amount, bytes calldata route) external {
        heldBy[msg.sender] -= amount;
        gate.run(route);
        payable(msg.sender).transfer(amount);
    }
}

/// PLACED AND NOT: one way out asks for nothing a server makes, the other asks for a signature.
contract TwoWays {
    address public immutable signer;
    mapping(address => uint256) public heldBy;

    constructor(address s) {
        signer = s;
    }

    function put() external payable {
        heldBy[msg.sender] += msg.value;
    }

    function leave() external {
        uint256 amount = heldBy[msg.sender];
        heldBy[msg.sender] = 0;
        payable(msg.sender).transfer(amount);
    }

    function leaveFast(uint256 amount, uint8 v, bytes32 r, bytes32 s) external {
        require(ecrecover(keccak256(abi.encode(msg.sender, amount)), v, r, s) == signer, "not signed");
        heldBy[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}
