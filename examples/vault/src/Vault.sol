// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IERC20, IERC20Permit, IPriceFeed, IYieldSource} from "./Interfaces.sol";
import {Unauthorized, BadInput, BadState, BadAsset, NoFunds, Reentrancy} from "./Errors.sol";
import {Math512} from "./Math512.sol";

/**
 * @title  Vault - The Example App of the `forkproof` Skill
 * @notice One asset in, shares out. Depositors share the asset the vault holds and the yield a source sends it.
 *         It is small on purpose: every kind of dependency a real app has appears once, so the review app has
 *         something to show (a token, a price feed, a yield source, an owner, a step anyone may press, a signature).
 * @dev    The rules it follows are the skill's own (`references/design/principles.md`):
 *         - it books what arrived, measured, and never prices a share on its own token balance;
 *         - shares round down for the depositor and assets round down for the withdrawer: the dust stays with the
 *           holders who remain;
 *         - a payee nobody chose (the treasury, the caller of `harvest`) is credited and withdraws when it wants,
 *           so its wallet can never stop somebody else's call;
 *         - nothing reads gas, and a call that fails reverts, except the one place written beside its reason
 *           (`depositWithPermit`);
 *         - one lock, kept in transient storage and cleared at exit, covers every entry point that moves value:
 *           a token whose transfer calls somebody's code cannot start a second deposit inside the first, which
 *           the measured pull would otherwise count twice;
 *         - yield is released to the shares second by second over the hour after a harvest, never in one instant:
 *           somebody who deposits right before a harvest and withdraws right after it, in one transaction and
 *           with borrowed money, would otherwise take the yield the holders earned.
 */
contract Vault {
    // ═══════════════════════════════════════════════════════════════════════════════
    // CONSTANTS AND STORAGE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Shares minted to nobody at the first deposit: the first depositor cannot make a share worth a fortune.
    uint256 internal constant DEAD_SHARES = 1_000;
    /// @dev The fee on harvested yield is at most 20%.
    uint256 internal constant MAX_FEE = 0.2e18;
    /// @dev The share of the fee that goes to whoever pressed `harvest`.
    uint256 internal constant PRESSER_SHARE = 0.1e18;
    /// @dev A price older than this is refused.
    uint256 internal constant MAX_PRICE_AGE = 1 hours;
    /// @dev `harvest` runs at most once in this many seconds, and the yield of one harvest is released to the shares
    ///      over the same time: when the next harvest runs, the one before it is released in full.
    uint256 internal constant HARVEST_EVERY = 1 hours;
    /// @dev The transient word of the lock: keccak256("vault.lock").
    uint256 internal constant LOCK = 0xfbbf5a2276303244e84361c6c0e91b5d072a35bad2dae09390dd0625a350765f;

    /// @notice The token the vault holds.
    IERC20 public immutable asset;
    /// @notice The price feed of the asset in USD, used for the deposit cap only.
    IPriceFeed public immutable feed;
    /// @dev 10 ** the asset's decimals, read once at construction.
    uint256 internal immutable ONE_ASSET;

    /// @notice Who may change the settings.
    address public owner;
    /// @notice The owner-to-be, until it accepts.
    address public pendingOwner;
    /// @notice Who receives the fee on yield (credited, never pushed).
    address public treasury;
    /// @notice The contract that sends yield when `harvest` asks.
    IYieldSource public yieldSource;

    /// @notice All shares, the dead ones included.
    uint256 public totalShares;
    /// @notice The asset the vault booked for its shareholders, the yield still being released included.
    uint256 public totalAssets;
    /// @notice The yield the last harvest brought the shareholders. It is released to the shares over the hour
    ///         after that harvest; `liveAssets` says what the shares are worth now.
    uint256 public lockedYield;
    /// @notice The fee on harvested yield, 1e18 = 100%.
    uint64 public fee;
    /// @notice The time of the last harvest.
    uint64 public lastHarvest;
    /// @notice True while the owner has closed deposits. Withdrawals are never closed.
    bool public depositsPaused;
    /// @notice The most the vault accepts, in USD with the feed's decimals. Zero means no cap.
    uint256 public capUsd;

    /// @notice Shares of each holder.
    mapping(address => uint256) public sharesOf;
    /// @notice Asset credited to a payee nobody chose; the payee takes it with `takeCredit`.
    mapping(address => uint256) public creditOf;

    // Added up, the events give the books: the assets, the shares of each holder, and each credit (WHY-21).

    /// @notice `assets` arrived from `from`, and `shares` were minted to `receiver`.
    event Deposited(address indexed from, address indexed receiver, uint256 assets, uint256 shares);
    /// @notice `from` burned `shares`, and `assets` were paid to `receiver`.
    event Withdrawn(address indexed from, address indexed receiver, uint256 assets, uint256 shares);
    /// @notice `presser` brought in a yield of `gained`, of which `feeTaken` is the fee.
    event Harvested(address indexed presser, uint256 gained, uint256 feeTaken);
    /// @notice `amount` was credited to `payee`, whose whole credit is now `balance`.
    event Credited(address indexed payee, uint256 amount, uint256 balance);
    /// @notice `payee` took its whole credit, `amount`.
    event CreditTaken(address indexed payee, uint256 amount);
    /// @notice The settings that hold from now on. Only the owner of that moment writes them, and the creation does.
    event SettingsChanged(uint64 fee, address treasury, uint256 capUsd, bool depositsPaused, address yieldSource);
    /// @notice The owner offered its role to `next`; the zero address withdraws the offer.
    event OwnershipOffered(address indexed next);
    /// @notice `owner` is the owner from now on; the zero address means nobody, for good.
    event OwnerChanged(address indexed owner);

    /// @notice Create the vault: its creator owns it, with no fee, no cap, deposits open and no yield source.
    /// @param  asset_ The token the vault holds.
    /// @param  feed_ The price feed of the asset in USD.
    /// @param  treasury_ Who receives the fee on yield.
    constructor(IERC20 asset_, IPriceFeed feed_, address treasury_) {
        if (address(asset_) == address(0) || address(feed_) == address(0)) revert BadInput();
        uint8 d = asset_.decimals();
        if (d < 6 || d > 18) revert BadAsset();
        asset = asset_;
        feed = feed_;
        ONE_ASSET = 10 ** d;
        owner = msg.sender;
        emit OwnerChanged(msg.sender);
        _write(0, treasury_, 0, false, IYieldSource(address(0)));
    }

    /// @dev Only the owner goes on.
    modifier onlyOwner() {
        if (msg.sender != owner) revert Unauthorized();
        _;
    }

    /// @dev One entry point that moves value at a time. The mark is transient and cleared at exit, so a second
    ///      call in the same transaction, made after the first returned, is not refused. Assembly: the word has a slot of
    ///      its own, named by a hash, which no other variable can ever share.
    modifier lock() {
        uint256 held;
        assembly ("memory-safe") {
            held := tload(LOCK)
        }
        if (held != 0) revert Reentrancy();
        assembly ("memory-safe") {
            tstore(LOCK, 1)
        }
        _;
        assembly ("memory-safe") {
            tstore(LOCK, 0)
        }
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ENTRY POINTS: ANYONE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Deposit the asset and receive shares.
    /// @param  assets How much the caller pays. What ARRIVES is what is booked.
    /// @param  receiver Who receives the shares; the zero address means the caller.
    /// @return shares The shares minted.
    function deposit(uint256 assets, address receiver) public lock returns (uint256 shares) {
        if (depositsPaused) revert BadState();
        if (assets == 0 || receiver == address(this)) revert BadInput();
        if (receiver == address(0)) receiver = msg.sender;

        uint256 arrived = _pull(msg.sender, assets);
        if (capUsd != 0 && usdOf(totalAssets + arrived) > capUsd) revert BadState();

        shares = previewDeposit(arrived);
        if (shares == 0) revert BadInput();
        if (totalShares == 0) totalShares = DEAD_SHARES;
        totalShares += shares;
        totalAssets += arrived;
        sharesOf[receiver] += shares;
        emit Deposited(msg.sender, receiver, arrived, shares);
    }

    /// @notice Deposit with a signed approval (EIP-2612), in one transaction.
    /// @dev    THE ONE PLACE THAT GOES ON AFTER A FAILED CALL. Anyone can copy the signature from the mempool and use
    ///         it first; the caller's `permit` then fails although the allowance it wanted is set. The failure branch
    ///         is an outcome the caller could have chosen (a plain `deposit` with an allowance), it stores nothing,
    ///         and the deposit that follows reverts by itself when the allowance is missing.
    /// @param  assets How much the caller pays.
    /// @param  receiver Who receives the shares; the zero address means the caller.
    /// @param  deadline The signature's deadline.
    /// @param  v The signature's v.
    /// @param  r The signature's r.
    /// @param  s The signature's s.
    /// @return shares The shares minted.
    function depositWithPermit(uint256 assets, address receiver, uint256 deadline, uint8 v, bytes32 r, bytes32 s)
        external
        returns (uint256 shares)
    {
        try IERC20Permit(address(asset)).permit(msg.sender, address(this), assets, deadline, v, r, s) {} catch {}
        return deposit(assets, receiver);
    }

    /// @notice Burn shares and receive the asset.
    /// @param  shares How many of the caller's shares to burn.
    /// @param  receiver Who receives the asset; the zero address means the caller.
    /// @return assets The asset paid out.
    function withdraw(uint256 shares, address receiver) external lock returns (uint256 assets) {
        if (shares == 0 || receiver == address(this)) revert BadInput();
        if (receiver == address(0)) receiver = msg.sender;
        if (sharesOf[msg.sender] < shares) revert NoFunds();

        assets = previewWithdraw(shares);
        sharesOf[msg.sender] -= shares;
        totalShares -= shares;
        totalAssets -= assets;
        emit Withdrawn(msg.sender, receiver, assets, shares);
        _push(receiver, assets);
    }

    /// @notice Ask the yield source for what it earned and share it. Anyone may press it, once an hour.
    /// @dev    The caller is credited a tenth of the fee, so pressing pays for its own gas when there is yield.
    ///         Nothing else waits on this call: deposits and withdrawals work whether or not anyone presses it.
    ///         The holders' part is booked at once and released to the shares over the next hour (`liveAssets`).
    ///         A share earns the part that is released while it is held: bought the second before a harvest and
    ///         burned the second after it, a share earns one second of the hour's release; held for the whole hour,
    ///         it earns its full part of the harvest, whenever it was bought.
    /// @return gained The yield that arrived.
    function harvest() external lock returns (uint256 gained) {
        if (address(yieldSource) == address(0)) revert BadState();
        if (block.timestamp < uint256(lastHarvest) + HARVEST_EVERY) revert BadState();

        uint256 before = asset.balanceOf(address(this));
        yieldSource.harvest();
        gained = asset.balanceOf(address(this)) - before;

        // The time and the yield of this harvest are written together, after the source's call. A read made from
        // inside that call (`liveAssets`, `previewWithdraw`) then answers what it answered before the harvest; the
        // lock refuses every entry point that moves value there, a second `harvest` included.
        lastHarvest = uint64(block.timestamp);
        uint256 feeTaken = Math512.mulDivUp(gained, fee, 1e18);
        uint256 toPresser = Math512.mulDiv(feeTaken, PRESSER_SHARE, 1e18);
        // the harvest before this one is at least an hour old, so it is released in full: only this one is locked
        lockedYield = gained - feeTaken;
        totalAssets += gained - feeTaken;
        _credit(msg.sender, toPresser);
        _credit(treasury, feeTaken - toPresser);
        emit Harvested(msg.sender, gained, feeTaken);
    }

    /// @notice Take the asset credited to the caller.
    /// @return amount The asset paid out.
    function takeCredit() external lock returns (uint256 amount) {
        amount = creditOf[msg.sender];
        if (amount == 0) revert NoFunds();
        creditOf[msg.sender] = 0;
        emit CreditTaken(msg.sender, amount);
        _push(msg.sender, amount);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // ENTRY POINTS: THE OWNER
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice Write the settings. The owner cannot touch a holder's shares or close withdrawals.
    /// @param  fee_ The fee on harvested yield, at most 20%.
    /// @param  treasury_ Who is credited the fee.
    /// @param  capUsd_ The deposit cap in USD with the feed's decimals; zero for none.
    /// @param  depositsPaused_ True to close deposits.
    /// @param  yieldSource_ The contract `harvest` asks for yield; the zero address for none.
    function setSettings(
        uint64 fee_,
        address treasury_,
        uint256 capUsd_,
        bool depositsPaused_,
        IYieldSource yieldSource_
    ) external onlyOwner {
        _write(fee_, treasury_, capUsd_, depositsPaused_, yieldSource_);
    }

    /// @notice Name the next owner; it becomes the owner when it accepts.
    /// @param  next The next owner; the zero address withdraws the offer.
    function offerOwnership(address next) external onlyOwner {
        if (next == address(this)) revert BadInput();
        pendingOwner = next;
        emit OwnershipOffered(next);
    }

    /// @notice Accept the ownership offered to the caller.
    function acceptOwnership() external {
        if (msg.sender != pendingOwner) revert Unauthorized();
        owner = msg.sender;
        pendingOwner = address(0);
        emit OwnerChanged(msg.sender);
    }

    /// @notice Give the ownership up for good: the settings stay as they are.
    function renounceOwnership() external onlyOwner {
        owner = address(0);
        pendingOwner = address(0);
        emit OwnerChanged(address(0));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // READS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @notice The shares a deposit of `assets` mints while deposits are open and under the cap, if exactly `assets`
    ///         arrive. It reads neither the pause nor the cap: `depositsPaused`, `capUsd` and `usdOf` answer those.
    /// @param  assets The asset that arrives.
    /// @return shares The shares minted; zero when `deposit` refuses the amount as too small.
    function previewDeposit(uint256 assets) public view returns (uint256 shares) {
        // the first deposit leaves the dead shares behind
        if (totalShares == 0) return assets > DEAD_SHARES ? assets - DEAD_SHARES : 0;
        // the depositor's shares are counted on the larger figure: yield still locked rounds down
        return Math512.mulDiv(assets, totalShares, totalAssets - _locked(false));
    }

    /// @notice The asset a withdrawal of `shares` pays, whoever holds them.
    /// @param  shares The shares burned; no more than `totalShares` can be.
    /// @return assets The asset paid; zero when there are no shares.
    function previewWithdraw(uint256 shares) public view returns (uint256 assets) {
        if (totalShares == 0) return 0;
        // the withdrawer is paid on the smaller figure: yield still locked rounds up
        return Math512.mulDiv(shares, liveAssets(), totalShares);
    }

    /// @notice The asset the shares are worth now: everything booked for the shareholders, less the part of the
    ///         last harvest that is not released yet.
    /// @return assets The released asset, rounded down.
    function liveAssets() public view returns (uint256 assets) {
        return totalAssets - _locked(true);
    }

    /// @notice The USD value of an amount of the asset, at the feed's price.
    /// @dev    Strict: a feed that answers a price that is not positive, older than an hour or dated later than now
    ///         reverts `BadState`.
    /// @param  assets The amount of the asset.
    /// @return usd The value, with the feed's decimals.
    function usdOf(uint256 assets) public view returns (uint256 usd) {
        (, int256 price,, uint256 updatedAt,) = feed.latestRoundData();
        if (price <= 0 || updatedAt > block.timestamp || block.timestamp - updatedAt > MAX_PRICE_AGE) {
            revert BadState();
        }
        return Math512.mulDiv(assets, uint256(price), ONE_ASSET);
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // INTERNAL: THE SETTINGS
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev The one place that checks, writes and announces the settings: the creation and `setSettings` use it.
    function _write(uint64 fee_, address treasury_, uint256 capUsd_, bool depositsPaused_, IYieldSource yieldSource_)
        private
    {
        if (fee_ > MAX_FEE || treasury_ == address(0) || treasury_ == address(this)) revert BadInput();
        if (address(yieldSource_) == address(this)) revert BadInput();
        fee = fee_;
        treasury = treasury_;
        capUsd = capUsd_;
        depositsPaused = depositsPaused_;
        yieldSource = yieldSource_;
        emit SettingsChanged(fee_, treasury_, capUsd_, depositsPaused_, address(yieldSource_));
    }

    // ═══════════════════════════════════════════════════════════════════════════════
    // INTERNAL: THE ONLY CODE THAT MOVES VALUE
    // ═══════════════════════════════════════════════════════════════════════════════

    /// @dev Pull `amount` from `from` and return what arrived (a token may keep a part for itself).
    function _pull(address from, uint256 amount) internal returns (uint256 arrived) {
        uint256 before = asset.balanceOf(address(this));
        _call(abi.encodeCall(IERC20.transferFrom, (from, address(this), amount)));
        arrived = asset.balanceOf(address(this)) - before;
        if (arrived == 0) revert NoFunds();
    }

    /// @dev Send `amount` to `to`. A token that refuses makes the whole call revert.
    function _push(address to, uint256 amount) internal {
        _call(abi.encodeCall(IERC20.transfer, (to, amount)));
    }

    /// @dev Book `amount` for `payee`, who takes it later: no code of the payee runs in somebody else's call.
    function _credit(address payee, uint256 amount) internal {
        if (amount == 0) return;
        uint256 balance = creditOf[payee] + amount;
        creditOf[payee] = balance;
        emit Credited(payee, amount, balance);
    }

    /// @dev The part of the last harvest's yield that is not released yet: all of it at the harvest, none an hour
    ///      later, in a straight line between the two. `up` picks the rounding, always against the caller.
    function _locked(bool up) internal view returns (uint256) {
        uint256 elapsed = block.timestamp - uint256(lastHarvest);
        if (elapsed >= HARVEST_EVERY) return 0;
        uint256 left = HARVEST_EVERY - elapsed;
        return
            up ? Math512.mulDivUp(lockedYield, left, HARVEST_EVERY) : Math512.mulDiv(lockedYield, left, HARVEST_EVERY);
    }

    /// @dev One call to the asset, with all the gas. The asset's own revert reverts `BadAsset`, and so does every
    ///      answer that is not exactly `true` in a full word: `false`, a shorter answer, any other value. A token
    ///      that answers nothing (it has code and returns no data) is taken as done. Assembly: it reads the first word of
    ///      an answer that may be shorter than one, which `abi.decode` would answer with an empty revert.
    function _call(bytes memory data) private {
        if (address(asset).code.length == 0) revert BadAsset();
        (bool ok, bytes memory ret) = address(asset).call(data);
        if (!ok) revert BadAsset();
        if (ret.length != 0) {
            uint256 word;
            assembly ("memory-safe") {
                word := mload(add(ret, 0x20))
            }
            if (ret.length < 32 || word != 1) revert BadAsset();
        }
    }
}
