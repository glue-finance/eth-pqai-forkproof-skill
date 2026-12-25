// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// ERC-20s that behave as real tokens do. Each one models ONE behaviour, so a red test names its cause. Minting and
// every switch are open: these are test fixtures, never a token to ship.

/// @notice The sender holds less than the amount.
error TokenBalance();
/// @notice The spender's allowance is less than the amount.
error TokenAllowance();
/// @notice The token refuses to change one non-zero allowance into another.
error TokenApproveRace();
/// @notice The token refuses this function for now.
error TokenRefuses(bytes4 selector);
/// @notice The token refuses this account.
error TokenBlocked(address account);
/// @notice Every transfer is stopped.
error TokenPaused();
/// @notice The signed approval is past its deadline.
error PermitExpired();
/// @notice The signed approval was not signed by the owner it names, or was used already.
error PermitBadSignature();

/**
 * @title  PlainToken - A Well-Behaved ERC-20
 * @notice Models a token that does what the standard says. It is the CONTROL of every hostile token below: a test
 *         that aims a hostile token at an entry point is honest only when the same call lands with this one. Aim it
 *         at every entry point, with 6, 8 and 18 decimals.
 */
contract PlainToken {
    string public name;
    string public symbol;
    uint8 public decimals;
    mapping(address => mapping(address => uint256)) public allowance;

    /// @dev Raw units of each holder ({RebasingToken} keeps its shares here).
    mapping(address => uint256) internal _held;
    /// @dev The sum of `_held`.
    uint256 internal _supply;

    event Transfer(address indexed from, address indexed to, uint256 amount);
    event Approval(address indexed owner, address indexed spender, uint256 amount);

    constructor(string memory name_, uint8 decimals_) {
        (name, symbol, decimals) = (name_, name_, decimals_);
    }

    function setDecimals(uint8 decimals_) external {
        decimals = decimals_;
    }

    function mint(address to, uint256 amount) public virtual {
        _held[to] += amount;
        _supply += amount;
        emit Transfer(address(0), to, amount);
    }

    function balanceOf(address account) public view virtual returns (uint256) {
        return _held[account];
    }

    function totalSupply() public view virtual returns (uint256) {
        return _supply;
    }

    function approve(address spender, uint256 amount) public virtual returns (bool) {
        _approve(msg.sender, spender, amount);
        return true;
    }

    function transfer(address to, uint256 amount) public virtual returns (bool) {
        _move(msg.sender, to, amount);
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) public virtual returns (bool) {
        uint256 allowed = allowance[from][msg.sender];
        if (allowed != type(uint256).max) {
            if (allowed < amount) revert TokenAllowance();
            allowance[from][msg.sender] = allowed - amount;
        }
        _move(from, to, amount);
        return true;
    }

    function _approve(address from, address spender, uint256 amount) internal {
        allowance[from][spender] = amount;
        emit Approval(from, spender, amount);
    }

    /// @dev The one body that moves units; every variant below changes this one or the answer around it.
    function _move(address from, address to, uint256 amount) internal virtual {
        if (_held[from] < amount) revert TokenBalance();
        _held[from] -= amount;
        _held[to] += amount;
        emit Transfer(from, to, amount);
    }
}

/**
 * @title  FeeOnTransferToken - A Token That Keeps a Part of Every Transfer
 * @notice Models a taxed token: the sender pays `amount`, the receiver gets less, the token keeps the rest. Aim it at
 *         every entry point that takes tokens in (the app must book what ARRIVED) and at every payout. With a fee of
 *         10,000 basis points nothing arrives and the transfer still answers true.
 */
contract FeeOnTransferToken is PlainToken {
    /// @notice The part kept, in basis points.
    uint256 public feeBps;

    constructor(string memory name_, uint8 decimals_, uint256 feeBps_) PlainToken(name_, decimals_) {
        feeBps = feeBps_;
    }

    function setFee(uint256 feeBps_) external {
        feeBps = feeBps_;
    }

    function _move(address from, address to, uint256 amount) internal override {
        uint256 kept = amount * feeBps / 10_000;
        super._move(from, to, amount - kept);
        if (kept != 0) super._move(from, address(this), kept);
    }
}

/**
 * @title  NoReturnToken - A Token That Answers Nothing
 * @notice Models USDT on mainnet: `transfer`, `transferFrom` and `approve` do their work and return no data, and
 *         `approve` refuses to change one non-zero allowance into another. Aim it at every entry point that moves or
 *         approves tokens: code that decodes a bool reverts on it although the tokens moved.
 */
contract NoReturnToken is PlainToken {
    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function approve(address spender, uint256 amount) public override returns (bool) {
        if (amount != 0 && allowance[msg.sender][spender] != 0) revert TokenApproveRace();
        super.approve(spender, amount);
        _nothing();
    }

    function transfer(address to, uint256 amount) public override returns (bool) {
        super.transfer(to, amount);
        _nothing();
    }

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        super.transferFrom(from, to, amount);
        _nothing();
    }

    /// @dev End the call with no return data.
    function _nothing() private pure {
        assembly ("memory-safe") {
            return(0, 0)
        }
    }
}

/**
 * @title  FalseReturnToken - A Token That Answers False Instead of Reverting
 * @notice Models old tokens whose refusal is an answer: while `refusing` is on, `transfer` and `transferFrom` move
 *         nothing and return false. Aim it at every entry point that moves tokens: code that ignores the answer books
 *         tokens that never moved. It is born refusing: call `setRefusing(false)` to let a deposit in, and
 *         `setRefusing(true)` to aim it at the payouts.
 */
contract FalseReturnToken is PlainToken {
    /// @notice Whether transfers are refused with `false`.
    bool public refusing = true;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function setRefusing(bool refusing_) external {
        refusing = refusing_;
    }

    function transfer(address to, uint256 amount) public override returns (bool) {
        return refusing ? false : super.transfer(to, amount);
    }

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        return refusing ? false : super.transferFrom(from, to, amount);
    }
}

/**
 * @title  OddAnswerToken - A Token That Moves, Then Answers Any Bytes
 * @notice Models a token written outside the standard, or by a compiler that encodes an answer in another way:
 *         `transfer` and `transferFrom` do their work and return exactly the bytes set, of any length. It answers a
 *         full word of 1 until it is told otherwise. Aim answers of 31, 32, 33 and 64 bytes at every entry point that
 *         moves tokens, and words other than 0 and 1: code that reads the answer without its length takes bytes of
 *         its own memory for it.
 */
contract OddAnswerToken is PlainToken {
    /// @notice What `transfer` and `transferFrom` return.
    bytes public answer = abi.encode(true);

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function setAnswer(bytes calldata answer_) external {
        answer = answer_;
    }

    function transfer(address to, uint256 amount) public override returns (bool) {
        super.transfer(to, amount);
        _answerAsSet();
    }

    function transferFrom(address from, address to, uint256 amount) public override returns (bool) {
        super.transferFrom(from, to, amount);
        _answerAsSet();
    }

    /// @dev End the call with the bytes set.
    function _answerAsSet() private view {
        bytes memory out = answer;
        assembly ("memory-safe") {
            return(add(out, 0x20), mload(out))
        }
    }
}

/**
 * @title  RevertingToken - A Token Whose Functions Fail One by One
 * @notice Models an upgraded or broken token. `transfer`, `transferFrom`, `balanceOf` and `totalSupply` can each be
 *         set to revert with an error, to revert with no data at all (as a bare `revert()` does), or to answer 16
 *         bytes (fewer than the 32 a word needs) and do nothing else. Aim each switch at each entry point: it shows
 *         which of them depend on which function of the token, and that none of them books anything when it fails.
 *         The revert with no data is the one a careless caller takes for a token that answers nothing.
 */
contract RevertingToken is PlainToken {
    enum Answer {
        NORMAL,
        REVERT,
        SHORT,
        SILENT
    }

    /// @notice How each function answers, by its selector.
    mapping(bytes4 => Answer) public answerOf;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    /// @notice Set how one function answers: `set(token.transfer.selector, RevertingToken.Answer.REVERT)`.
    function set(bytes4 selector, Answer answer) external {
        answerOf[selector] = answer;
    }

    modifier asSet() {
        Answer answer = answerOf[msg.sig];
        if (answer == Answer.REVERT) revert TokenRefuses(msg.sig);
        if (answer == Answer.SILENT) {
            assembly ("memory-safe") {
                revert(0, 0)
            }
        }
        if (answer == Answer.SHORT) {
            assembly ("memory-safe") {
                mstore(0, 1)
                return(16, 16)
            }
        }
        _;
    }

    function transfer(address to, uint256 amount) public override asSet returns (bool) {
        return super.transfer(to, amount);
    }

    function transferFrom(address from, address to, uint256 amount) public override asSet returns (bool) {
        return super.transferFrom(from, to, amount);
    }

    function balanceOf(address account) public view override asSet returns (uint256) {
        return super.balanceOf(account);
    }

    function totalSupply() public view override asSet returns (uint256) {
        return super.totalSupply();
    }
}

/**
 * @title  RebasingToken - A Token Whose Balances Move Without a Transfer
 * @notice Models staked-ether style tokens: a holder owns shares, and `rebase` changes what every share is worth, up
 *         (yield) or down (a loss). A transfer moves whole shares, so the receiver may get one raw unit less than was
 *         asked. Aim it at every entry point after a `rebase` in each direction: books that record amounts drift away
 *         from the balance.
 */
contract RebasingToken is PlainToken {
    /// @notice What one share is worth, 1e18 = one unit.
    uint256 public index = 1e18;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    /// @notice Set what a share is worth. No transfer happens and no event is emitted.
    function rebase(uint256 index_) external {
        index = index_;
    }

    function mint(address to, uint256 amount) public override {
        super.mint(to, amount * 1e18 / index);
    }

    function balanceOf(address account) public view override returns (uint256) {
        return _held[account] * index / 1e18;
    }

    function totalSupply() public view override returns (uint256) {
        return _supply * index / 1e18;
    }

    function _move(address from, address to, uint256 amount) internal override {
        super._move(from, to, amount * 1e18 / index);
    }
}

/**
 * @title  BlocklistToken - A Token That Refuses Named Accounts
 * @notice Models USDC: a transfer reverts when its caller, its sender or its receiver is on the issuer's list. Aim it
 *         at every payout, with the payee blocked (nobody else's call may stop), and at the app's own address (what
 *         is left to do when the issuer blocks the app).
 */
contract BlocklistToken is PlainToken {
    /// @notice Whether an account is refused.
    mapping(address => bool) public blocked;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function setBlocked(address account, bool blocked_) external {
        blocked[account] = blocked_;
    }

    function _move(address from, address to, uint256 amount) internal override {
        if (blocked[msg.sender]) revert TokenBlocked(msg.sender);
        if (blocked[from]) revert TokenBlocked(from);
        if (blocked[to]) revert TokenBlocked(to);
        super._move(from, to, amount);
    }
}

/**
 * @title  PausableToken - A Token Whose Issuer Can Stop Every Transfer
 * @notice Models tokens with an emergency stop: while paused, every transfer reverts and every read answers. Aim it
 *         at every entry point: a paused token may stop the calls that move it, and nothing else, and the same call
 *         must land once the token is unpaused.
 */
contract PausableToken is PlainToken {
    /// @notice Whether transfers are stopped.
    bool public paused;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function setPaused(bool paused_) external {
        paused = paused_;
    }

    function _move(address from, address to, uint256 amount) internal override {
        if (paused) revert TokenPaused();
        super._move(from, to, amount);
    }
}

/// @notice What {HookToken} calls on an account that asked for it.
interface ITokenHooks {
    /// @notice Called on the SENDER before its units leave.
    function tokensToSend(address from, address to, uint256 amount) external;
    /// @notice Called on the RECEIVER after the units arrived.
    function tokensReceived(address from, address to, uint256 amount) external;
}

/**
 * @title  HookToken - A Token That Runs Its Holders' Code During a Transfer
 * @notice Models ERC-777: the sender is called BEFORE the balances move, the receiver AFTER, each only when it is set
 *         to be called (ERC-777's own hooks carry an operator and two data fields more). Aim the receiver's hook at
 *         every payout, with a {ReentrantActor} as the payee. Aim the SENDER's hook at every entry point that
 *         measures what arrived as a balance after less a balance before: whatever the sender does in its hook lands
 *         between the two readings.
 */
contract HookToken is PlainToken {
    /// @notice Whether an account is called before it sends.
    mapping(address => bool) public hookOnSend;
    /// @notice Whether an account is called after it receives.
    mapping(address => bool) public hookOnReceive;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function setHooks(address account, bool onSend, bool onReceive) external {
        (hookOnSend[account], hookOnReceive[account]) = (onSend, onReceive);
    }

    function _move(address from, address to, uint256 amount) internal override {
        if (hookOnSend[from]) ITokenHooks(from).tokensToSend(from, to, amount);
        super._move(from, to, amount);
        if (hookOnReceive[to]) ITokenHooks(to).tokensReceived(from, to, amount);
    }
}

/**
 * @title  PermitToken - A Token With Signed Approvals (EIP-2612)
 * @notice Models a token whose holder signs an allowance off chain and anyone submits it. Aim it at every entry point
 *         that takes a signature: with a good one, with one a stranger submitted first (its nonce is then used and
 *         the second use reverts), with an expired one and with somebody else's.
 */
contract PermitToken is PlainToken {
    bytes32 private constant DOMAIN =
        keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)");
    bytes32 private constant PERMIT =
        keccak256("Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)");

    /// @notice The next nonce of each owner.
    mapping(address => uint256) public nonces;

    constructor(string memory name_, uint8 decimals_) PlainToken(name_, decimals_) {}

    function DOMAIN_SEPARATOR() public view returns (bytes32) {
        return keccak256(abi.encode(DOMAIN, keccak256(bytes(name)), keccak256("1"), block.chainid, address(this)));
    }

    /// @notice What `owner` signs to approve `spender` with its next nonce: `vm.sign(key, token.permitDigest(...))`.
    function permitDigest(address owner, address spender, uint256 value, uint256 deadline)
        public
        view
        returns (bytes32)
    {
        bytes32 body = keccak256(abi.encode(PERMIT, owner, spender, value, nonces[owner], deadline));
        return keccak256(abi.encodePacked("\x19\x01", DOMAIN_SEPARATOR(), body));
    }

    function permit(address owner, address spender, uint256 value, uint256 deadline, uint8 v, bytes32 r, bytes32 s)
        external
    {
        if (block.timestamp > deadline) revert PermitExpired();
        address signer = ecrecover(permitDigest(owner, spender, value, deadline), v, r, s);
        if (signer == address(0) || signer != owner) revert PermitBadSignature();
        ++nonces[owner];
        _approve(owner, spender, value);
    }
}
