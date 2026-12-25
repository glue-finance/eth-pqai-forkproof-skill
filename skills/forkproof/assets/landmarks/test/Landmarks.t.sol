// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @dev The cheatcodes these tests use, and nothing else, so that the project needs no library.
interface Vm {
    /// @notice The engine's figures of one top-level call.
    struct Gas {
        uint64 gasLimit;
        uint64 gasTotalUsed;
        uint64 gasMemoryUsed;
        int64 gasRefunded;
        uint64 gasRemaining;
        int64 gasStateUsed;
    }

    function createSelectFork(string calldata url, uint256 blockNumber) external returns (uint256 id);
    function envString(string calldata name) external view returns (string memory value);
    function envUint(string calldata name) external view returns (uint256 value);
    function lastFrameGas() external view returns (Gas memory gas);
    function isIsolateMode() external view returns (bool result);
    function prank(address sender, address origin) external;
    function deal(address who, uint256 balance) external;
    function addr(uint256 key) external pure returns (address who);
    function sign(uint256 key, bytes32 digest) external pure returns (uint8 v, bytes32 r, bytes32 s);
    function toString(uint256 value) external pure returns (string memory text);
}

interface IERC20 {
    function transfer(address to, uint256 amount) external returns (bool);
    function balanceOf(address who) external view returns (uint256);
}

interface IERC721 {
    function ownerOf(uint256 id) external view returns (address);
    function balanceOf(address who) external view returns (uint256);
    function transferFrom(address from, address to, uint256 id) external;
    function setApprovalForAll(address operator, bool allowed) external;
}

/// @dev Uniswap's Universal Router, the contract its own app sends a swap to.
interface IUniversalRouter {
    function execute(bytes calldata commands, bytes[] calldata inputs, uint256 deadline) external payable;
}

/// @dev Seaport 1.6, the contract OpenSea settles a sale on.
interface ISeaport {
    struct OfferItem {
        uint8 itemType;
        address token;
        uint256 identifierOrCriteria;
        uint256 startAmount;
        uint256 endAmount;
    }

    struct ConsiderationItem {
        uint8 itemType;
        address token;
        uint256 identifierOrCriteria;
        uint256 startAmount;
        uint256 endAmount;
        address payable recipient;
    }

    struct OrderComponents {
        address offerer;
        address zone;
        OfferItem[] offer;
        ConsiderationItem[] consideration;
        uint8 orderType;
        uint256 startTime;
        uint256 endTime;
        bytes32 zoneHash;
        uint256 salt;
        bytes32 conduitKey;
        uint256 counter;
    }

    struct OrderParameters {
        address offerer;
        address zone;
        OfferItem[] offer;
        ConsiderationItem[] consideration;
        uint8 orderType;
        uint256 startTime;
        uint256 endTime;
        bytes32 zoneHash;
        uint256 salt;
        bytes32 conduitKey;
        uint256 totalOriginalConsiderationItems;
    }

    struct AdvancedOrder {
        OrderParameters parameters;
        uint120 numerator;
        uint120 denominator;
        bytes signature;
        bytes extraData;
    }

    struct CriteriaResolver {
        uint256 orderIndex;
        uint8 side;
        uint256 index;
        uint256 identifier;
        bytes32[] criteriaProof;
    }

    function getOrderHash(OrderComponents calldata order) external view returns (bytes32);
    function getCounter(address offerer) external view returns (uint256);
    function information() external view returns (string memory version, bytes32 domainSeparator, address conduitController);
    function fulfillAdvancedOrder(
        AdvancedOrder calldata order,
        CriteriaResolver[] calldata resolvers,
        bytes32 fulfillerConduitKey,
        address recipient
    ) external payable returns (bool);
}

/**
 * @title  Landmarks - What a Token Transfer, a Uniswap Swap and an OpenSea Sale Cost
 * @notice Sends three calls everybody knows to the real contracts of Ethereum mainnet, copied at one block, each as a
 *         transaction of its own, and prints what the engine says it used. The app's Gas page compares every function
 *         of a project with them.
 *
 * @dev    THE SHAPES ARE THE USUAL ONES. The receiver of the token already holds it, the swapper already holds what
 *         it buys, and the buyer of the NFT already owns one of that collection, so no landmark is made larger by a
 *         storage slot that only a first time creates. The two first-time shapes are printed beside them.
 */
contract Landmarks {
    Vm private constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));

    IERC20 private constant USDC = IERC20(0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48);
    IERC20 private constant USDT = IERC20(0xdAC17F958D2ee523a2206206994597C13D831ec7);
    IUniversalRouter private constant ROUTER = IUniversalRouter(0x66a9893cC07D91D95644AEDD05D03f95e1dBA8Af);
    address private constant POOL_MANAGER = 0x000000000004444c5dc75cB358380D2e3dE08A90;
    address private constant WETH = 0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2;
    ISeaport private constant SEAPORT = ISeaport(0x0000000000000068F116a894984e2DB1123eB395);
    address private constant CONDUIT = 0x1E0049783F008A0085193E00003D00cd54003c71;
    bytes32 private constant CONDUIT_KEY = 0x0000007b02230091a7ed01230072f7006a004d60a8d4e71d599b8104250f0000;
    address payable private constant OPENSEA_FEES = payable(0x0000a26b00c1F0DF003000390027140000fAa719);
    // Two well-known collections: Pudgy Penguins and Azuki
    IERC721 private constant PENGUINS = IERC721(0xBd3531dA5CF5857e7CfAA92426877b022e612cf8);
    IERC721 private constant AZUKI = IERC721(0xED5AF388653567Af2F388E6224dC7C4b3241C544);

    uint256 private constant SELLER_KEY = uint256(keccak256("landmarks.seller"));
    address private constant BUYER = address(uint160(uint256(keccak256("landmarks.buyer"))));
    address private constant FRIEND = address(uint160(uint256(keccak256("landmarks.friend"))));

    /// @notice Prints one line of a report.
    event log(string text);

    /// @notice Copies mainnet at the block `LANDMARKS_BLOCK`, through the node `LANDMARKS_RPC`.
    function setUp() public {
        vm.createSelectFork(vm.envString("LANDMARKS_RPC"), vm.envUint("LANDMARKS_BLOCK"));
        vm.deal(BUYER, 100 ether);
    }

    /// @notice L1: a coin transfer reads 21,000 on every rule set: the meter's control.
    /// forge-config: default.isolate = true
    function test_L1_coinTransfer() public {
        _price("coin transfer", BUYER, 0x1111111111111111111111111111111111111111, 1 ether, "");
    }

    /// @notice L2: a transfer of USDC to a wallet that holds none, then to the same wallet again.
    /// forge-config: default.isolate = true
    function test_L2_tokenTransfer() public {
        _send(BUYER, POOL_MANAGER, 1_000e6);
        _price("USDC transfer, first time", BUYER, address(USDC), 0, abi.encodeCall(IERC20.transfer, (FRIEND, 100e6)));
        _price("USDC transfer", BUYER, address(USDC), 0, abi.encodeCall(IERC20.transfer, (FRIEND, 100e6)));
    }

    /// @notice L3: a transfer of USDT to a wallet that already holds it.
    /// forge-config: default.isolate = true
    function test_L3_otherTokenTransfer() public {
        vm.prank(POOL_MANAGER, POOL_MANAGER);
        (bool ok,) = address(USDT).call(abi.encodeCall(IERC20.transfer, (BUYER, 1_000e6)));
        require(ok);
        _price("USDT transfer, first time", BUYER, address(USDT), 0, abi.encodeCall(IERC20.transfer, (FRIEND, 100e6)));
        _price("USDT transfer", BUYER, address(USDT), 0, abi.encodeCall(IERC20.transfer, (FRIEND, 100e6)));
    }

    /// @notice L4: one ETH for USDC on Uniswap V4, through the router Uniswap's app uses, twice.
    /// forge-config: default.isolate = true
    function test_L4_swapV4() public {
        bytes memory data = abi.encodeCall(IUniversalRouter.execute, (hex"10", _inputsV4(), type(uint256).max));
        _price("Uniswap V4 swap, first time", BUYER, address(ROUTER), 1 ether, data);
        _price("Uniswap V4 swap", BUYER, address(ROUTER), 1 ether, data);
        require(USDC.balanceOf(BUYER) > 0);
    }

    /// @notice L5: one ETH for USDC on Uniswap V3's pool of 0.05%, through the same router, twice.
    /// forge-config: default.isolate = true
    function test_L5_swapV3() public {
        bytes[] memory inputs = new bytes[](2);
        inputs[0] = abi.encode(address(2), 1 ether);
        inputs[1] = abi.encode(BUYER, 1 ether, uint256(1), abi.encodePacked(WETH, uint24(500), address(USDC)), false);
        bytes memory data = abi.encodeCall(IUniversalRouter.execute, (hex"0b00", inputs, type(uint256).max));
        _price("Uniswap V3 swap, first time", BUYER, address(ROUTER), 1 ether, data);
        _price("Uniswap V3 swap", BUYER, address(ROUTER), 1 ether, data);
        require(USDC.balanceOf(BUYER) > 0);
    }

    /// @notice L6: an NFT listed on OpenSea bought with ETH, by a buyer that owns none, then by one that does.
    /// forge-config: default.isolate = true
    function test_L6_saleOfAPenguin() public {
        _sales("OpenSea sale, Pudgy Penguins", PENGUINS);
    }

    /// @notice L7: the same sale in a collection written another way.
    /// forge-config: default.isolate = true
    function test_L7_saleOfAnAzuki() public {
        _sales("OpenSea sale, Azuki", AZUKI);
    }

    function _sales(string memory what, IERC721 nft) private {
        address seller = vm.addr(SELLER_KEY);
        // Three tokens, so that the seller still owns one after both sales
        uint256[3] memory ids;
        uint256 n;
        for (uint256 id = 100; n < 3; id += 37) {
            address owner = nft.ownerOf(id);
            if (owner.code.length != 0) continue;
            vm.prank(owner, owner);
            nft.transferFrom(owner, seller, id);
            ids[n++] = id;
        }
        vm.prank(seller, seller);
        nft.setApprovalForAll(CONDUIT, true);
        bytes memory first = _order(seller, address(nft), ids[0]);
        bytes memory second = _order(seller, address(nft), ids[1]);
        _price(string.concat(what, ", first time"), BUYER, address(SEAPORT), 1 ether, first);
        _price(what, BUYER, address(SEAPORT), 1 ether, second);
        require(nft.ownerOf(ids[0]) == BUYER && nft.ownerOf(ids[1]) == BUYER);
    }

    /// @dev The call that buys `id` for one ETH, 1% of it to OpenSea, from a listing `seller` signed. It goes through
    ///      `fulfillAdvancedOrder`, the entry point most purchases on mainnet use.
    function _order(address seller, address nft, uint256 id) private view returns (bytes memory data) {
        ISeaport.OrderComponents memory o;
        o.offerer = seller;
        o.offer = new ISeaport.OfferItem[](1);
        o.offer[0] = ISeaport.OfferItem(2, nft, id, 1, 1);
        o.consideration = new ISeaport.ConsiderationItem[](2);
        o.consideration[0] = ISeaport.ConsiderationItem(0, address(0), 0, 0.99 ether, 0.99 ether, payable(seller));
        o.consideration[1] = ISeaport.ConsiderationItem(0, address(0), 0, 0.01 ether, 0.01 ether, OPENSEA_FEES);
        o.endTime = block.timestamp + 30 days;
        o.salt = id;
        o.conduitKey = CONDUIT_KEY;
        o.counter = SEAPORT.getCounter(seller);
        (, bytes32 domain,) = SEAPORT.information();
        (uint8 v, bytes32 r, bytes32 s) =
            vm.sign(SELLER_KEY, keccak256(abi.encodePacked(hex"1901", domain, SEAPORT.getOrderHash(o))));

        ISeaport.AdvancedOrder memory a;
        a.parameters = ISeaport.OrderParameters(
            o.offerer, o.zone, o.offer, o.consideration, o.orderType, 0, o.endTime, 0, o.salt, o.conduitKey, 2
        );
        a.numerator = 1;
        a.denominator = 1;
        a.signature = abi.encodePacked(r, s, v);
        return abi.encodeCall(
            ISeaport.fulfillAdvancedOrder, (a, new ISeaport.CriteriaResolver[](0), bytes32(0), address(0))
        );
    }

    /// @dev Swap, settle the whole debt, take the whole credit: what Uniswap's app sends for a V4 swap of one pool.
    function _inputsV4() private pure returns (bytes[] memory inputs) {
        bytes[] memory steps = new bytes[](3);
        steps[0] = abi.encode(
            uint256(0x20), address(0), address(USDC), uint24(500), int24(10), address(0), true, uint128(1 ether), uint128(1), uint256(0x120), uint256(0)
        );
        steps[1] = abi.encode(address(0), uint256(1 ether));
        steps[2] = abi.encode(address(USDC), uint256(1));
        inputs = new bytes[](1);
        inputs[0] = abi.encode(abi.encodePacked(hex"060c0f"), steps);
    }

    function _send(address to, address from, uint256 amount) private {
        vm.prank(from, from);
        USDC.transfer(to, amount);
    }

    /// @dev Sends one call as a transaction of its own and prints what the engine says it used.
    function _price(string memory what, address sender, address target, uint256 value, bytes memory data) private {
        require(vm.isIsolateMode(), "a test that prices a call is isolated");
        vm.prank(sender, sender);
        (bool ok,) = target.call{value: value}(data);
        Vm.Gas memory g = vm.lastFrameGas();
        require(ok, what);
        uint256 state = uint256(int256(g.gasStateUsed));
        uint256 refund = uint256(int256(g.gasRefunded));
        string memory text = string.concat("GAS|", what, "|", vm.toString(uint256(g.gasTotalUsed)), "|", vm.toString(state));
        emit log(string.concat(text, "|", vm.toString(refund), "|", vm.toString(uint256(g.gasTotalUsed) + state - refund)));
    }
}
