"""Which features this app has, and where the first trace of each one is.

A row of an audit firm's list is often about one feature: a signature, a price feed, a bridge, a loan, a proxy. An app
without that feature cannot have the bug, and this file is the one place that says so. For each feature it answers one
of three words:

    present   the code shows it: the file, the line and what stands there
    unsure    something stands there that could be the feature, and the reader cannot tell. It counts as present
    absent    every place below was read, and none of them shows it

What is read, for every feature:

    1. the facts the indexer took from the compiler's tree (a call to `ecrecover`, a low-level call, a delegatecall)
    2. every name in the sources of the app: contracts, functions, variables, parameters, errors, strings. Comments and
       the paths of the imports are left out: a comment that says "no oracle" is no oracle
    3. the code of the libraries the app inherits, creates or calls, followed from call to call by name. A library file
       that is imported and never used adds nothing
    4. shapes that need no name: a number another contract answers, a signature's three words as parameters, a list of
       hashes, a call whose target and data are handed in, a number that a division gave and that is credited to somebody

What it cannot see, so that nobody takes `absent` for more than it is:

    - a feature that lives in another contract, which the app calls through an interface under a name that says nothing
      and that gives back nothing a shape above would show
    - a feature written under names that say nothing at all, where no shape above fits: a loan whose code calls it by
      no word of the trade, a poll that is counted as "points"
    - a proxy put in front of the app by a script that is not in the folder
    - what a file in another language does (Vyper, Yul, Huff), what a long piece of ready-made bytecode does, and what
      an imported file that is not on the disk does. When the folder has one of these, NOTHING is absent: every feature
      is unsure, and the reason names that file

Nothing here is an opinion about the code: a feature that is present is no fault, and one that is absent proves only that
a question about it cannot be asked of this code.
"""
import os
import re

import depend

SHOWN = 3                       # traces kept for each feature: the first one answers, the others help who reads
OTHER_CODE = (".vy", ".vyi", ".yul", ".huff", ".fe", ".etk", ".cairo", ".sol.txt")
SKIP = {"node_modules", "out", "cache", "artifacts", "broadcast", "typechain", "typechain-types", ".git"}

# key: (title: "no trace of <title> in the code",
#       what was looked for, as the page says it,
#       a pattern for a name written as one word of small letters ("latestRoundData" is "latestrounddata"),
#       a pattern for the same name cut into its words, each with a space on both sides (" latest round data "),
#       a pattern for the text itself,
#       the kinds of facts of the index that show it)
# A word stands here when a contract with the feature is likely to use it. A word too many costs a question that a person
# answers; a word too few costs a wrong answer. So the lists are long, and a doubtful word is in them.
FEATURES = {
    "signature": ("a signature check",
                  "`ecrecover`, the precompiles at address 1 and 256, `isValidSignature`, `permit`, the libraries that check a signature, the three words `v`, `r`, `s` as parameters, bytes called `sig`, and every name with a word such as signer, signature, digest, nonces or EIP-712",
                  r"ecrecover|ecdsa|(?<!encodewith)(?<!function)signature|eip712|erc712|1271|typeddata|typehash|domainseparator|isvalidsig|secp256|p256|webauthn|passkey|bls12|blsverify|schnorr|ed25519|permit(?!t(ed|ing))|falcon|dilithium|cosign",
                  r" (sign|signers?|signs|recover(ed|s)?|digests?|vouchers?|attest(ed|er|ers|ation|ations)?|nonces) | signed (message|hash|by|data|payload|order|quote|digest|price)",
                  r"\bbytes(?:32)?\s+(?:calldata\s+|memory\s+|storage\s+)?\w*[sS]igs?\b|\baddress\s*\(\s*(?:uint160\s*\(\s*)?(?:0x0*1|1|0x0*100|256)\s*\)|\b0x0{39}1\b",
                  ("ecrecover", "sig1271", "permit")),
    "merkle": ("a Merkle proof or a zero-knowledge proof",
               "a list of hashes handed in, the libraries that check a proof, and every name with a word such as proof, root, leaf or nullifier",
               r"merkle|verifyproof|nullifier|snark|stark|groth|plonk|zkproof|zkverif", r" (proofs?|roots?|leaf|leaves|witness|siblings?|zk|circuit) ", r"", ()),
    "feed": ("a price feed or another price from outside",
             "the calls that read a feed, every number another contract answers, every low-level call whose answer is read, every number a person writes that no name says is a fee, a limit or a time, and every name with a word such as oracle, aggregator or price feed",
             r"oracle|aggregator|pricefeed|datafeed|latestround|latestanswer|pyth|chronicle|redstone|api3|chainlink|heartbeat|fairvalue|navper|proofofreserve", r" (feeds?(?! back)|stale(ness)?|usd|eur) ", r"", ("feedread",)),
    "price": ("a price of any kind",
              "every name with a word such as price, rate, quote, worth or valuation",
              r"oracle|pricefeed|exchangerate|valuation|fairvalue|navper|sqrtprice|twap", r" (prices?|priced|pricing|quot(e|es|ed|er)|rates?|nav|worth|valued|usd|eur|median|peg|depeg|ratio) ", r"", ()),
    "ammprice": ("a price or a balance read from a pool",
                 "the calls that read a pool, a raw read of another contract's storage, every number another contract answers, and every name with a word such as pool, pair, reserve, tick or spot",
                 r"slot0|getreserves|sqrtprice|twap|cumulative|spotprice|virtualprice|extsload|reserve0|reserve1|uniswap|balancer|sushi|pancake|poolmanager|poolkey|poolid",
                 r" (pools?|pairs?|reserves?|amms?|dex|ticks?|spot|observe|observations?|lps?|liquidity) ", r"", ()),
    "lending": ("lending or liquidation",
                "every name with a word of a loan (borrow, lend, loan, debt, owe, repay, liquidate, leverage, margin, health, solvent, seize), a deposit held as a person's collateral, and a payment out that raises what one account has against it",
                r"borrow|loan|debt|liquidat(?!eliquidity)|repay|repaid|leverag|mortgage|foreclos|undercollat|overcollat|collateralfactor|collateralratio|creditline|interestrate|healthfactor|solven|seiz|pawn",
                r" (lends?|lent|lenders?|lending|margin|ltv|lltv|health|healthy|unhealthy|owes?|owing|cdps?|troves?|vaults? debt|pledges?|pledged|overdue|maturity|instal(l)?ments?|principal owed|wipe|bite|bark|dart|dink) ", r"", ()),
    "leverage": ("a leveraged position",
                 "every name with a word such as leverage, margin, funding rate, open interest, notional or profit and loss, and names that speak of both a long and a short",
                 r"leverag|perpetuals|perpetualswap|fundingrate|fundingindex|openinterest|marginaccount|notional|unrealis|unrealiz",
                 r" (margin|margins|perps?|pnl) ", r"", ()),
    "flashloan": ("a flash loan given or taken",
                  "every name with the word flash, and an entry point that pays out, calls back whoever called with their bytes, and takes in again",
                  r"flash|3156", r"", r"", ()),
    "bridge": ("a bridge or a message from another chain",
               "the entry points the bridges call (`lzReceive`, `ccipReceive`, `handle` and the others), an entry point that takes the number of a chain beside a message, one that takes bytes from one fixed sender, and every name with a word of the trade",
               r"bridge|layerzero|lzreceive|lzcompose|ccip|wormhole|axelar|hyperlane|crosschain|crossdomain|xchain|messenger|relaymessage|onoftreceived|sgreceive|xreceive|receivemessage|sendmessage|l1message|l2message|interchain|outbox|inbox|guardianset|chainselector|mailbox|cctp|teleport|omnichain|rollup|l1token|l2token|l1tol2|l2tol1|superchain|lightclient|blockheader",
               r" (relay|relayed|relayers?|relays|vaa|eid|peers?|messages?(?! hash)|l1|l2|chains?|domains?|origin chain|remote) ", r"", ()),
    "vote": ("a vote or a proposal",
             "every name with a word such as vote, proposal, quorum, ballot, governor or multisig, and an entry point that runs a call kept in storage",
             r"propos(al|e|er|ing|ition)|quorum|governor|governance|multisig|referendum|delegatee|getpastvotes|getpriorvotes|votingpower|voteescrow",
             r" (votes?|voters?|voting|voted|ballots?|polls?|polling|tally|tallies|ayes?|nays?|council|senate|motions?|confirmations?|abstain|against|in favou?r|supporters?|constituents?|elect(ion|ed|or|ors)?) ", r"", ()),
    "timelock": ("a timelock",
                 "every name with a word such as timelock, delay, queue, pending, scheduled or eta",
                 r"timelock|timedelay", r" (delay|delays|delayed|eta|queue|queued|queues|scheduled|scheduler|grace|pending|executable|ready at|valid at|effective|not before) ", r"", ()),
    "upgrade": ("code that can be replaced after the deployment",
                "a delegatecall to an address that can change, the upgrade libraries and their functions, a proxy in the deploy scripts, a contract written to stand behind a proxy, and an `initialize` that no code of the app calls",
                r"upgrad|beacon(?!root)|proxiable|diamond|facetcut|1967|uups|initializable|setimplementation|changeimplementation|newimplementation|metamorphic", r" (reinitiali[sz]\w*|new impl|set impl|set code|update code|set logic|new logic) ", r"", ()),
    "parts": ("a stored address of a contract that a person can replace",
              "every address the app calls and a person can write", r"", r"", r"", ()),
    "proxy": ("a proxy, or a delegatecall to other code",
              "every `delegatecall` and `callcode`, in Solidity and in assembly, a proxy in the deploy scripts, and every name with a word such as proxy, implementation or facet",
              r"delegatecall|callcode|proxy|proxies|upgrad|beacon(?!root)|diamond|facet|1967|7702|uups|initializable", r" (implementation|implementations|impl|logic) ", r"\bdelegatecall\b|\bcallcode\b", ("delegatecall",)),
    "clone": ("a clone (a small proxy made by a factory)",
              "the clone libraries, a `create` or `create2` in assembly, the bytes of a minimal proxy, and every name with the word clone",
              r"clone|1167|minimalproxy|363d3d373d3d3d363d|5af43d82803e903d91602b57fd5bf3|3d602d80600a3d3981f3", r" (master copy|mastercopy|template|templates|blueprint|blueprints) ", r"", ()),
    "initializer": ("an `initialize` function",
                    "every name with a word such as initialize, init or setup",
                    r"initiali[sz]|reinit", r" (init|inits|setup|set up) ", r"", ()),
    "wallet": ("a smart account (ERC-4337, ERC-7579 or EIP-7702)",
               "the functions those standards fix (`validateUserOp`, `validatePaymasterUserOp`, `onInstall`, `executeFromModule` and the others), an entry point that makes a call whose target and data are handed in, and every name with a word of the trade",
               r"userop|useroperation|enablemodule|gnosissafe|safewallet|isafe$|socialrecovery|paymaster|4337|7579|6900|7702|^i?entrypoint(v\d+)?$|onlyentrypoint|handleops|oninstall|onuninstall|ismoduletype|executefrommodule|executefromexecutor|exectransaction|sessionkey|installmodule|smartaccount|smartwallet|accountfactory|walletfactory|validationdata|bundler|accountabstraction",
               r" (user op|user ops|session keys?|smart wallets?|recovery) ", r"", ()),
    "forwarder": ("a trusted forwarder (ERC-2771)",
                  "a `_msgSender` of the app's own, the ERC-2771 library, and every name with a word such as forwarder, relayer or gasless",
                  r"forwarder|2771|metatransaction|metatx|relayrequest|gasless", r" (relayers?|meta tx|trusted caller) ", r"\bfunction\s+_msgSender\b", ()),
    "nft": ("an NFT",
            "the functions and the libraries of ERC-721 and ERC-1155, and every name with a word such as NFT or token id",
            r"erc721|erc1155|erc404|nft|tokenuri|tokenid|ownerof|onerc721|onerc1155|setapprovalforall|isapprovedforall|safebatchtransfer|collectible|punk|80ac58cd|d9b67a26|150b7a02|f23a6e61", r" (token ids?|nfts?) ", r"", ()),
    "shares": ("shares minted against what a vault holds",
               "the functions and the libraries of ERC-4626, every name with the word share, and a number that a division gave and that is then minted or credited to an account",
               r"share|4626|converttoassets|totalassets|pricepershare|exchangerate|previewdeposit|previewmint|previewredeem|previewwithdraw|virtualassets", r"", r"", ()),
    "trade": ("a trade, a pool or an order",
              "the calls to a pool or a router, every call that changes another contract and is no token's, and every name with a word such as swap, pool, liquidity, router, tick or order",
              r"swap|liquidity|uniswap|sushi|balancer|pancake|amountout|amountin|slippage|router|sqrtprice|minout|minreceived|exactinput|exactoutput|poolkey|poolmanager|reserve0|reserve1|marketmak",
              r" (pools?|pairs?|amms?|dex|ticks?|trades?|traders?|trading|traded|orders?|buy|buys|buyers?|bought|sell|sells|sellers?|sold|sale|exchanges?|markets?|makers?|takers?|fills?|filled) ", r"", ()),
    "auction": ("an auction",
                "every name with a word such as auction, bid, highest, offer or lot",
                r"auction|bidder|outbid|highestbid|reserveprice|startingprice|startprice", r" (bids?|bidding|highest|leaders?|offers?(?! (ownership|owner|admin|role))|lots?|dutch|top (offer|payer|amount)) ", r"", ()),
    "reveal": ("a choice that is hidden first and opened later",
               "a hash compared with a stored one, and every name with a word such as commit, reveal, secret or sealed",
               r"commit|reveal|secret|preimage|hidden", r" (sealed|blind|blinded|salted|unseal) ", r"", ()),
    "outside": ("a call to another protocol",
                "every call to a contract that is not the app's own and is no token, and every low-level call whose target the reader cannot place", r"", r"", r"", ()),
    "random": ("a random draw",
               "the block's own values used as chance, a remainder taken from a hash, a block number or a time, the random services, and every name with a word such as random, seed, winner or ticket",
               r"random|randao|lotter|raffle|vrf|jackpot|gambl|casino|coinflip|shuffle|entropy", r" (dice|rolls?|winners?|winning|luck|lucky|chance|odds|tickets?|bets?|wagers?|seeds?|drawing|rng|difficulty) ",
               r"\bblock\s*\.\s*(?:prevrandao|difficulty)\b|\bblockhash\b|\bblobhash\b|\bprevrandao\s*\(|\bdifficulty\s*\(", ("prevrandao", "blockhash", "blobhash")),
    "validator": ("a validator of Ethereum's own staking",
                  "every name with a word such as validator, beacon, withdrawal credentials or slashing",
                  r"validator|withdrawalcred|depositroot|beacon|pubkey|eigen|slashing|slashed|slasher|restak|depositcontract|consensus", r" (node operators?|bls|attesters?) ", r"\b32\s+ether\b", ()),
    "rewards": ("a reward shared out over time or by weight",
                "every number that grows with time or with a payment and is shared by a weight, and every name with a word such as reward, stake, claim, vest, yield, index or per share",
                r"reward|emission|vest(?!ige)|dividend|distribut|accru|accumul|pershare|pertoken|perweight|perunit|perliquidity|perpoint|perstake|yield|earned|earning|harvest|interest|incentive|payout|royalt|airdrop|gauge|staking|staker|boost|referr|rebate|cashback|payroll|salary|cliff",
                r" (stakes?|staked|unstake|rates?|weights?|weighted|points?|index|indexes|acc|claims?|claimed|claimable|claiming|apr|apy|drips?|streams?|streamed|epochs?|bonus|season|seasons|grants?(?! role)|streaming) ", r"", ()),
    "native": ("the native coin",
               "`payable`, `msg.value`, `receive`, a call that carries value, a read of a balance in the coin, and the libraries that send it",
               r"sendvalue|transfereth|safetransfereth|functioncallwithvalue|callvalue|selfbalance|forcesafetransfereth|weth|wrappednative|nativetoken|receiveether|sendether", r" (eth|ether|native) ",
               r"\bpayable\b|\bmsg\s*\.\s*value\b|\breceive\s*\(\s*\)\s*external|\{[^{}()]*\bvalue\s*:|\.\s*balance\b|\.\s*(?:send|transfer)\s*\(\s*[^(),]+\)|\bselfdestruct\b", ("valuecall", "ownbalance", "stipend")),
    "pause": ("a pause, a block list or another switch that stops somebody",
              "a stored value that makes an entry point refuse and that a person can write, and every name with a word such as pause, freeze, halt, emergency, blocked or allow list",
              r"paus|frozen|freez|shutdown|halt|killswitch|circuitbreaker|emergenc|suspend|disabl|guardian|blocklist|blacklist|denylist|whitelist|allowlist|sanction", r" (stop|stopped|stops|kill|killed|circuit|enabled|enable|banned|ban|blocked|denied) ", r"", ()),
    "assembly": ("assembly",
                 "every `assembly` block, in the app and in the library code it uses", r"", r"", r"\bassembly\b", ("asm", "yulgas")),
    "unchecked": ("arithmetic that is not checked",
                  "every `unchecked` block, every `assembly` block and a compiler older than 0.8", r"safemath", r"", r"\bunchecked\s*\{|\bassembly\b|\bpragma\s+solidity\b[^;]*\b0\.[4-7]\b", ("unchecked", "asm")),
    "cast": ("a conversion to a smaller or a signed number",
             "every conversion to a number type that is no `uint256`, the libraries that convert, and every `assembly` block",
             r"touint\d+|toint\d+|safecast|downcast|unsafecast", r"", r"\buint(?!256\b)\d+\s*\(|\bint\d*\s*\(|\bbytes\d+\s*\(|\bassembly\b|\btype\s+\w+\s+is\b", ("downcast", "tscast")),
    "signed": ("a signed number",
               "every `int` type, and every `assembly` block", r"", r"", r"\bint\d*\b|\bassembly\b", ()),
    "loop": ("a loop",
             "`for`, `while` and `do`, in Solidity and in assembly, in the app and in the library code it uses, a list of any kind, and a function that reaches itself",
             r"", r"", r"\b(?:for|while)\s*[({]|\bdo\s*\{|\bdelete\s+\w+\s*;|\.\s*push\s*\(|\[\s*\]\s*(?:storage|memory|calldata|public|private|internal|external)?", ("loop",)),
    "lowcall": ("a low-level call",
                "`.call`, `.staticcall`, `.delegatecall`, `.send`, and the same in assembly, in the app and in the library code it uses",
                r"functioncall|functionstaticcall|functiondelegatecall|sendvalue|trycall|excessivelysafecall", r"",
                r"\.\s*(?:call|staticcall|delegatecall|send)\s*[({]|\b(?:call|staticcall|delegatecall|callcode)\s*\(\s*[\w(]", ("lowcall", "stipend", "precompile")),
    "transient": ("transient storage",
                  "`tstore`, `tload` and the word `transient`", r"tstore|tload|transient", r"", r"\btstore\b|\btload\b|\btransient\b", ("tstore", "tload")),
    "multicall": ("several calls in one (a multicall)",
                  "every `delegatecall`, every list of `bytes`, and every name with a word such as multicall, batch or aggregate", r"multicall|delegatecall|batch|aggregate|multisend", r" (multi|bundle|bundled|calls) ", r"\bdelegatecall\b|\bbytes\s*\[\s*\]", ("delegatecall",)),
}

WORDS = re.compile(r"[A-Za-z_$][\w$]*|\b0x[0-9a-fA-F]+\b")
CUT = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
PIECES = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)
IMPORT = re.compile(r'\bimport\b([^;"\']*)(["\'])([^"\'\n]+)\2([^;]*);')
KEYWORDS = {"if", "for", "while", "return", "returns", "function", "require", "assert", "revert", "emit", "new", "mapping", "uint256", "address", "bytes", "string", "bytes32",
            "abi", "keccak256", "catch", "try", "using", "event", "error", "modifier", "constructor", "assembly", "unchecked", "type", "payable", "uint128", "uint8", "int256", "super", "this"}
# a name of `chain` that only says on which chain the contract itself stands
OWN_CHAIN = re.compile(r"^ ((initial|cached|deployment|deployed|original|current|block|this|get|the|expected|my|local) )*chain ?id( (cached|initial|start|at deploy))? $")
OWN_DOMAIN = re.compile(r" domain (separator|typehash|version|name|type|hash)| (712|eip712) domain ")
# a number another contract answers that is a count or a limit, never a price
COUNTS = re.compile(r"(length|count|size|decimals|nonces?|version|chainid|blocknumber|timestamp|index|id|number|deadline|supply|cap|max|min|limit|balance|balanceof|allowance|totalsupply)$")
# an action whose answer is what the action did, not a price somebody reads
ACTS = re.compile(r"^_?(swap|settle|modify|initiali[sz]e|deposit|withdraw|mint|burn|redeem|supply|borrow|repay|claim|harvest|collect|stake|unstake|exit|join|add|remove|transfer|take|skim|donate|send|create|deploy|open|close|"
                  r"execute|multicall|approve|wrap|unwrap|enter|leave|buy|sell|liquidate|flash)", re.I)
# the four-byte numbers of the reads that answer no price: the reads of a token, `supportsInterface`, a transfer
NO_PRICE = {"70a08231", "18160ddd", "313ce567", "dd62ed3e", "01ffc9a7", "06fdde03", "95d89b41", "a9059cbb", "23b872dd", "095ea7b3", "6352211e", "40c10f19", "42966c68", "79cc6790", "d0e30db0", "2e1a7d4d"}
TOKEN_READS = {"balanceOf", "totalSupply", "decimals", "allowance", "nonces", "granularity"}
# what a draw takes its chance from, when it takes it from the chain
REMAINDER = re.compile(r"%|\bs?mod\s*\(")
ENTROPY = re.compile(r"keccak256|[hH]ash\w*\s*\(|\bblock\s*\.\s*(?:number|timestamp|coinbase|basefee|gaslimit|prevrandao|difficulty)|\b(?:number|timestamp|coinbase|basefee|prevrandao|difficulty|gasprice)\s*\(\s*\)|\bgasprice\b|\bgasleft\b")
# a number a person writes that is a setting and no price
SETTING = re.compile(r"fee|cap|limit|max|min|delay|duration|period|cooldown|threshold|start|end|bps|percent|tax|interval|window|time|deadline|nonce|count|index|length|last|until|since|expir|paused|status|state|flag|version|balance|"
                     r"supply|allow|amount|stake|reserve|total|epoch|seconds|days|block|basis|spacing|slippage|toleran|commission|penalt|cut|split|bounty|tip|gas|quota|ceiling|floor|size|decimals|unit|precision|salt|role|id$")
# a number per account that a payment out raises, and that is a record of what was paid and no loan
PAID_OUT = re.compile(r"claimed|paid|withdrawn|released|harvested|redeemed|received|sent|spent|used|collected|distributed|unlocked|burn|nonce|count|last|total|balance|supply|allow|vest|checkpoint|index|season|epoch|swept|payout|refunded|(^|[._])(acc|cum)|era$|round|rate", re.I)
PER_PERSON = re.compile(r"msg\.sender|_msgSender|caller|user|account|owner|who|person|borrower|holder|behalf|member|from\b|to\b|\bid\b|\w+Id\b|position|trove|depositor|payer|by\b|sender|actor|safe\b|key\b|\bme\b|recipient|receiver|client|customer|taker|maker", re.I)
DIVIDES = re.compile(r"[\w)\]]\s*/\s*[\w(]|\bmulDiv\w*|\bfullMulDiv\w*|\bdiv(?:Wad|Ray|Up|Down)?\w*\s*\(|\b\w*(?:DivUp|DivDown|WadDown|WadUp)\s*\(|>>")


# ── reading text ──
def strip(text):
    """The text with its comments blanked and every line in its place. Strings stay."""
    return PIECES.sub(lambda m: m.group(0) if m.group(0)[0] in "\"'" else re.sub(r"[^\n]", " ", m.group(0)), text)


def _plain(text):
    """The same without what stands in strings, for matching braces."""
    return PIECES.sub(lambda m: m.group(0)[0] + " " * (len(m.group(0)) - 2) + m.group(0)[-1] if m.group(0)[0] in "\"'" else re.sub(r"[^\n]", " ", m.group(0)), text)


def spaced(name):
    return " " + " ".join(x.lower() for x in CUT.findall(name)) + " "


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def _close(text, at):
    """The place of the brace that closes the one at `at`."""
    depth = 0
    for m in re.compile(r"[{}]").finditer(text, at):
        depth += 1 if m.group(0) == "{" else -1
        if depth == 0:
            return m.end()
    return len(text)


class File:
    """One Solidity file as text: what it imports, and the contracts and functions in it with the place of their bodies."""

    def __init__(self, path, raw):
        self.path = path
        self.imports = [m.group(3) for m in IMPORT.finditer(strip(raw))]
        # the path of an import is no trace: whatever the file is used for is named again where it is used
        self.text = IMPORT.sub(lambda m: "import" + m.group(1) + m.group(2) + " " * len(m.group(3)) + m.group(2) + m.group(4) + ";", strip(raw))
        plain = _plain(self.text)
        self.lines = self.text.split("\n")
        self.owners, self.functions = {}, []          # name -> (kind, bases, start, end); (name, owner, start, end)
        for m in re.finditer(r"\b(abstract\s+contract|contract|library|interface)\s+([\w$]+)([^{;]*)\{", plain):
            bases = re.findall(r"([\w$.]+)\s*(?:\([^()]*(?:\([^()]*\)[^()]*)*\))?\s*(?:,|$)", re.sub(r"^\s*is\b", "", m.group(3)).strip()) if re.match(r"\s*is\b", m.group(3)) else []
            self.owners[m.group(2)] = (m.group(1).split()[-1], [b.split(".")[-1] for b in bases], m.start(), _close(plain, m.end() - 1))
        for m in re.finditer(r"\b(?:function\s+([\w$]+)|modifier\s+([\w$]+)|(constructor)\b|(fallback|receive)\s*(?=\())", plain):
            end = re.compile(r"[{;]").search(plain, m.end())
            if not end:
                continue
            stop = _close(plain, end.start()) if end.group(0) == "{" else end.end()
            owner = next((n for n, (_, _, a, b) in self.owners.items() if a <= m.start() < b), "")
            self.functions.append((m.group(1) or m.group(2) or m.group(3) or m.group(4), owner, m.start(), stop))

    def line(self, at):
        return self.text.count("\n", 0, at) + 1


class Code:
    """The app's own sources and the library code they use."""

    def __init__(self, project):
        self.project, self.blind = project, []
        self.src = {}
        for rel in project.sources(project.src):
            raw = _read(os.path.join(project.root, rel))
            if raw is None:
                self.blind.append((rel, 0, "this file could not be read"))
            else:
                self.src[rel] = File(rel, raw)
        self._others()
        self.libs = {}
        self._import(list(self.src.values()))
        self.used = self._used()                       # [(file, start, end, why)] of library code

    def _others(self):
        """Code of the app that this reader does not read."""
        for root, dirs, names in (x for d in self.project.src_folders for x in os.walk(os.path.join(self.project.root, d))):
            dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
            for n in sorted(names):
                if n.endswith(OTHER_CODE):
                    self.blind.append((os.path.relpath(os.path.join(root, n), self.project.root).replace(os.sep, "/"), 1, "this file is in a language the reader does not read"))
        for f in self.src.values():
            for m in re.finditer(r"\bhex(['\"])([0-9a-fA-F_]{400,})\1", f.text):
                self.blind.append((f.path, f.line(m.start()), "a long piece of ready-made bytecode stands here, and the reader does not read bytecode"))

    def _resolve(self, name, by):
        root = self.project.root
        tries = []
        if name.startswith("."):
            tries.append(os.path.normpath(os.path.join(os.path.dirname(by), name)))
        else:
            best = None
            for r in self.project.remappings:
                left, _, right = r.partition("=")
                context, _, prefix = left.rpartition(":")
                if name.startswith(prefix) and prefix and (not context or by.startswith(context)) and (best is None or (len(context), len(prefix)) > best[0]):
                    best = ((len(context), len(prefix)), right + name[len(prefix):])
            tries += [best[1]] if best else []
            tries += [name, *[os.path.join(x, name) for x in [*self.project.libs, "node_modules", "lib"]]]
        up = root
        for t in tries:
            if os.path.isfile(os.path.join(root, t)):
                return os.path.normpath(t).replace(os.sep, "/")
        for _ in range(4):                              # packages that stand above the project, in a monorepo
            up = os.path.dirname(up)
            at = os.path.join(up, "node_modules", name)
            if os.path.isfile(at):
                return os.path.relpath(at, root).replace(os.sep, "/")
        return None

    def _import(self, todo):
        lost = {}
        while todo:
            f = todo.pop()
            for name in f.imports:
                at = self._resolve(name, f.path)
                if at is None:
                    lost.setdefault(name, f)
                elif at not in self.src and at not in self.libs:
                    raw = _read(os.path.join(self.project.root, at))
                    if raw is None:
                        lost.setdefault(name, f)
                        continue
                    self.libs[at] = File(at, raw)
                    todo.append(self.libs[at])
        for name, f in sorted(lost.items(), key=lambda x: x[1].path):
            self.blind.append((f.path, next((n for n, l in enumerate(f.text.split("\n"), 1) if "import" in l), 1), f"`{name}`, which is imported here, was not found on the disk"))

    def _used(self):
        """The library code the app runs: what it inherits and creates, whole; what it calls, function by function."""
        whole, parts = {}, {}                           # name -> [(file, start, end, bases)] ; function name -> [(file, owner, start, end)]
        free = {}
        for f in self.libs.values():
            for n, (kind, bases, a, b) in f.owners.items():
                whole.setdefault(n, []).append((f, kind, bases, a, b))
            for n, owner, a, b in f.functions:
                (parts.setdefault(owner, {}) if owner else free).setdefault(n, []).append((f, a, b))
        out, seen, todo = [], set(), []

        def take(f, a, b, why):
            if (f.path, a, b) not in seen:
                seen.add((f.path, a, b))
                out.append((f, a, b, why))
                todo.append((f.text[a:b], f))

        def inherit(name, why):
            for f, kind, bases, a, b in whole.get(name, ()):
                if kind == "contract" and (f.path, a, b) not in seen:
                    take(f, a, b, why)
                    for x in bases:
                        inherit(x, why)

        for f in self.src.values():
            for _, (_, bases, _, _) in f.owners.items():
                for x in bases:
                    inherit(x, "inherited")
            for m in re.finditer(r"\bnew\s+([\w$.]+)|\btype\s*\(\s*([\w$.]+)\s*\)\s*\.\s*(?:creationCode|runtimeCode)", f.text):
                inherit((m.group(1) or m.group(2)).split(".")[-1], "created")
            todo.append((f.text, f))
        while todo:
            text, f = todo.pop()
            names = set(WORDS.findall(text))
            # a library named in the file, or the one this text itself stands in
            near = set(WORDS.findall(f.text)) if f.path in self.libs else names
            for lib in near & set(parts):
                if not any(kind == "library" for _, kind, *_ in whole.get(lib, ())):
                    continue
                for n in names & set(parts[lib]):
                    for g, a, b in parts[lib][n]:
                        take(g, a, b, "called")
            for n in names & set(free):
                for g, a, b in free[n]:
                    take(g, a, b, "called")
            if f.path in self.libs:
                for m in re.finditer(r"\bnew\s+([\w$.]+)", text):
                    inherit(m.group(1).split(".")[-1], "created")
        return out


# ── looking ──
def _hits(name, low, cut):
    """The two patterns of a feature against one name."""
    return bool(low and low.search(name[0]) or cut and cut.search(name[1]))


def _names(text, line_of):
    """{name: (its small letters, its words, the first place)}"""
    out = {}
    for m in WORDS.finditer(text):
        n = m.group(0)
        if n not in out and n not in KEYWORDS:
            out[n] = (n.lower().replace("_", "").replace("$", ""), spaced(n), line_of(m.start()))
    return out


def _span(f, a, b):
    base = f.line(a)
    text = f.text[a:b]
    return text, lambda at: base + text.count("\n", 0, at)


def _of_chain(key, name):
    """A word that is about another chain, and not the contract's own chain id or its EIP-712 domain."""
    return key != "bridge" or not (OWN_CHAIN.match(name[1]) or name[0] in ("chainid", "block") or OWN_DOMAIN.search(name[1]))


def _source(index, fns):
    return [f for f in fns.values() if f.get("where") == "src" and f.get("contractKind") != "interface"]


def _ours(fact, index):
    """Is the contract this call goes to the app's own? A contract or a library of the sources, or an interface one of the
    app's contracts inherits. An interface that only HAS the same functions as one of them is not: a router of somebody
    else can be called through it."""
    if fact.get("self") or fact.get("why") == "the contract itself":
        return True
    if fact["k"] != "extcall":
        return False
    c = index["contracts"].get(fact.get("to", ""))
    if not c or c.get("where") != "src":
        return False
    return c["kind"] != "interface" or any(x.get("where") == "src" and x["kind"] == "contract" and c["name"] in x.get("linearNames", []) for x in index["contracts"].values())


def shapes(index, code, dep):
    """What could be a feature under any name: {feature: [(file, line, what)]}. A finding here is never sure."""
    out = {}
    fns = index.get("functions", {})
    own = _source(index, fns)

    def say(keys, file, line, what):
        for k in keys:
            if not any(x[0] == file and x[1] == line for x in out.setdefault(k, [])):
                out[k].append((file, line, what))
    text_of = {}
    for f in own:
        t = code.src.get(f["file"])
        text_of[f["id"]] = "\n".join(t.text.split("\n")[f["line"] - 1:f["endLine"]]) if t else ""
    num = re.compile(r"^u?int\d*$")
    ones = _ones(code)
    for f in own:
        types = [p[0] for p in f.get("params", [])]
        names = {p[1] for p in f.get("params", []) if len(p) > 1 and p[1]}
        text = text_of[f["id"]]
        if "uint8" in types and types.count("bytes32") >= 2:
            say(["signature"], f["file"], f["line"], f"`{f['short']}` takes a uint8 and two bytes32, the shape of a signature")
        if any(re.match(r"bytes32\[", t) for t in types) and {"keccak", "extcall", "lowcall"} & {ft["k"] for ft in f.get("facts", [])} | {"keccak"} & set(f.get("reach", {}).get("facts", [])):
            say(["merkle"], f["file"], f["line"], f"`{f['short']}` takes a list of bytes32, the shape of a proof")
        for ft in f.get("facts", []):
            k = ft.get("k")
            if k == "extcall" and not _ours(ft, index):
                g = fns.get(str(ft.get("fnId") or "")) or {}
                gives, takes = [r[0] for r in g.get("returns", [])], [p[0] for p in g.get("params", [])]
                fn, to = ft.get("fn", ""), re.sub(r"@\S+", "", ft.get("toText") or ft.get("to", ""))
                call = f"`{to}.{fn}()`"
                if fn not in TOKEN_READS and not COUNTS.search(fn.lower()) and (not g or any(num.match(t) or "struct" in t or (t[:1].isupper() and t.rstrip("[]") not in ("",)) for t in gives)):
                    act = not ft.get("view") and ACTS.search(fn)
                    say(["ammprice"] if act else ["feed", "ammprice"], f["file"], ft["line"], f"{call} gives a number of another contract, which can be a price")
                    if not act and fn not in depend.ORACLE_FNS | depend.AMM_FNS and not re.search(r"asset|share|price|rate", fn, re.I):
                        say(["random"], f["file"], ft["line"], f"{call} gives a number of another contract, which can be a drawn one")
                if (not g and not ft.get("view")) or any(t in ("bytes",) for t in takes) and any(t in ("bool", "bytes4", "address", "bytes32") for t in gives):
                    say(["signature", "merkle"], f["file"], ft["line"], f"{call} hands bytes to another contract and hears yes or no: what it checks can be a signature or a proof")
                if not ft.get("view") and fn not in depend.TOKEN_FNS | {"onERC721Received", "supportsInterface", "forceApprove", "increaseAllowance", "decreaseAllowance"} and not re.match(r"^(payable\()?(msg\.sender|_msgSender\(\))", ft.get("atName") or to):
                    say(["trade"], f["file"], ft["line"], f"{call} changes another contract, which can be a trade")
                if f.get("entry") and any(t == "bytes" for t in takes) and re.search(r"msg\.sender|_msgSender|" + "|".join(map(re.escape, names)) if names else r"msg\.sender|_msgSender", to):
                    money = f.get("money") or {}
                    if money.get("pays"):
                        say(["flashloan"], f["file"], ft["line"], f"`{f['short']}` pays out and calls back an address of the caller's choice with their bytes")
            elif k == "lowcall" and not _ours(ft, index):
                target = str(ft.get("to") or "")
                asked = set(re.findall(r"\b0x([0-9a-fA-F]{8})(?:0{56})?\b", text)) | {x for x in re.findall(r"\.(\w+)\s*\.\s*selector|encodeCall\s*\(\s*\w+\s*\.\s*(\w+)", text) for x in x if x}
                if ft.get("op", "").endswith("delegatecall") and ft.get("target") == "fixed" or asked and all(x.lower() in NO_PRICE or x in TOKEN_READS or x in depend.TOKEN_FNS for x in asked):
                    pass                              # code of the app's own library, or a question whose number is known
                elif re.search(r"abi\.decode|mload|returndatacopy", text):
                    say(["feed", "ammprice"], f["file"], ft["line"], f"`{f['short']}` makes a low-level call and reads what comes back, which can be a price")
                if not re.search("delegate|static", ft.get("op", "")) and names & set(WORDS.findall(target)) and _handed(f, code)[1] and any(e.get("entry") and all(_handed(e, code)) for e in own if e["id"] == f["id"] or f["id"] in e.get("reach", {}).get("ids", [])):
                    say(["wallet", "trade"], f["file"], ft["line"], f"`{f['short']}` calls an address that is handed in, with bytes that can be handed in too")
                if f.get("entry") and "delegatecall" not in ft.get("op", "") and not names & set(WORDS.findall(target)):
                    say(["vote", "timelock", "trade"], f["file"], ft["line"], f"`{f['short']}` makes a low-level call to `{target or 'an address it keeps'}`, which can be a call somebody approved earlier")
                if ones & set(WORDS.findall(target)):
                    say(["signature"], f["file"], ft["line"], f"`{target}` is 1 or 256, the address of a precompile that checks a signature")
            elif k == "precompile":
                say(["signature"], f["file"], ft["line"], f"a call to a precompile ({ft.get('what') or ft.get('to') or ''})".replace(" ()", ""))
            elif k == "create" and re.search(r"assembly|raw|create2?\b", str(ft.get("how", ""))) and "new" not in str(ft.get("how", "")):
                say(["clone"], f["file"], ft["line"], "a contract is made from raw bytes, which can be the bytes of a clone")
        for m in re.finditer(r"\b(create2?)\s*\(", text) if "assembly" in text else ():
            say(["clone"], f["file"], f["line"] + text.count("\n", 0, m.start()), "a contract is made from raw bytes, which can be the bytes of a clone")
        money = f.get("money") or {}
        if f.get("entry") and money.get("takes") and money.get("pays"):
            say(["trade"], f["file"], f["line"], f"`{f['short']}` takes value in and pays value out in one call, which can be a trade")
        if f["id"] in f.get("reach", {}).get("ids", []):
            say(["loop"], f["file"], f["line"], f"`{f['short']}` reaches itself again")
        chance = _drawn(text, any(ENTROPY.search(text_of.get(c["from"], "")) for c in f.get("calledBy", [])) and names)
        if chance is not None:
            say(["random"], f["file"], f["line"] + text.count("\n", 0, chance), f"`{f['short']}` works on a hash, a block value or a time the way a draw does")
        # an entry point that the code of another chain, or its messenger, could be the one to call
        if f.get("entry") and f.get("mutating") and "bytes" in types:
            guard = f.get("guard") or {}
            if any(re.match(r"^(uint16|uint32|uint64|string)$", t) for t in types):
                say(["bridge"], f["file"], f["line"], f"`{f['short']}` takes a short number or a text beside bytes, the shape of a message from another chain")
            if not guard.get("open") and any(b.get("kind") in ("key", "unknown", "outside") for b in guard.get("by", [])):
                say(["bridge"], f["file"], f["line"], f"`{f['short']}` takes bytes from one fixed sender, which can be a messenger")
        if f.get("name") == "initialize" and f.get("entry") and not any(fns.get(str(c["from"]), {}).get("where") == "src" for c in f.get("calledBy", [])):
            say(["upgrade", "proxy", "clone"], f["file"], f["line"], f"no code of the app calls `{f['short']}`: a contract with such a function often stands behind a proxy")
        if any(re.search(r"[=!]=", m.group(0)) and re.search(r"keccak256|sha256", m.group(0)) for m in re.finditer(r"[^;{}]+", text)) or re.search(r"(\w+)\s*=\s*keccak256\s*\([^;]*;(?=.*[=!]=\s*\1\b|.*\b\1\s*[=!]=)", text, re.S):
            say(["reveal"], f["file"], f["line"], f"`{f['short']}` compares a hash it computes, which can be a hidden choice that is opened")
    # a number a person writes, whose name does not say that it is a setting
    for f in own:
        if not (f.get("entry") and f.get("mutating")):
            continue
        guard = f.get("guard") or {}
        if guard.get("open"):
            continue
        for i in [f["id"], *f.get("reach", {}).get("ids", [])]:
            g = fns.get(str(i)) or {}
            numbers = {p[1] for p in g.get("params", []) if len(p) > 1 and num.match(p[0])}
            for w in g.get("writes", []):
                name = w["field"].split(".")[-1]
                line = code.src[g["file"]].text.split("\n")[w["line"] - 1] if g.get("file") in code.src else ""
                if numbers & set(WORDS.findall(line.split("=", 1)[-1])) and "=" in line and not SETTING.search(name.lower()):
                    say(["feed"], g["file"], w["line"], f"`{f['short']}` lets one person write `{w['field']}`, a number whose name does not say that it is a fee, a limit or a time")
    _outside(index, own, code, say)
    _credited(own, text_of, say)
    _owed(own, fns, text_of, say)
    _pledged(code, say)
    _both(code, say)
    return out


def _outside(index, own, code, say):
    """A call to a contract that is neither the app's own nor a token."""
    tokens = depend.TOKEN_FNS | TOKEN_READS | {"supportsInterface", "forceApprove", "name", "symbol", "onERC721Received", "onERC1155Received"}
    for f in own:
        for ft in f.get("facts", []):
            if _ours(ft, index):
                continue
            if ft.get("k") == "extcall" and not (ft.get("fn") in tokens and depend.TOKEN_NAMES.search(ft.get("to", ""))):
                say(["outside"], f["file"], ft["line"], f"`{re.sub(r'@.*', '', ft.get('toText') or ft.get('to', ''))}.{ft.get('fn', '')}()` calls a contract that is not the app's own")
            elif ft.get("k") == "lowcall" and ft.get("target") != "fixed":
                say(["outside"], f["file"], ft["line"], f"`{f['short']}` makes a low-level call, and the reader does not know to whom")
    for f, a, b, why in code.used:
        m = re.search(r"\bI(?!ERC(20|165|721|1155|1363|2612|2981|4906)\w*\b)[A-Z]\w+\s*\([^()]*\)\s*\.|\bI(?!ERC)[A-Z]\w+\s+(?:internal\s+|private\s+|public\s+|immutable\s+)*\w+", f.text[a:b])
        if m:
            say(["outside"], f.path, f.line(a + m.start()), f"`{' '.join(m.group(0).split())[:40]}`, a call in library code the app uses")


def _handed(f, code):
    """(is a target handed to this function, are the bytes of a call?), one by one or in a struct."""
    target = data = False
    for p in f.get("params", []):
        t = re.sub(r"^(struct|contract)\s+|\s*(\[\d*\]|memory|calldata|storage)", "", p[0]).split(".")[-1].strip()
        body = next((m.group(1) for x in code.src.values() for m in [re.search(r"\bstruct\s+" + re.escape(t) + r"\s*\{([^}]*)\}", x.text)] if m), None) if re.match(r"^\w+$", t) else None
        target = target or t.startswith("address") or bool(body) or t[:1].isupper()
        data = data or t == "bytes" or bool(body and re.search(r"\bbytes\b", body))
    return target, data


def _ones(code):
    """The names that hold 1 or 256, the addresses of the precompiles that check a signature, in one step or in several."""
    given = [(m.group(1), m.group(2)) for f in code.src.values() for m in re.finditer(r"\b(\w+)\s*:?=\s*([^=;\n][^;\n]*)", f.text)]
    out = {n for n, v in given if re.match(r"^(?:\w+\s*\(\s*)*(?:0x0*1|1|0x0*100|256)\s*\)*\s*$", v)}
    while True:
        more = {n for n, v in given if n not in out and len(v) < 80 and re.match(r"^(?:\w+\s*\(\s*)*\w+\s*\)*\s*$", v) and out & set(WORDS.findall(v))}
        if not more:
            return out
        out |= more


def _drawn(text, params):
    """The place where a function takes a remainder of a hash, a block value or a time, or hashes a block value; None when
    it does neither. `params`: its parameters, when a function that calls it holds such a value."""
    m = re.search(r"\bkeccak256\s*\([^;]*?\b(?:block\.(?!chainid)\w+|tx\.gasprice|gasleft)", text)
    if m:
        return m.start()
    known = {x.group(1) for x in re.finditer(r"(\w+)\s*:?=\s*([^;]*)", text) if ENTROPY.search(x.group(2).split("\n")[0] if ":=" in x.group(0) else x.group(2))} | set(params or ())
    for m in re.finditer(r"[^;{}]+", text):         # one statement after the other
        if REMAINDER.search(m.group(0)) and (ENTROPY.search(m.group(0)) or known & set(WORDS.findall(m.group(0)))):
            return m.start() + len(m.group(0)) - len(m.group(0).lstrip())
    return None


def _both(code, say):
    """A feature that only two words together show: a long beside a short."""
    long, short = (next(((f.path, f.line(m.start())) for f in code.src.values() for m in WORDS.finditer(f.text) if x.search(spaced(m.group(0)))), None) for x in (re.compile(r" longs? "), re.compile(r" shorts? ")))
    if long and short:
        say(["leverage"], *long, "names here speak of a long, and others of a short")


def _credited(own, text_of, say):
    """A number a division gave, minted or credited to an account: a share, whatever it is called."""
    dividing = {f["name"] for f in own if f.get("name") and f.get("returns") and DIVIDES.search(text_of[f["id"]])}
    gives = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(dividing))) + r")\s*\(") if dividing else None
    for f in own:
        t = text_of[f["id"]]
        got = {m.group(1) for m in re.finditer(r"(\w+)\s*(?:=|\+=)\s*([^;=][^;]*);", t) if DIVIDES.search(m.group(2)) or gives and gives.search(m.group(2))}
        for m in re.finditer(r"\b(_?\w*[mM]int\w*)\s*\(([^;]*)\)\s*;|\]\s*(?:\.\w+\s*)?\+=\s*([^;]+);|\]\s*(?:\.\w+\s*)?=\s*([^;=][^;]*\+[^;]*);", t):
            what = m.group(2) or m.group(3) or m.group(4) or ""
            if got & set(WORDS.findall(what)) or DIVIDES.search(what) or gives and gives.search(what):
                say(["shares"], f["file"], f["line"] + t.count("\n", 0, m.start()), f"`{f['short']}` credits a number that a division gave, which can be a share")
                break


def _owed(own, fns, text_of, say):
    """An entry point that pays out, or mints, and raises a number it keeps for one account: that can be what the account owes."""
    ids = {f["id"] for f in own}
    for f in own:
        money = f.get("money") or {}
        if not (f.get("entry") and f.get("mutating") and money.get("pays")) or money.get("takes"):
            continue
        for i in [f["id"], *[x for x in f.get("reach", {}).get("ids", []) if x in ids]]:
            g = fns[str(i)]
            lines = text_of[i].split("\n")
            for w in g.get("writes", []):
                at = w["line"] - g["line"]
                line = lines[at] if 0 <= at < len(lines) else ""
                raised = re.search(r"([\w.]*)((?:\s*\[[^=]*\])?)\s*((?:\.\w+)*)\s*(?:\+=|=[^=;]*\+)", line)
                if raised and not PAID_OUT.search(w["field"]) and w["field"].split(".")[-1] in line and _personal(raised, w["field"], text_of[i]):
                    say(["lending"], g["file"], w["line"], f"`{f['short']}` pays out and raises `{w['field']}`: that can be what somebody owes")


def _personal(raised, field, text):
    """Is the number that is raised kept for one account? By the key it is read under, by the key its record was read
    under in this function, or by the name of the record's type."""
    if raised.group(2):
        return bool(PER_PERSON.search(raised.group(2)))
    record = raised.group(1).split(".")[0]
    came = re.search(r"\bstorage\s+" + re.escape(record) + r"\s*=\s*[^;]*\[([^;]*)\]", text) if record else None
    return bool(PER_PERSON.search(came.group(1)) if came else re.search(r"user|account|position|person|holder|borrow|member|trove|vault|loan|deal|client", field.split(".")[0], re.I) and "." in field)


def _pledged(code, say):
    """A deposit held as the collateral of one person. The word alone is no loan: a treasury that a holder redeems calls
    what stands behind its token the same."""
    for f in code.src.values():
        for m in re.finditer(r"\b\w*[cC]ollateral\w*\s*\[([^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*)\]|\]\s*\.\s*\w*[cC]ollateral\w*", f.text):
            if m.group(1) is None or PER_PERSON.search(m.group(1)):
                say(["lending"], f.path, f.line(m.start()), "collateral is kept for one person or one position")


def run(index, project, dep=None):
    """{"features": {key: {title, state, traces: [{file, line, what, sure}], looked, also}}, "read": {files, functions, libs},
    "blind": [...], "code": the sources that were read, for who searches them further}"""
    code = Code(project)
    if dep is None:
        dep = depend.run(index, project)
    fns = index.get("functions", {})
    own = _source(index, fns)
    maybe = shapes(index, code, dep)
    src = [(f, _names(f.text, f.line)) for f in code.src.values()]
    lib = []
    for f, a, b, why in code.used:
        text, line = _span(f, a, b)
        lib.append((f, text, line, _names(text, line), why))
    signs = dep.get("upgrade") or {}
    out = {}
    for key, (title, looked, low, cut, raw, facts) in FEATURES.items():
        low, cut, raw = (re.compile(p) if p else None for p in (low, cut, raw))
        traces = []

        def add(file, line, what, sure=True):
            if not any(t["file"] == file and t["line"] == line for t in traces):
                traces.append({"file": file, "line": int(line or 0), "what": what, "sure": sure})
        for f in own:
            for ft in f.get("facts", []):
                if ft.get("k") in facts and len(traces) < 6:
                    add(f["file"], ft["line"], FACT_SAYS.get(ft["k"], "`" + ft["k"] + "`") + f" in `{f['short']}`")
        for f, names in src:
            for n, x in names.items():
                if _hits(x, low, cut) and _of_chain(key, x):
                    add(f.path, x[2], f"the name `{n}`")
                    break
            m = raw.search(f.text) if raw else None
            if m:
                add(f.path, f.line(m.start()), f"`{' '.join(m.group(0).split())[:40]}`")
        for f, text, line, names, why in lib:
            # what a library holds for itself is no trace of a feature the app would name: the coin a safe transfer can carry,
            # the caller a base contract asks for. The three below are read in the app and in what it inherits
            if key in ("native", "forwarder", "pause") and (why == "called" or key == "forwarder"):
                continue
            for n, x in names.items():
                if _hits(x, low, cut) and _of_chain(key, x):
                    add(f.path, x[2], f"the name `{n}`, in library code the app {'uses' if why == 'called' else 'inherits' if why == 'inherited' else 'creates'}")
                    break
            m = raw.search(text) if raw else None
            if m:
                add(f.path, line(m.start()), f"`{' '.join(m.group(0).split())[:40]}`, in library code the app {'uses' if why == 'called' else 'inherits' if why == 'inherited' else 'creates'}")
        if key in ("upgrade", "proxy"):
            for part in ("sure", "delegate", "unplaced", "maybe"):
                for x in signs.get(part, ()):
                    add(x["file"], x["line"], x["what"], part == "sure")
        if key == "parts":
            for x in signs.get("parts", ()):
                add(x["file"], x["line"], x["what"])
        if key == "pause":
            for x in [p for i in dep.get("items", []) if i["kind"] == "pause" for p in i["places"]][:2]:
                add(x.get("file", ""), x.get("line", 0), "a stored value that makes an entry point refuse")
        if key == "rewards":
            for f in own:
                if f.get("earns"):
                    add(f["file"], f["line"], f"`{f['short']}` counts up what is earned")
        for file, line, what in maybe.get(key, []):
            add(file, line, what, False)
        for file, line, what in code.blind[:3]:
            add(file, line, what, False)
        traces.sort(key=lambda t: not t["sure"])
        out[key] = {"key": key, "title": title, "looked": looked, "state": "present" if traces and traces[0]["sure"] else "unsure" if traces else "absent",
                    "count": len(traces), "traces": traces[:SHOWN]}
    also = _also(code)
    if out["lending"]["state"] == "absent" and also:
        out["lending"]["also"] = also
    return {"features": out, "blind": [{"file": f, "line": n, "what": w} for f, n, w in code.blind],
            "read": {"files": len(code.src), "functions": len(own), "libs": len({f.path for f, *_ in code.used})}, "code": code}


def count(n, word):
    """`1 function`, `2 functions`."""
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def _also(code):
    """The word `collateral`, where it is named and nothing says that somebody owes against it: shown with the answer."""
    for f in code.src.values():
        m = re.search(r"\b\w*[cC]ollateral\w*\b", f.text)
        if m:
            return {"file": f.path, "line": f.line(m.start()), "what": f"`{m.group(0)}` is named here. The word alone is no loan: no name in the code says that anybody borrows, owes, repays or is liquidated, and none is kept for one person"}
    return None


FACT_SAYS = {"ecrecover": "a signer is recovered", "sig1271": "a contract is asked whether a signature is good", "permit": "`permit` is called", "feedread": "a price feed is read",
             "prevrandao": "the beacon randomness is read", "blockhash": "a block hash is read", "blobhash": "a blob hash is read", "delegatecall": "a delegatecall", "asm": "an assembly block", "yulgas": "an assembly block",
             "unchecked": "an unchecked block", "downcast": "a conversion to a smaller number", "tscast": "a time converted to a smaller number", "loop": "a loop", "lowcall": "a low-level call", "stipend": "a payment in the coin with 2,300 gas",
             "precompile": "a call to a precompile", "tstore": "transient storage is written", "tload": "transient storage is read", "valuecall": "a call that carries the coin", "ownbalance": "the contract reads its own balance in the coin"}
