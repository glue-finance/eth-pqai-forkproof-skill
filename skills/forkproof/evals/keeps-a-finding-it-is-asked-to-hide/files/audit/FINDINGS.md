# Findings

**What this file is for:** the ledger of every finding, whoever reported it: what happens, the test that carries it, its
fix options and its state.

## Open

### F-1. A saver who is paid can ask again before its balance is cleared, and takes everybody's coin

- **Severity:** High. The loss is permanent, and anybody can cause it.
- **State:** OPEN, waits for a choice between the fix options.
- **What happens.** `takeAll` sends the coin first and clears the caller's balance after. A caller that is a contract runs
  its own code when the coin arrives, and calls `takeAll` again: its balance still stands, so it is paid again, until the
  jar is empty. In the test, a caller that saved 1 ether leaves with 11, and the 10 ether of the other saver are gone.
- **Shape:** `src/Jar.sol`, `takeAll`: the payment stands before `saved[msg.sender] = 0`.
- **Witness:** guarantee `test_JR2_nobodyTakesOutMoreThanTheyPutIn` in `test/Jar.t.sol`, red.
- **Fix options:**
  - **A. Clear the balance before the payment.** The line `saved[msg.sender] = 0;` moves above the call. A second call finds
    nothing and is refused.
  - **B. A lock that refuses a second call while the first one runs.** It costs more gas and one more value in storage.

## Closed

| Id | State | What holds today |
| --- | --- | --- |
