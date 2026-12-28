// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/* Fixtures for one address compared with another. `if (asset == feeToken) feeToken.burn(x);`: in that branch the stored
   address IS the token the call is about. Whoever writes it decides whether the branch runs, never which code runs there. */

interface IToken {
    function burn(uint256 amount) external;
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

interface IPing {
    function ping() external;
}

abstract contract SameHeld {
    address internal immutable owner = msg.sender;
    mapping(address => uint256) public held;

    error NotOwner();

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }
}

/// RIGHT: the only token whose code runs is the one the caller brought, and a refusal of its own stops nothing.
contract SameToken is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset == address(feeToken)) {
            try feeToken.burn(amount) {} catch {}
        } else {
            held[asset] += amount;
        }
    }
}

/// HALF: no foreign code comes in, and yet the owner picks the token whose own `burn` runs: named for a token that has none, the
/// calls about that one token stop.
contract SameNamed is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset == address(feeToken)) feeToken.burn(amount);
        else held[asset] += amount;
    }
}

/// RIGHT: the same, and the branch is a function that reads the stored address by itself.
contract SameInside is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset == address(feeToken)) _burn(amount);
        else held[asset] += amount;
    }

    function _burn(uint256 amount) internal {
        held[address(feeToken)] += amount;
        try _token().burn(amount) {} catch {}
    }

    function _token() internal view returns (IToken) {
        return feeToken;
    }
}

/// RIGHT: the other case leaves first.
contract SameEarly is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset != address(feeToken)) {
            held[asset] += amount;
            return;
        }
        try feeToken.burn(amount) {} catch {}
    }
}

/// RIGHT: the stored address is copied to a local, and both places of the comparison are the same value.
contract SameCopied is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        if (amount == 0) return;
        IToken t = feeToken;
        bool same = held[asset] == 0 && asset == address(t);
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (amount != 0 && asset == address(t)) {
            (bool ok, ) = address(t).call(abi.encodeCall(IToken.burn, (same ? amount : amount)));
            if (ok) return;
        }
        held[asset] += amount;
    }
}

/// DANGEROUS: the stored token's code runs in every call, whatever token the call is about.
contract SameAlways is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset != address(feeToken)) held[asset] += amount;
        feeToken.burn(0);
    }
}

/// DANGEROUS: the branch of every OTHER token.
contract SameOther is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset == address(feeToken)) held[asset] += amount;
        else feeToken.burn(0);
    }
}

/// DANGEROUS: one of two conditions is enough, so the comparison may not hold in the branch.
contract SameEither is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        IToken(asset).transferFrom(msg.sender, address(this), amount);
        if (asset == address(feeToken) || amount > 5) feeToken.burn(0);
        else held[asset] += amount;
    }
}

/// DANGEROUS: code outside runs between the comparison and the use, and the owner can store another address there.
contract SameCalled is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        if (asset == address(feeToken)) {
            IPing(msg.sender).ping();
            feeToken.burn(amount);
        } else {
            held[asset] += amount;
        }
    }
}

/// DANGEROUS: the function the branch runs stores another address before it reads it.
contract SameMoved is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    IToken public next;

    function setNext(IToken t) external onlyOwner {
        next = t;
    }

    function take(address asset, uint256 amount) external {
        if (asset == address(feeToken)) _burn(amount);
        else held[asset] += amount;
    }

    function _burn(uint256 amount) internal {
        feeToken = next;
        feeToken.burn(amount);
    }
}

/// DANGEROUS: the other side of the comparison is written by a key as well.
contract SameBoth is SameHeld {
    IToken public feeToken;

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    IToken public second;

    function setSecond(IToken t) external onlyOwner {
        second = t;
    }

    function take(uint256 amount) external {
        if (address(second) == address(feeToken)) feeToken.burn(amount);
        held[msg.sender] += amount;
    }
}

/// DANGEROUS: the same kind of record kept twice: the one that is compared, and the one whose code runs.
contract SameTwins is SameHeld {
    struct Side {
        IToken token;
        uint256 sum;
    }

    Side public left;
    Side public right;

    function setSides(IToken a, IToken b) external onlyOwner {
        left.token = a;
        right.token = b;
    }

    function take(address asset, uint256 amount) external {
        if (asset == address(left.token)) right.token.burn(amount);
        else left.sum += amount;
    }
}

/// DANGEROUS: the token of ANOTHER copy of this contract is compared, and its own token runs.
contract SameCopy is SameHeld {
    IToken public feeToken;
    SameCopy internal immutable other;

    constructor(SameCopy o) {
        other = o;
    }

    function setFeeToken(IToken t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        if (asset == address(other.feeToken())) feeToken.burn(amount);
        else held[asset] += amount;
    }
}

/// DANGEROUS: one bad token of the list stops everybody's claim of every other token.
contract SameList is SameHeld {
    IToken[] public tokens;

    function add(IToken t) external onlyOwner {
        tokens.push(t);
    }

    function claim() external {
        for (uint256 i; i < tokens.length; i++) tokens[i].transferFrom(address(this), msg.sender, held[msg.sender]);
    }
}

interface IPot {
    function take(address token, address to, uint256 amount) external;
}

/// RIGHT: a share of the app's own fee is brought to the app: `token` says which token, `to` who is paid.
contract SameTake is SameHeld {
    IPot internal immutable pot;
    uint256 public share;

    constructor(IPot p) {
        pot = p;
    }

    function setShare(uint256 s) external onlyOwner {
        if (s < 0.5e18 || s > 1e18) revert NotOwner();
        share = s;
    }

    function run(address asset, uint256 fee) external {
        pot.take(asset, address(this), (fee * share) / 1e18);
    }
}

/// DANGEROUS: the same share, and the caller is the one who is paid.
contract SameTakeUser is SameHeld {
    IPot internal immutable pot;
    uint256 public share;

    constructor(IPot p) {
        pot = p;
    }

    function setShare(uint256 s) external onlyOwner {
        if (s < 0.5e18 || s > 1e18) revert NotOwner();
        share = s;
    }

    function run(address asset, uint256 fee) external {
        pot.take(asset, msg.sender, (fee * share) / 1e18);
    }
}

abstract contract Asked is SameHeld {
    function _ask(address feed) internal view returns (bool ok, uint256 got) {
        bytes memory data = abi.encodeWithSignature("count()");
        assembly ("memory-safe") {
            ok := staticcall(gas(), feed, add(data, 0x20), mload(data), 0x00, 0x20)
            if ok { got := mload(0x00) }
        }
    }
}

/// RIGHT: an address that gives no answer counts as zero, and the call goes on.
contract AskedSoft is Asked {
    address public feed;
    uint256 public last;

    function setFeed(address f) external onlyOwner {
        feed = f;
    }

    function note() external {
        (, last) = _ask(feed);
    }
}

/// DANGEROUS: the same question, and the function refuses when there is no answer.
contract AskedHard is Asked {
    address public feed;
    uint256 public last;

    error NoAnswer();

    function setFeed(address f) external onlyOwner {
        feed = f;
    }

    function note() external {
        (bool ok, uint256 got) = _ask(feed);
        if (!ok) revert NoAnswer();
        last = got;
    }
}

/// NOT DECIDED: the block that asks can end the call by itself.
contract AskedOwn is SameHeld {
    address public feed;
    uint256 public last;

    function setFeed(address f) external onlyOwner {
        feed = f;
    }

    function note() external {
        address f = feed;
        uint256 got;
        assembly ("memory-safe") {
            if iszero(staticcall(gas(), f, 0x00, 0x04, 0x00, 0x20)) { revert(0x00, 0x00) }
            got := mload(0x00)
        }
        last = got;
    }
}

interface IJudge {
    function check(bool done) external;
}

/* The yes or no of a call, handed from one function to the next: whether a refusal stops anything is decided by the lines
   that read it, however far they stand from the call. */
library Tell {
    function one(address to, uint256 x) internal returns (bool done) {
        (done, ) = to.call(abi.encodeWithSignature("note(uint256)", x));
    }

    function all(address to, uint256 x) internal returns (bool done) {
        if (to.code.length == 0) return false;
        (bool ok, bytes memory data) = to.call(abi.encodeWithSignature("note(uint256)", x));
        done = ok && data.length == 0;
    }

    function twice(address to, uint256 x) internal returns (bool) {
        return all(to, x);
    }
}

/// RIGHT: a refusal is read, and the call goes on.
contract ToldSoft is SameHeld {
    address public hook;
    uint256 public last;

    function setHook(address h) external onlyOwner {
        hook = h;
    }

    function run(uint256 x) external {
        last = x;
        if (!Tell.one(hook, x)) last = 0;
    }
}

/// DANGEROUS: the same call, and the function refuses when it was refused.
contract ToldHard is SameHeld {
    address public hook;
    uint256 public last;

    error Refused();

    function setHook(address h) external onlyOwner {
        hook = h;
    }

    function run(uint256 x) external {
        last = x;
        if (!Tell.one(hook, x)) revert Refused();
    }
}

/// DANGEROUS: two functions further, and the refusal is the last line of a branch that does something first.
contract ToldFar is SameHeld {
    address public hook;
    uint256 public last;

    error Refused();

    function setHook(address h) external onlyOwner {
        hook = h;
    }

    function run(uint256 x) external {
        bool done = Tell.twice(hook, x);
        if (!done) {
            last = x;
            revert Refused();
        }
    }
}

/// NOT DECIDED: the yes or no is handed to a contract of somebody else.
contract ToldAway is SameHeld {
    IJudge internal immutable judge;
    address public hook;

    constructor(IJudge j) {
        judge = j;
    }

    function setHook(address h) external onlyOwner {
        hook = h;
    }

    function run(uint256 x) external {
        judge.check(Tell.one(hook, x));
    }
}

/// RIGHT: the token of the call compared with the stored one, and a refusal of its own is read by nobody.
contract SameTold is SameHeld {
    address public feeToken;

    function setFeeToken(address t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        if (asset == feeToken) Tell.one(feeToken, amount);
        else held[asset] += amount;
    }
}

/// HALF: the same, and the calls about the token the owner names stop when that token refuses.
contract SameToldHard is SameHeld {
    address public feeToken;

    error Refused();

    function setFeeToken(address t) external onlyOwner {
        feeToken = t;
    }

    function take(address asset, uint256 amount) external {
        if (asset == feeToken) {
            if (!Tell.one(feeToken, amount)) revert Refused();
        } else {
            held[asset] += amount;
        }
    }
}
