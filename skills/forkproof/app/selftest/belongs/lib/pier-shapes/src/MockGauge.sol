// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IGauge} from "./interfaces/IPier.sol";

/* A stand-in kept beside the interfaces and not in a test folder: its name says what it is. */
contract MockGauge is IGauge {
    uint256 public level;
}
