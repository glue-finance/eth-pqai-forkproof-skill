// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IERC20} from "standards/IERC20.sol";
import {PlainToken, Named} from "standards/PlainToken.sol";

/* An interface made of parts. `Pilot` inherits the first one, and has its name and the token's functions from a library of its own,
   so nothing in this library says in one place that it implements `IPilot`. */
interface IPilotBase {
    function lead(uint256 ship) external;
    function release(uint256 ship) external;
    function ships() external view returns (uint256);
}

interface INamed {
    function name() external view returns (string memory);
}

interface IPilot is IPilotBase, INamed, IERC20 {}

contract Pilot is IPilotBase, PlainToken, Named {
    uint256 public ships;

    function lead(uint256) external {
        ships++;
    }

    function release(uint256) external {
        ships--;
    }
}
