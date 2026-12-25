// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice The part of ERC-20 the vault uses.
interface IERC20 {
    /// @notice The balance of an account.
    /// @param  account The account.
    /// @return The balance.
    function balanceOf(address account) external view returns (uint256);

    /// @notice The token's decimals.
    /// @return The decimals.
    function decimals() external view returns (uint8);

    /// @notice Move the caller's tokens.
    /// @param  to The receiver.
    /// @param  amount The amount.
    /// @return True when it is done.
    function transfer(address to, uint256 amount) external returns (bool);

    /// @notice Move tokens the owner approved.
    /// @param  from The owner.
    /// @param  to The receiver.
    /// @param  amount The amount.
    /// @return True when it is done.
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
}

/// @notice A signed approval (EIP-2612).
interface IERC20Permit {
    /// @notice Set an allowance from a signature.
    /// @param  owner The signer.
    /// @param  spender Who may spend.
    /// @param  value The allowance.
    /// @param  deadline The signature's deadline.
    /// @param  v The signature's v.
    /// @param  r The signature's r.
    /// @param  s The signature's s.
    function permit(address owner, address spender, uint256 value, uint256 deadline, uint8 v, bytes32 r, bytes32 s)
        external;
}

/// @notice A price feed in the shape of Chainlink's aggregator.
interface IPriceFeed {
    /// @notice The last price.
    /// @return roundId The round.
    /// @return answer The price.
    /// @return startedAt When the round started.
    /// @return updatedAt When the price was written.
    /// @return answeredInRound The round the answer was computed in.
    function latestRoundData()
        external
        view
        returns (uint80 roundId, int256 answer, uint256 startedAt, uint256 updatedAt, uint80 answeredInRound);
}

/// @notice A contract that sends the vault the yield it earned.
interface IYieldSource {
    /// @notice Send the yield earned so far to the caller.
    function harvest() external;
}
