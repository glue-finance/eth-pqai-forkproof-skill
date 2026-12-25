# Hexens: their public list, answered for this project

**This is not an audit by Hexens.** The firm did not see, review or sign this project. The questions come from what it published, in Forkproof's words: [Hexens/glider-skills](https://github.com/Hexens/glider-skills/tree/4e5910a6e3e6a0207e09f26e71846728751fb92c) (commit `4e5910a`, licence: none stated). Left out: the query language itself, its functions, speed, error messages and editor, and the installation, because they teach the use of the firm's search tool; only the bugs that its example queries look for are used here.

Verdicts: `ALREADY SAFE` (name the test that holds it) · `NEW COVERAGE` (name the test written for this row) · `READ` (no test can say
it: what was read, and what it showed) · `BY DESIGN` (name the `WHY-n`) · `N/A` (why the app has no such thing) · `OPEN FINDING` (name
the `F-n`). A row without a verdict is still open. One row `all` with `N/A` and its reason answers a whole topic.
`npx forkproof auditors --next` shows what to try for the next rows.

## Logic and state

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-1 | A function that replaces one of a parent contract keeps every check that the parent's version made. | N/A |  | No contract of the project inherits from another |
| HEX-2 | The check that protects a dangerous step runs before that step on every path that reaches it. | READ |  | Read every path to a payment in `Vault.sol`: `withdraw` and `takeCredit` compare the caller's own record before they pay, with no branch around it. The cap in `deposit` is compared after the tokens came in, because it counts what arrived, and a refusal there undoes the whole call |

## Who may call

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-3 | Every open function that writes a record or moves funds checks its caller, or is open to everybody on purpose. | ALREADY SAFE | `VO1`, `VO7`, `VH6` | The five calls open to everybody are listed in section 3 of SECURITY.md |
| HEX-4 | A permission check compares the caller with an account that was given the permission. | READ |  | Read each condition that names the caller: `owner` and `pendingOwner` are the only accounts it is compared with. The caller's shares and credit are read as amounts, never as a permission, and `tx.origin` stands nowhere (`VR2`) |
| HEX-5 | No stranger can make a contract destroy itself or send its whole balance away. | ALREADY SAFE | `VR5`, `VW13`, `VW16` |  |

## Calls to other contracts

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-6 | The target and the data of an outside call never come from bytes that a stranger supplied, unless the target is on a fixed list. | READ |  | Read the four kinds of outside call: the asset's balance and transfers, its `permit`, the feed, the yield source. The asset and the feed are fixed at creation, the owner names the source, and the vault builds the data itself: a caller brings amounts, a receiver and a signature only |
| HEX-7 | What an outside call returns is checked before a payment or a record depends on it. | ALREADY SAFE | `VX5`, `VX29`, `VD14` |  |
| HEX-8 | A delegate call reaches only code that the deployment fixed. | ALREADY SAFE | `VR5` | The bytecode holds no delegate call at all |

## Tokens

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-11 | A deposit that is measured as the balance after less the balance before cannot be counted twice by a call made in between. | ALREADY SAFE | `VX17` |  |
| HEX-12 | Every line of the app's own token that raises or lowers a balance has its counterpart, in another balance or in the supply, and is announced as a transfer. | N/A |  | The vault has no token of its own: its shares are a record that does not transfer (`VI2` holds their sum) |

## The native coin

The scan of the source found no place that takes or sends the coin. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault has no payable function, no `receive` and no `fallback` (`VX26`), and no source reads a balance of the coin or sends it |
| HEX-13 | The receiver and the amount of every coin payment come from the contract's own records, not from an argument that a stranger fills in. |  |  |  |

## Prices and oracles

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-18 | The answer of a price feed is checked for its age and for a value above zero before anything is computed with it. | ALREADY SAFE | `VD14`, `VD15` |  |
| HEX-19 | A pool's price of this very moment never decides a payment by itself; it is compared with an average over time. | N/A |  | The vault reads no pool |

## Signatures

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault defines no signed message and recovers no signer (`VR3`): it hands its own caller's EIP-2612 approval to the token, which checks its fields, its date and its number |
| HEX-16 | A signature that cannot be read gives the zero address, and the contract refuses it before it compares or uses the signer. |  |  |  |
| HEX-17 | A contract that remembers used messages cannot come back at the same address with an empty memory. |  |  |  |

## Votes and proposals

The scan of the source found no vote and no proposal. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | There are no votes and no proposals: one owner writes the settings |
| HEX-20 | Votes given to the zero address, or never given to anybody, are not lost by surprise and never block a later transfer. |  |  |  |

## Proxies, clones and upgrades

The scan of the source found no proxy, clone or delegatecall. When you read the code and that is so, one row answers this table: `| all |  | N/A |  | why |`.

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| all |  | N/A |  | The vault is one contract with no proxy, no clone and no delegate call (`VR5`), and its code cannot be replaced |
| HEX-15 | The implementation behind a proxy is locked in its own constructor, so that nobody can set it up directly. |  |  |  |

## Assembly and low-level code

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-14 | A token transfer written in assembly refuses, moves and announces exactly what the plain version would. | N/A |  | No token moves in assembly: the assembly holds the lock, reads one word of an answer and multiplies two numbers over 512 bits |

## The tests

| Id | What must hold | Verdict | Tests | Why, or what was read |
| --- | --- | --- | --- | --- |
| HEX-9 | An automatic search for a kind of bug finds a planted example of it, and stays silent on the safe version. | ALREADY SAFE | `VR12`, `VT5` | Each control plants what the search looks for and finds it, and stays silent on the clean version |
| HEX-10 | A review goes by what the code does, never by what a function or a modifier is called. | READ |  | The two modifiers, `lock` and `onlyOwner`, were opened, and each does what its name says |
