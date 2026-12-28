// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {IPier} from "./interfaces/IPier.sol";

/* Code an app compiles into itself. `total` calls the pool it is handed. */
library PierMath {
    uint256 internal constant ONE = 1e18;

    function part(uint256 amount, uint256 rate) internal pure returns (uint256) {
        return amount * rate / ONE;
    }

    function total(IPier pier, uint256 berths) internal view returns (uint256 sum) {
        for (uint256 i; i < berths; ++i) sum += pier.depth(i);
    }
}
