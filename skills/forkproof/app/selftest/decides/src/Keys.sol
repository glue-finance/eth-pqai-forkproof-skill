// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// What a key can really do, on cases that come in pairs: one where the automatic answer is right, and one that looks
// the same and is dangerous. Every contract is small and invented for this test.

interface ICoin {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

interface IPainter {
    function paint(uint256 id) external view returns (string memory);
}

interface INotified {
    function told(address who, uint256 amount) external;
}

abstract contract Owned {
    address public owner;

    error NotOwner();

    constructor() {
        owner = msg.sender;
    }

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }
}

// ── a picture: the values are read only by a view that hands back text ──
contract Gallery is Owned {
    string public label;
    IPainter public painter;

    function setLabel(string calldata next) external onlyOwner {
        label = next;
    }

    function setPainter(IPainter next) external onlyOwner {
        painter = next;
    }

    function tokenURI(uint256 id) external view returns (string memory) {
        return string.concat(label, painter.paint(id));
    }
}

// ── looks the same: the value is read only by a view, but the view hands back a number others may pay on ──
contract Quoted is Owned {
    uint256 public rate;

    function setRate(uint256 next) external onlyOwner {
        rate = next;
    }

    function price(uint256 amount) external view returns (uint256) {
        return amount * rate / 1e18;
    }
}

// ── a split of the app's own income: the fee is a fixed part of the amount, the key decides how the fee is shared ──
contract Shared is Owned {
    uint256 internal constant FEE = 50;              // 0.5% of 10,000
    uint256 internal constant SCALE = 10_000;
    ICoin public immutable coin;
    address public team;
    uint256 public teamShare = 5_000;                // of the fee
    uint256 public rewards;                          // the pile the rest of the fee goes on
    mapping(address => uint256) public held;

    error BadShare();

    constructor(ICoin coin_) {
        coin = coin_;
        team = msg.sender;
    }

    function setTeamShare(uint256 next) external onlyOwner {
        if (next < 5_000 || next > SCALE) revert BadShare();
        teamShare = next;
    }

    function setTeam(address next) external onlyOwner {
        team = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 fee = amount * FEE / SCALE;
        _share(fee);
        held[msg.sender] += amount - fee;
    }

    function _share(uint256 fee) internal {
        uint256 toTeam = fee * teamShare / SCALE;
        coin.transfer(team, toTeam);
        rewards += fee - toTeam;
    }
}

// ── looks the same: the "share" is also taken out of what the user is given ──
contract SharedWrong is Owned {
    uint256 internal constant FEE = 50;
    uint256 internal constant SCALE = 10_000;
    ICoin public immutable coin;
    address public team;
    uint256 public teamShare = 5_000;
    uint256 public rewards;
    mapping(address => uint256) public held;

    error BadShare();

    constructor(ICoin coin_) {
        coin = coin_;
        team = msg.sender;
    }

    function setTeamShare(uint256 next) external onlyOwner {
        if (next < 5_000 || next > SCALE) revert BadShare();
        teamShare = next;
    }

    function put(uint256 amount) external {
        coin.transferFrom(msg.sender, address(this), amount);
        uint256 fee = amount * FEE / SCALE;
        uint256 toTeam = fee * teamShare / SCALE;
        coin.transfer(team, toTeam);
        rewards += fee - toTeam;
        held[msg.sender] += amount - fee - toTeam;   // the user is given less when the team's share grows
    }
}

// ── a fee on the user with a limit in the code; and two that look the same without one ──
contract Charged is Owned {
    uint256 public bps;                              // at most 5%: the refusal below
    uint256 public loose;                            // no refusal bounds it
    uint256 public capped;                           // bounded by `ceiling`, which the same key moves
    uint256 public ceiling = 500;
    ICoin public immutable coin;
    address public immutable till;

    error TooMuch();

    constructor(ICoin coin_) {
        coin = coin_;
        till = msg.sender;
    }

    function setBps(uint256 next) external onlyOwner {
        if (next > 500) revert TooMuch();
        bps = next;
    }

    function setLoose(uint256 next) external onlyOwner {
        loose = next;
    }

    function setCeiling(uint256 next) external onlyOwner {
        ceiling = next;
    }

    function setCapped(uint256 next) external onlyOwner {
        if (next > ceiling) revert TooMuch();
        capped = next;
    }

    function pay(uint256 amount) external {
        uint256 cut = amount * bps / 10_000;
        coin.transferFrom(msg.sender, till, cut);
        coin.transfer(msg.sender, amount - cut);
    }

    function payLoose(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * loose / 10_000);
    }

    function payCapped(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * capped / 10_000);
    }
}

// ── a right given up; and a switch that looks the same and stops users ──
contract Frozen is Owned {
    bool public sealed_;                             // only stops the key's own setter
    bool public halted;                              // stops a user's way out
    uint256 public note;
    mapping(address => uint256) public held;

    error Sealed();
    error Halted();

    function seal() external onlyOwner {
        sealed_ = true;
    }

    function setNote(uint256 next) external onlyOwner {
        if (sealed_) revert Sealed();
        note = next;
    }

    function halt(bool on) external onlyOwner {
        halted = on;
    }

    function put() external payable {
        held[msg.sender] += msg.value;
    }

    function take(uint256 amount) external {
        if (halted) revert Halted();
        held[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}

// ── code a key chooses, run inside a user's call: once caught, once not ──
contract Hooked is Owned {
    INotified public caught;                         // its failure is caught: the user's call goes on
    INotified public bare;                           // its failure is the user's failure
    mapping(address => uint256) public held;

    error Set();

    function setCaught(INotified next) external onlyOwner {
        if (address(caught) != address(0)) revert Set();
        caught = next;
    }

    function setBare(INotified next) external onlyOwner {
        bare = next;
    }

    function put() external payable {
        held[msg.sender] += msg.value;
        try caught.told(msg.sender, msg.value) {} catch {}
    }

    function take(uint256 amount) external {
        held[msg.sender] -= amount;
        bare.told(msg.sender, amount);
        payable(msg.sender).transfer(amount);
    }
}

// ── a key that names the next key: the first has every power of the second ──
contract Stepped {
    address public owner;
    address public pending;
    string public label;

    error No();

    constructor() {
        owner = msg.sender;
    }

    function offer(address next) external {
        if (msg.sender != owner) revert No();
        pending = next;
    }

    function accept() external {
        if (msg.sender != pending) revert No();
        owner = msg.sender;
        pending = address(0);
    }

    function setLabel(string calldata next) external {
        if (msg.sender != owner) revert No();
        label = next;
    }

    function sweep(address payable to, uint256 amount) external {
        if (msg.sender != owner) revert No();
        to.transfer(amount);
    }

    function name() external view returns (string memory) {
        return label;
    }

    receive() external payable {}
}

// ── the value is read where the reader has to work for it ──
struct Terms {
    uint64 cut;
    uint64 spare;
    address till;
}

contract Books {
    Terms internal terms;                            // read through a pointer and through a copy in memory
    uint256 internal packed;                         // two numbers in one word
    address public owner;

    constructor() {
        owner = msg.sender;
    }

    function _only() internal view {
        require(msg.sender == owner, "no");
    }

    function setCut(uint64 next) external {
        _only();
        require(next <= 1_000, "too much");
        terms.cut = next;
    }

    function setPacked(uint128 low, uint128 high) external {
        _only();
        packed = uint256(low) | (uint256(high) << 128);
    }

    function cutOf() public view returns (uint256) {
        Terms storage t = terms;
        return t.cut;
    }

    function low() public view returns (uint256) {
        return uint128(packed);
    }

    function takeByPointer(uint256 amount) external {
        payable(msg.sender).transfer(amount - amount * cutOf() / 10_000);
    }

    function takeByCopy(uint256 amount) external {
        Terms memory t = terms;
        payable(msg.sender).transfer(amount - amount * t.cut / 10_000);
    }

    function takeByWord(uint256 amount) external {
        payable(msg.sender).transfer(amount - amount * low() / 10_000);
    }

    receive() external payable {}
}

// the value is kept in one contract and read by another of the project
contract Desk {
    Books2 public immutable books;

    constructor(Books2 books_) {
        books = books_;
    }

    function take(uint256 amount) external {
        payable(msg.sender).transfer(amount - amount * books.cut() / 10_000);
    }

    receive() external payable {}
}

contract Books2 is Owned {
    uint256 public cut;

    function setCut(uint256 next) external onlyOwner {
        cut = next;
    }
}

// the value is stored and loaded in assembly at a slot no declaration names: the reader must say so, not "fine"
contract Hidden is Owned {
    bytes32 internal constant SLOT = keccak256("hidden.cut");

    function setCut(uint256 next) external onlyOwner {
        bytes32 slot = SLOT;
        assembly {
            sstore(slot, next)
        }
    }

    function take(uint256 amount) external {
        bytes32 slot = SLOT;
        uint256 cut;
        assembly {
            cut := sload(slot)
        }
        payable(msg.sender).transfer(amount - amount * cut / 10_000);
    }

    receive() external payable {}
}

// ── a key that moves value, and one that makes new units ──
contract Vaulted is Owned {
    mapping(address => uint256) public balanceOf;
    uint256 public totalSupply;

    function rescue(ICoin coin, address to, uint256 amount) external onlyOwner {
        coin.transfer(to, amount);
    }

    function issue(address to, uint256 amount) external onlyOwner {
        balanceOf[to] += amount;
        totalSupply += amount;
    }
}
