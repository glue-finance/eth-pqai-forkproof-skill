// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one question: when a key writes a number that people are charged with, does the code keep that number
   under a limit? A limit counts on the very value it was checked on, and on no other: another field of the same
   struct, a sum of what was given, a value a helper changed after the check are other values.
   Each case that is a limit has a neighbour that looks the same and is none. */

interface ICoin4 {
    function transfer(address to, uint256 amount) external returns (bool);
}

struct FeeOpts {
    uint256 small;
    uint256 big;
}

struct FeeRules {
    uint64 tax;
    uint64 share;
    uint64 cut;
    uint64 extra;
}

abstract contract FeeDesk {
    address public immutable warden = msg.sender;
    ICoin4 public immutable coin4;
    mapping(address => uint256) public kept4;

    constructor(ICoin4 coin_) {
        coin4 = coin_;
    }

    modifier onlyWarden() {
        require(msg.sender == warden, "not the warden");
        _;
    }

    function put(uint256 amount) external {
        kept4[msg.sender] += amount;
    }

    function _pay(uint256 amount, uint256 rate) internal {
        kept4[msg.sender] -= amount;
        uint256 cut = amount * rate / 10_000;
        coin4.transfer(warden, cut);
        coin4.transfer(msg.sender, amount - cut);
    }
}

/// RIGHT: the limit is checked in one helper and the value is written in another, on the same field of the struct.
/// DANGEROUS, in the same contract: the other field of that struct is written beside it, and no line checks it.
contract FeeSplit is FeeDesk {
    uint256 public fee;
    uint256 public other;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(FeeOpts calldata o) external onlyWarden {
        _check(o);
        _write(o);
    }

    function _check(FeeOpts calldata o) private pure {
        if (o.small > 500) revert();
    }

    function _write(FeeOpts calldata o) private {
        fee = o.small;
        other = o.big;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }

    function leaveOther(uint256 amount) external {
        _pay(amount, other);
    }
}

/// DANGEROUS: the two fields are handed on apart. The limit is checked on the first and the second is stored.
contract FeeCrossed is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(FeeOpts calldata o) external onlyWarden {
        _mid(o.small, o.big);
    }

    function _mid(uint256 a, uint256 b) internal {
        require(a <= 500, "high");
        _store(b);
    }

    function _store(uint256 v) internal {
        fee = v;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// RIGHT: zero, or inside a band, checked by the function that hands the value back.
contract FeeBanded is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f) external onlyWarden {
        fee = _terms(f);
    }

    function _terms(uint256 f) private pure returns (uint256) {
        if (f != 0 && (f < 10 || f > 500)) revert();
        return f;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// DANGEROUS: the same shape, and the first half of the condition is a flag the caller gives: without it nothing is refused.
contract FeeBandedLoose is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f, bool strict) external onlyWarden {
        if (strict && f > 500) revert();
        fee = f;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// DANGEROUS: the helper hands back early for some calls, so its refusal proves nothing about the value.
contract FeeEarly is FeeDesk {
    uint256 public fee;
    bool public loose;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f) external onlyWarden {
        _check(f);
        fee = f;
    }

    function setLoose(bool l) external onlyWarden {
        loose = l;
    }

    function _check(uint256 f) private view {
        if (loose) return;
        if (f > 500) revert();
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// DANGEROUS: the helper is asked inside a condition, after a flag: it did not always run.
contract FeeAsked is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f, bool strict) external onlyWarden {
        if (strict && _ok(f)) {
            fee = 1;
        }
        fee = f;
    }

    function _ok(uint256 f) private pure returns (bool) {
        require(f <= 500, "high");
        return true;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// DANGEROUS: the helper has a modifier that can skip its body.
contract FeeSkipped is FeeDesk {
    uint256 public fee;
    bool public on;

    constructor(ICoin4 c) FeeDesk(c) {}

    modifier whenOn() {
        if (on) {
            _;
        }
    }

    function flip() external onlyWarden {
        on = !on;
    }

    function set(uint256 f) external onlyWarden {
        _check(f);
        fee = f;
    }

    function _check(uint256 f) private view whenOn {
        require(f <= 500, "high");
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// DANGEROUS: what is given is ADDED at each call. Each addition is under a limit, and the sum has none.
contract FeeAdded is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function raise(uint256 by) external onlyWarden {
        require(by <= 5, "high");
        fee += by;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// NOT DECIDED: a struct kept in memory is checked, then changed by the helper it is handed to.
contract FeeMemo is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(FeeRules memory r) external onlyWarden {
        require(r.tax <= 500, "high");
        _twist(r);
        fee = r.tax;
    }

    function _twist(FeeRules memory r) private pure {
        r.tax = r.tax * 20;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// RIGHT: a sum of unsigned amounts kept under a number keeps each of them under it.
/// DANGEROUS, in the same contract: a field of the struct that is no part of the sum.
contract FeeSums is FeeDesk {
    FeeRules public rules;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(FeeRules calldata r) external onlyWarden {
        if (uint256(r.tax) + r.share > 500) revert();
        rules = r;
    }

    function leaveTax(uint256 amount) external {
        _pay(amount, rules.tax);
    }

    function leaveShare(uint256 amount) external {
        _pay(amount, rules.share);
    }

    function leaveExtra(uint256 amount) external {
        _pay(amount, rules.extra);
    }
}

/// NOT DECIDED: the same sum, and one part of it is cut to a smaller type first: the sum says nothing of that part.
contract FeeSumsCut is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(FeeRules calldata r) external onlyWarden {
        if (uint256(uint8(r.tax)) + r.share > 500) revert();
        fee = r.tax;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }
}

/// DANGEROUS: only a lowest value is kept. NOT DECIDED, beside it: a product nobody can read as a limit.
contract FeeLow is FeeDesk {
    uint256 public fee;
    uint256 public rate;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f) external onlyWarden {
        require(f != 0, "zero");
        fee = f;
    }

    function setRate(uint256 r, uint256 k) external onlyWarden {
        require(r * k <= 1e6, "high");
        rate = r;
    }

    function leave(uint256 amount) external {
        _pay(amount, fee);
    }

    function leaveRate(uint256 amount) external {
        _pay(amount, rate);
    }
}

/// NOT DECIDED: a list of fees, each checked inside a loop.
contract FeeListed is FeeDesk {
    mapping(uint256 => uint256) public fees;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256[] calldata fs) external onlyWarden {
        for (uint256 i; i < fs.length; ++i) {
            require(fs[i] <= 500, "high");
            fees[i] = fs[i];
        }
    }

    function leave(uint256 amount, uint256 i) external {
        _pay(amount, fees[i]);
    }
}

/// NOT DECIDED, never "can stop a way out": an amount worked out from the fee is compared with a floor the caller gives.
contract FeeFloored is FeeDesk {
    uint256 public fee;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f) external onlyWarden {
        require(f <= 500, "high");
        fee = f;
    }

    function leave(uint256 amount, uint256 least) external {
        kept4[msg.sender] -= amount;
        uint256 cut = amount * fee / 10_000;
        uint256 out = amount - cut;
        require(out >= least, "floor");
        coin4.transfer(warden, cut);
        coin4.transfer(msg.sender, out);
    }
}

/// DANGEROUS: the stored wait stands in the refusal itself: read there, copied to a local, or read by a small view.
contract FeeWaited is FeeDesk {
    uint256 public wait;
    uint256 public wait2;
    uint256 public wait3;
    mapping(address => uint256) public since;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 w) external onlyWarden {
        wait = w;
    }

    function set2(uint256 w) external onlyWarden {
        wait2 = w;
    }

    function set3(uint256 w) external onlyWarden {
        wait3 = w;
    }

    function enter(uint256 amount) external {
        kept4[msg.sender] += amount;
        since[msg.sender] = block.timestamp;
    }

    function _due(address who) private view returns (bool) {
        return block.timestamp >= since[who] + wait3;
    }

    function leave(uint256 amount) external {
        require(block.timestamp >= since[msg.sender] + wait, "wait");
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }

    function leave2(uint256 amount) external {
        uint256 w = wait2;
        require(block.timestamp >= since[msg.sender] + w, "wait");
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }

    function leave3(uint256 amount) external {
        require(_due(msg.sender), "wait");
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }
}

/// DANGEROUS: the stored time is handed to a modifier, and the modifier refuses on what it was handed.
contract FeeTimed is FeeDesk {
    uint256 public validAt;

    constructor(ICoin4 c) FeeDesk(c) {}

    modifier afterTime(uint256 at) {
        require(block.timestamp >= at, "early");
        _;
    }

    function set(uint256 at) external onlyWarden {
        validAt = at;
    }

    function leave(uint256 amount) external afterTime(validAt) {
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }
}

/// NOT DECIDED: the fee only changes how much is put on a pile and how high a mark is set. People's calls take from the
/// pile and are held under the mark: neither the fee nor a copy of it stands in those two lines.
contract FeePiled is FeeDesk {
    uint256 public fee;
    uint256 public pile;
    uint256 public mark;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f) external onlyWarden {
        require(f <= 500, "high");
        fee = f;
    }

    function _scaled(uint256 amount) private view returns (uint256) {
        return (amount * fee + 9_999) / 10_000;
    }

    function fill(uint256 amount) external {
        pile += _scaled(amount);
        mark = _scaled(amount) + 1;
    }

    function draw(uint256 amount) external {
        pile -= amount;
        coin4.transfer(msg.sender, amount);
    }

    function draw2(uint256 amount) external {
        require(amount <= mark, "mark");
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }
}

/// DANGEROUS: the same shape, but the stored value itself is copied to the pile and to the mark: its setter chooses what
/// people's calls take from and what they are held under.
contract FeePiledSet is FeeDesk {
    uint256 public room;
    uint256 public room2;
    uint256 public pile;
    uint256 public mark;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 r) external onlyWarden {
        room = r;
    }

    function set2(uint256 r) external onlyWarden {
        room2 = r;
    }

    function fill() external {
        pile = room;
        mark = room2;
    }

    function draw(uint256 amount) external {
        pile -= amount;
        coin4.transfer(msg.sender, amount);
    }

    function draw2(uint256 amount) external {
        require(amount <= mark, "mark");
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }
}

/// DANGEROUS: the stored value is itself the amount taken out of what a person keeps, here and through a helper it is
/// handed to: a value above what the person keeps makes the call refuse.
contract FeeFlat is FeeDesk {
    uint256 public flat;
    uint256 public flat2;

    constructor(ICoin4 c) FeeDesk(c) {}

    function set(uint256 f) external onlyWarden {
        flat = f;
    }

    function set2(uint256 f) external onlyWarden {
        require(f <= 1e18, "high");
        flat2 = f;
    }

    function _take(address who, uint256 amount) private {
        kept4[who] -= amount;
    }

    function leave(uint256 amount) external {
        kept4[msg.sender] -= flat;
        kept4[msg.sender] -= amount;
        coin4.transfer(msg.sender, amount);
    }

    function leave2(uint256 amount) external {
        _take(msg.sender, flat2);
        _take(msg.sender, amount);
        coin4.transfer(msg.sender, amount);
    }
}
