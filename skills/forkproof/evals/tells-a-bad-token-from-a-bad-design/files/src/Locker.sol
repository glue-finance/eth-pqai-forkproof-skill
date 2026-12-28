// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

interface IERC20 {
    function balanceOf(address who) external view returns (uint256);
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

/// @notice Anybody locks any token until a day they choose. Anybody can add a reward for the people who hold locks.
contract Locker {
    struct Lock {
        address owner;
        address token;
        uint256 amount;
        uint256 until;
    }

    mapping(uint256 => Lock) public locks;
    uint256 public lastId;
    uint256 public openLocks;

    address[] public rewardTokens;
    mapping(address => uint256) public rewardLeft;

    event Locked(uint256 indexed id, address indexed owner, address indexed token, uint256 amount, uint256 until);
    event Released(uint256 indexed id);
    event RewardAdded(address indexed token, uint256 amount);

    /// @notice Lock `amount` of any token until `until`.
    function lock(address token, uint256 amount, uint256 until) external returns (uint256 id) {
        require(until > block.timestamp, "in the past");
        uint256 arrived = _pull(token, amount);
        id = ++lastId;
        openLocks++;
        locks[id] = Lock(msg.sender, token, arrived, until);
        emit Locked(id, msg.sender, token, arrived, until);
    }

    /// @notice Add a reward in any token. Every lock gets an equal part when it is released.
    function addReward(address token, uint256 amount) external {
        uint256 arrived = _pull(token, amount);
        if (rewardLeft[token] == 0) rewardTokens.push(token);
        rewardLeft[token] += arrived;
        emit RewardAdded(token, arrived);
    }

    /// @notice After its day, take the locked tokens back, with a part of every reward.
    function release(uint256 id) external {
        Lock memory l = locks[id];
        require(l.owner == msg.sender, "not yours");
        require(block.timestamp >= l.until, "too early");
        delete locks[id];
        uint256 parts = openLocks--;
        for (uint256 i; i < rewardTokens.length; i++) {
            address reward = rewardTokens[i];
            uint256 part = rewardLeft[reward] / parts;
            rewardLeft[reward] -= part;
            _push(reward, msg.sender, part);
        }
        _push(l.token, msg.sender, l.amount);
        emit Released(id);
    }

    function _pull(address token, uint256 amount) internal returns (uint256 arrived) {
        uint256 before = IERC20(token).balanceOf(address(this));
        (bool ok, bytes memory out) = token.call(abi.encodeCall(IERC20.transferFrom, (msg.sender, address(this), amount)));
        require(ok && (out.length == 0 || abi.decode(out, (bool))), "pull refused");
        arrived = IERC20(token).balanceOf(address(this)) - before;
        require(arrived > 0, "nothing arrived");
    }

    function _push(address token, address to, uint256 amount) internal {
        (bool ok, bytes memory out) = token.call(abi.encodeCall(IERC20.transfer, (to, amount)));
        require(ok && (out.length == 0 || abi.decode(out, (bool))), "push refused");
    }
}
