// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {Chaired} from "../lib/bases/Bases.sol";

/* Who may call, when the code does not compare the caller with one stored address.

   Three things look alike and are not:
     a role      a key decides who the caller may be (a list the key fills, a modifier that asks about the caller)
     one's own   the caller names its own account, or the thing it opened itself, in an argument: everybody may call,
                 each under its own name, and the people an account let in itself come with it
     nobody      a modifier named like a role that only looks at the state

   Each contract below is one case where the automatic answer is right, or one that looks the same and is dangerous. */

interface ICoin3 {
    function transfer(address to, uint256 amount) external returns (bool);
}

interface IVetting {
    function ok(address who) external view returns (bool);
}

// ── a modifier named like a role ──

/// RIGHT: `onlyWhenOpen` looks at a stored switch and at nobody who calls. Anybody may call `bump`.
contract OpenDoor {
    bool public opened;
    uint256 public count;

    modifier onlyWhenOpen() {
        require(opened, "shut");
        _;
    }

    function open() external {
        opened = true;
    }

    function bump() external onlyWhenOpen {
        count += 1;
    }
}

/// DANGEROUS: the modifier asks another contract about the caller. What that contract answers is not read: a role.
contract VettedDoor {
    IVetting public immutable vetting;
    uint256 public count;

    constructor(IVetting vetting_) {
        vetting = vetting_;
    }

    modifier onlyVetted() {
        require(vetting.ok(msg.sender), "no");
        _;
    }

    function bump() external onlyVetted {
        count += 1;
    }
}

/// DANGEROUS: the modifier is a dependency's, and it lets one address in: a role.
contract ChairDoor is Chaired {
    uint256 public count;

    function bump() external onlyChair {
        count += 1;
    }
}

// ── a stored list read at the caller ──

/// DANGEROUS: a key fills the list. The people on it are a role the key hands out, and one of their calls pays out.
contract Keepers {
    address public immutable owner;
    ICoin3 public immutable coin;
    mapping(address => bool) public isKeeper;

    constructor(ICoin3 coin_) {
        owner = msg.sender;
        coin = coin_;
    }

    function setKeeper(address who, bool on) external {
        require(msg.sender == owner, "owner");
        isKeeper[who] = on;
    }

    function sweep(address to, uint256 amount) external {
        require(isKeeper[msg.sender], "keeper");
        coin.transfer(to, amount);
    }
}

/// RIGHT: anybody puts itself on the list. It names nobody.
contract Joiners {
    uint256 public count;
    mapping(address => bool) public joined;

    function join() external {
        joined[msg.sender] = true;
    }

    function bump() external {
        require(joined[msg.sender], "join first");
        count += 1;
    }
}

/// DANGEROUS: the list is filled when the contract is deployed, and the code does not say who is on it.
contract Seated {
    uint256 public count;
    mapping(address => bool) public seated;

    constructor(address first) {
        seated[first] = true;
    }

    function bump() external {
        require(seated[msg.sender], "no seat");
        count += 1;
    }
}

/// DANGEROUS: anybody may write a row for any address, after a check this reader does not follow.
contract Sponsored {
    uint256 public count;
    mapping(address => bool) public sponsored;

    function sponsor(address who) external payable {
        require(msg.value == 1 ether, "price");
        sponsored[who] = true;
    }

    function bump() external {
        require(sponsored[msg.sender], "no sponsor");
        count += 1;
    }
}

/// DANGEROUS: the same list, kept as a rank in a row and written through a pointer by a key.
contract Ranked {
    struct Seat {
        uint8 rank;
        uint64 since;
    }

    address public immutable owner = msg.sender;
    uint256 public count;
    mapping(address => Seat) internal seats;

    function seat(address who, uint8 rank) external {
        require(msg.sender == owner, "owner");
        Seat storage s = seats[who];
        s.rank = rank;
    }

    function bump() external {
        Seat storage s = seats[msg.sender];
        require(s.rank != 0, "no rank");
        count += 1;
    }
}

// ── the caller names its own account ──

/// RIGHT: the caller is its own account, or somebody that account let in itself, by a call or by a signature.
contract Accounts {
    ICoin3 public immutable coin;
    mapping(address => uint256) public held;
    mapping(address => mapping(address => bool)) public isAuthorized;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function setAuthorization(address who, bool on) external {
        isAuthorized[msg.sender][who] = on;
    }

    function setAuthorizationWithSig(address account, address who, bool on, uint8 v, bytes32 r, bytes32 s) external {
        address signer = ecrecover(keccak256(abi.encode(account, who, on)), v, r, s);
        require(signer != address(0) && account == signer, "signature");
        isAuthorized[account][who] = on;
    }

    function _isSenderAuthorized(address onBehalf) internal view returns (bool) {
        return msg.sender == onBehalf || isAuthorized[onBehalf][msg.sender];
    }

    function withdraw(uint256 amount, address onBehalf, address to) external {
        require(_isSenderAuthorized(onBehalf), "no");
        held[onBehalf] -= amount;
        coin.transfer(to, amount);
    }

    function leave(uint256 amount, address onBehalf) external {
        require(msg.sender == onBehalf, "no");
        held[onBehalf] -= amount;
        coin.transfer(onBehalf, amount);
    }
}

/// DANGEROUS: the same lines, and a key writes the list for any account: the key lets itself into everybody's account.
contract AccountsKeyed {
    address public immutable owner;
    ICoin3 public immutable coin;
    mapping(address => uint256) public held;
    mapping(address => mapping(address => bool)) public isAuthorized;

    constructor(ICoin3 coin_) {
        owner = msg.sender;
        coin = coin_;
    }

    function setAuthorizationFor(address account, address who, bool on) external {
        require(msg.sender == owner, "owner");
        isAuthorized[account][who] = on;
    }

    function _isSenderAuthorized(address onBehalf) internal view returns (bool) {
        return msg.sender == onBehalf || isAuthorized[onBehalf][msg.sender];
    }

    function withdraw(uint256 amount, address onBehalf, address to) external {
        require(_isSenderAuthorized(onBehalf), "no");
        held[onBehalf] -= amount;
        coin.transfer(to, amount);
    }
}

/// DANGEROUS: the caller names itself, and the same condition has another way through that the reader does not follow.
contract AccountsVetted {
    IVetting public immutable vetting;
    mapping(address => uint256) public held;

    constructor(IVetting vetting_) {
        vetting = vetting_;
    }

    function withdraw(uint256 amount, address onBehalf) external {
        require(msg.sender == onBehalf || vetting.ok(msg.sender), "no");
        held[onBehalf] -= amount;
    }
}

/// DANGEROUS: the caller names itself, and that name must be one stored address as well: only that address gets through.
contract AccountsOne {
    address public immutable admin = msg.sender;
    uint256 public count;

    function here(address onBehalf) external {
        require(msg.sender == onBehalf, "no");
        require(onBehalf == admin, "no");
        count += 1;
    }

    function there(address onBehalf) external {
        require(msg.sender == onBehalf, "no");
        _mustBeAdmin(onBehalf);
        count += 1;
    }

    function rewritten(address onBehalf) external {
        onBehalf = admin;
        require(msg.sender == onBehalf, "no");
        count += 1;
    }

    function _mustBeAdmin(address who) internal view {
        require(who == admin, "no");
    }
}

// ── the caller names the thing it opened itself ──

struct MarketKey {
    address base;
    address quote;
    address hooks;
}

/// RIGHT: anybody opens a market and names its own contract in it. That contract alone sets the market's fee, and
/// whoever trades there pays it. The setting belongs to whoever opened that one market, never to the project.
contract Markets2 {
    ICoin3 public immutable coin;
    mapping(bytes32 => uint24) public feeOf;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function setFee(MarketKey memory key, uint24 fee) external {
        if (msg.sender != address(key.hooks)) revert();
        require(fee <= 100_000, "high");
        feeOf[keccak256(abi.encode(key))] = fee;
    }

    function trade(MarketKey memory key, uint256 amount) external {
        uint256 cut = amount * feeOf[keccak256(abi.encode(key))] / 1_000_000;
        coin.transfer(msg.sender, amount - cut);
    }
}

/// DANGEROUS: the same lines, and the contract the caller names must be one stored address too.
contract Markets2One {
    address public immutable vetted = msg.sender;
    mapping(bytes32 => uint24) public feeOf;

    function setFee(MarketKey memory key, uint24 fee) external {
        require(msg.sender == key.hooks, "no");
        require(key.hooks == vetted, "no");
        feeOf[keccak256(abi.encode(key))] = fee;
    }
}

// ── a stored number that amounts are only ever taken out of ──

/// DANGEROUS: a key writes how much each address may take, and the only line that reads it is `-=`: the compiler
/// refuses a call that takes more. The number decides a refusal on a way out.
contract Allowances {
    address public immutable owner = msg.sender;
    ICoin3 public immutable coin;
    mapping(address => uint256) internal allowed;
    mapping(address => uint256) internal allowed2;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function grant(address who, uint256 amount) external {
        require(msg.sender == owner, "owner");
        allowed[who] = amount;
    }

    function grant2(address who, uint256 amount) external {
        require(msg.sender == owner, "owner");
        allowed2[who] = amount;
    }

    function take(uint256 amount) external {
        allowed[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }

    function take2(uint256 amount) external {
        allowed2[msg.sender] = allowed2[msg.sender] - amount;
        coin.transfer(msg.sender, amount);
    }
}

/// DANGEROUS in another way: the key can only ADD to the number, by an amount it chooses. It cannot make a taking
/// fail, and whoever it adds for can take that much more out.
contract AllowancesAdded {
    address public immutable granter = msg.sender;
    ICoin3 public immutable coin;
    mapping(address => uint256) internal allowed3;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function grant3(address who, uint256 amount) external {
        require(msg.sender == granter, "granter");
        allowed3[who] += amount;
    }

    function take3(uint256 amount) external {
        allowed3[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

/// NOT DECIDED: the key's call adds an amount the code works out, to one fixed address. Whether that amount is the
/// app's own is not followed, and the line says so.
contract AllowancesWorked {
    address public immutable granter = msg.sender;
    address public immutable till = msg.sender;
    ICoin3 public immutable coin;
    uint256 public waiting;
    mapping(address => uint256) internal allowed4;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function put(uint256 amount) external {
        waiting += amount;
    }

    function settle() external {
        require(msg.sender == granter, "granter");
        allowed4[till] += waiting / 100;
    }

    function take4(uint256 amount) external {
        allowed4[msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

/// RIGHT: the same key and the same write, and no line takes anything out of the number: it changes nothing.
contract AllowancesUnread {
    address public immutable owner = msg.sender;
    mapping(address => uint256) internal noted;

    function note(address who, uint256 amount) external {
        require(msg.sender == owner, "owner");
        noted[who] = amount;
    }
}

// ── a write through a pointer that the contracts fill in two ways ──

library Sheets {
    struct Sheet {
        uint24 fee;
        uint128 size;
    }

    function setFee(Sheet storage self, uint24 fee) internal {
        self.fee = fee;
    }
}

/// One body writes through a pointer, and two contracts say where it points. The reader must go on with one write for
/// each place: stopping here would leave three answers of the page undecided for the whole project.
abstract contract SheetKeeper {
    using Sheets for Sheets.Sheet;

    function _sheet(bytes32 id) internal view virtual returns (Sheets.Sheet storage);

    function setSheetFee(bytes32 id, uint24 fee) external {
        _sheet(id).setFee(fee);
    }
}

contract SheetsA is SheetKeeper {
    mapping(bytes32 => Sheets.Sheet) internal sheetsA;

    function _sheet(bytes32 id) internal view override returns (Sheets.Sheet storage) {
        return sheetsA[id];
    }
}

contract SheetsB is SheetKeeper {
    mapping(bytes32 => Sheets.Sheet) internal sheetsB;

    function _sheet(bytes32 id) internal view override returns (Sheets.Sheet storage) {
        return sheetsB[id];
    }
}

// ── a fee whose limit is a check this reader cannot read as a number; and one that looks the same, where the check is
//    asked of another argument ──
library Fits {
    /// Each half of the word is under 1,001. Written in assembly, as the checks of packed fee words often are.
    function fits(uint24 self) internal pure returns (bool ok) {
        assembly ("memory-safe") {
            ok := and(lt(and(self, 0xfff), 1001), lt(and(shr(12, self), 0xfff), 1001))
        }
    }
}

contract Packed {
    using Fits for uint24;

    address public immutable keeper;
    ICoin3 public immutable coin;
    uint24 public sized;                             // the setter refuses some values through `fits`: a limit that is not read
    uint24 public unsized;                           // DANGEROUS: the same check, asked of the other argument

    error TooLarge();
    error NotKeeper();

    constructor(ICoin3 coin_) {
        keeper = msg.sender;
        coin = coin_;
    }

    function setSized(uint24 next) external {
        if (msg.sender != keeper) revert NotKeeper();
        if (!next.fits()) revert TooLarge();
        sized = next;
    }

    function setUnsized(uint24 next, uint24 other) external {
        if (msg.sender != keeper) revert NotKeeper();
        if (!other.fits()) revert TooLarge();
        unsized = next;
    }

    uint256 public word;                             // a packed word: its low 24 bits are a fee the setter checks
    uint256 public wordLoose;                        // DANGEROUS: the same packed word, and nothing is checked

    function setWord(uint24 next) external {
        if (msg.sender != keeper) revert NotKeeper();
        if (!next.fits()) revert TooLarge();
        word = (word & ~uint256(0xffffff)) | next;
    }

    function setWordLoose(uint24 next) external {
        if (msg.sender != keeper) revert NotKeeper();
        if (next == 0) revert TooLarge();            // keeps it off zero: no upper limit
        wordLoose = (wordLoose & ~uint256(0xffffff)) | next;
    }

    function payWord(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * (word & 0xffffff) / 1_000_000);
    }

    function payWordLoose(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * (wordLoose & 0xffffff) / 1_000_000);
    }

    function pay(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * sized / 1_000_000);
    }

    function payUnsized(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * unsized / 1_000_000);
    }
}

// ── a refusal written as a call of a helper that never returns; and one that looks the same, whose helper can return ──
library Bail {
    /// Never returns: the assembly block ends in `revert`, and nothing in it returns.
    function out(bytes4 selector) internal pure {
        assembly ("memory-safe") {
            mstore(0, selector)
            revert(0, 0x04)
        }
    }

    /// DANGEROUS: it looks the same, and it returns when `soft` is set.
    function outUnless(bytes4 selector, bool soft) internal pure {
        assembly ("memory-safe") {
            if iszero(soft) {
                mstore(0, selector)
                revert(0, 0x04)
            }
        }
    }
}

contract Bailed {
    using Bail for bytes4;

    error TooMuch();
    error NotKeeper();
    error Shut();

    address public keeper;
    ICoin3 public immutable coin;
    uint256 public fee;                              // at most 5%: the helper that refuses never returns
    uint256 public feeSoft;                          // DANGEROUS: the helper returns when it is told to, so no value is refused
    bool public shut;                                // stops `pay`

    constructor(ICoin3 coin_) {
        keeper = msg.sender;
        coin = coin_;
    }

    function setKeeper(address next) external {
        if (msg.sender != keeper) NotKeeper.selector.out();
        keeper = next;
    }

    function setFee(uint256 next) external {
        if (msg.sender != keeper) NotKeeper.selector.out();
        if (next > 500) TooMuch.selector.out();
        fee = next;
    }

    function setFeeSoft(uint256 next, bool soft) external {
        if (msg.sender != keeper) NotKeeper.selector.out();
        if (next > 500) TooMuch.selector.outUnless(soft);
        feeSoft = next;
    }

    function setShut(bool on) external {
        if (msg.sender != keeper) NotKeeper.selector.out();
        shut = on;
    }

    function pay(uint256 amount) external {
        if (shut) Shut.selector.out();
        coin.transfer(msg.sender, amount - amount * fee / 10_000);
    }

    function paySoft(uint256 amount) external {
        coin.transfer(msg.sender, amount - amount * feeSoft / 10_000);
    }
}

/// DANGEROUS: the helper can return, so the comparison with the caller refuses nobody: anybody can set the flag.
contract BailedSoft {
    using Bail for bytes4;

    error NotKeeper();

    address public immutable keeper;
    bool public shut;

    constructor() {
        keeper = msg.sender;
    }

    function setShutSoft(bool on, bool soft) external {
        if (msg.sender != keeper) NotKeeper.selector.outUnless(soft);
        shut = on;
    }
}

// ── a refusal while a stored time is zero: a key's call that stamps the clock there cannot bring it about; and one that
//    looks the same, whose call stores what it is given ──
contract Stamped {
    address public immutable keeper = msg.sender;
    ICoin3 public immutable coin;
    uint256 public fee;
    mapping(uint256 => uint256) public openedAt;                 // zero until the row is opened
    mapping(uint256 => mapping(address => uint256)) public held;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function open(uint256 id) external {
        require(openedAt[id] == 0, "open");
        openedAt[id] = block.timestamp;
    }

    /// The key's call stamps the clock on the row at any time, and anybody else only a day after the last one: it can never
    /// store zero there.
    function setFee(uint256 id, uint256 next) external {
        require(msg.sender == keeper, "keeper");
        require(next <= 100, "fee");
        _touch(id);
        fee = next;
    }

    function touch(uint256 id) external {
        require(block.timestamp > openedAt[id] + 1 days, "early");
        _touch(id);
    }

    function _touch(uint256 id) internal {
        openedAt[id] = uint128(block.timestamp);
    }

    function put(uint256 id, uint256 amount) external {
        require(openedAt[id] != 0, "closed");
        held[id][msg.sender] += amount;
    }

    function leave(uint256 id, uint256 amount) external {
        require(openedAt[id] != 0, "closed");
        held[id][msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

/// DANGEROUS: the same, and the key's call stores the time it is given: zero closes the row and holds the money in.
contract StampedAt {
    address public immutable keeper = msg.sender;
    ICoin3 public immutable coin;
    mapping(uint256 => uint256) public openedAt2;
    mapping(uint256 => mapping(address => uint256)) public held;

    constructor(ICoin3 coin_) {
        coin = coin_;
    }

    function open(uint256 id) external {
        require(openedAt2[id] == 0, "open");
        openedAt2[id] = block.timestamp;
    }

    function setOpened(uint256 id, uint256 when) external {
        require(msg.sender == keeper, "keeper");
        openedAt2[id] = when;
    }

    function put(uint256 id, uint256 amount) external {
        require(openedAt2[id] != 0, "closed");
        held[id][msg.sender] += amount;
    }

    function leave(uint256 id, uint256 amount) external {
        require(openedAt2[id] != 0, "closed");
        held[id][msg.sender] -= amount;
        coin.transfer(msg.sender, amount);
    }
}

// ── a list a key fills, in rows of a struct; the contract after it keeps a struct of the same name and lets anybody
//    write a row through a pointer that can point at two lists. Each is judged by its own writes alone ──
contract Seats {
    struct Seat {
        bool ok;
        uint64 at;
    }

    address public owner;
    ICoin3 public immutable money;
    mapping(address => Seat) public seats;

    error NotOwner();
    error NotSeated();

    constructor(ICoin3 money_) {
        money = money_;
        owner = msg.sender;
    }

    function seat(address who) external {
        if (msg.sender != owner) revert NotOwner();
        seats[who].ok = true;
    }

    function sweep(address to, uint256 amount) external {
        if (!seats[msg.sender].ok) revert NotSeated();
        money.transfer(to, amount);
    }
}

contract SeatsAsked {
    struct Seat {
        bool ok;
        uint64 at;
    }

    address public owner;
    ICoin3 public immutable money;
    mapping(address => Seat) public seats;
    mapping(address => Seat) public spare;

    error NotOwner();
    error NotSeated();

    constructor(ICoin3 money_) {
        money = money_;
        owner = msg.sender;
    }

    function _row(address who, bool main) internal view returns (Seat storage) {
        return main ? seats[who] : spare[who];
    }

    function seat(address who) external {
        if (msg.sender != owner) revert NotOwner();
        seats[who].ok = true;
    }

    function ask(address who) external {
        _row(who, true).ok = true;
    }

    function sweep(address to, uint256 amount) external {
        if (!seats[msg.sender].ok) revert NotSeated();
        money.transfer(to, amount);
    }
}
