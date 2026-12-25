// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

// A price feed for tests, in the shape of the aggregator interface most feeds answer (`latestRoundData`). It can do
// each thing a real feed has done to an app that trusted it. No test library is needed to use it.

/// @notice The feed refuses to answer.
error FeedRefuses();

/**
 * @title  HostileFeed - A Price Feed That Can Misbehave
 * @notice Answers like an honest feed until a test tells it otherwise. Then it can: go on answering an old price
 *         (`setAt` with a past time, or simply let the test's clock run), answer zero or a negative number (`set`),
 *         answer for a round that never completed (`setIncomplete`), refuse (`setRefuses`), or change its decimals
 *         (`setDecimals`). Aim it at every entry point that prices something, and at every way out of the app: a way
 *         out should land whatever this contract does.
 *
 * @dev    Each misbehaviour is one a reader has to decide about, and each has its own right answer:
 *           - an old answer: the reader compares `updatedAt` with the oldest answer it accepts, and refuses;
 *           - zero or below: the reader refuses before any cast to an unsigned number;
 *           - an incomplete round (`updatedAt == 0`, `answeredInRound < roundId`): the reader refuses;
 *           - a refusal: the entry points that need a price stop, and nothing else does;
 *           - other decimals: the reader scales by `decimals()`, never by a number written in its own code.
 *         Nobody is refused here: any caller may set anything, as in every contract of the kit.
 */
contract HostileFeed {
    /// @notice The decimals of the answer.
    uint8 public decimals;
    /// @notice The answer, signed as a real feed's is.
    int256 public answer;
    /// @notice The time of the answer, in seconds.
    uint256 public updatedAt;
    /// @notice The number of the latest round.
    uint80 public round;
    /// @notice True while every read reverts with `FeedRefuses`.
    bool public refuses;
    /// @notice True while the latest round is answered as never completed.
    bool public incomplete;

    /// @param decimals_ The decimals of the answer (8 for most USD feeds).
    /// @param answer_ The first answer, dated now.
    constructor(uint8 decimals_, int256 answer_) {
        decimals = decimals_;
        set(answer_);
    }

    /// @notice A new round with this answer, dated now. Zero and negative answers are accepted on purpose.
    /// @param  answer_ The answer.
    function set(int256 answer_) public {
        setAt(answer_, block.timestamp);
    }

    /// @notice A new round with this answer and this time: a past time is an old answer the feed still gives.
    /// @param  answer_ The answer.
    /// @param  updatedAt_ The time the answer carries, in seconds.
    function setAt(int256 answer_, uint256 updatedAt_) public {
        answer = answer_;
        updatedAt = updatedAt_;
        ++round;
    }

    /// @notice Make every read revert, or answer again.
    /// @param  on True to refuse.
    function setRefuses(bool on) external {
        refuses = on;
    }

    /// @notice Answer the latest round as one that never completed (`updatedAt` zero, answered in the round before).
    /// @param  on True for an incomplete round.
    function setIncomplete(bool on) external {
        incomplete = on;
    }

    /// @notice Change the decimals of the answer, as a feed replaced behind a fixed address can.
    /// @param  decimals_ The new decimals.
    function setDecimals(uint8 decimals_) external {
        decimals = decimals_;
    }

    /// @notice The latest round, in the aggregator's shape.
    /// @return roundId The round's number.
    /// @return answer_ The answer.
    /// @return startedAt The time the round started (the same as `updatedAt_` here).
    /// @return updatedAt_ The time of the answer; zero for an incomplete round.
    /// @return answeredInRound The round the answer was computed in; one less than `roundId` for an incomplete round.
    function latestRoundData()
        public
        view
        returns (uint80 roundId, int256 answer_, uint256 startedAt, uint256 updatedAt_, uint80 answeredInRound)
    {
        if (refuses) revert FeedRefuses();
        roundId = round;
        answer_ = answer;
        updatedAt_ = incomplete ? 0 : updatedAt;
        startedAt = updatedAt_;
        answeredInRound = incomplete ? round - 1 : round;
    }

    /// @notice A round by its number: the latest round's answer for the latest number, a refusal for any other.
    /// @param  roundId_ The round asked for.
    /// @return roundId The round's number.
    /// @return answer_ The answer.
    /// @return startedAt The time the round started.
    /// @return updatedAt_ The time of the answer.
    /// @return answeredInRound The round the answer was computed in.
    function getRoundData(uint80 roundId_)
        external
        view
        returns (uint80 roundId, int256 answer_, uint256 startedAt, uint256 updatedAt_, uint80 answeredInRound)
    {
        if (roundId_ != round) revert FeedRefuses();
        return latestRoundData();
    }

    /// @notice The answer alone, with no time: the read an app should not price on.
    /// @return answer_ The answer.
    function latestAnswer() external view returns (int256 answer_) {
        if (refuses) revert FeedRefuses();
        answer_ = answer;
    }
}
