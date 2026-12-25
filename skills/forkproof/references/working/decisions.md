# Putting a design choice to the builder

**What this file is for:** the shape in which an agent asks the builder to choose between two or more ways to build
something, so that the builder can answer from the message alone.
**Open next:** [`writing.md`](writing.md) for the sentences, and [`../audit/findings.md`](../audit/findings.md),
section 7, when the choice is about the fix of a finding.

## Who decides

The builder decides. An agent brings facts, measurements and options, and says which one it would pick; its pick is
not a decision. That holds also for a choice the agent could make alone in passing: when two options differ in how
the contract behaves, in what it costs its users, or in which risk is accepted, the choice is put to the builder.

What an agent settles by itself is what the builder would not notice in the contract: the name of a local variable,
the order of two tests, the layout of a file that already has a pattern.

Use this shape every time a choice is what the message is for, and every time it is put to the builder again: a plan,
the fix options of a finding, a step of a build that waits on the answer, a reminder of what is still open. A table
of "question, my pick" does not replace it, and neither does "see the file": the message carries the reasons. One
other form exists, for a choice that comes up at the end of an answer to another question (the short form, below).

## The shape of one decision

1. **Its name,** in the builder's words, and the word they answer with (`refused payout: B`).
2. **Where.** The functions and the contracts, by name. Never "some functions".
3. **Context.** What the thing is, in plain words, and why the question exists: a finding, a measurement, something
   the builder asked for.
4. **A concrete situation.** A named person, a call, numbers.
5. **Today.** What the code does now, who acts and who refuses, and whether it is in the project or only tried on a
   copy.
6. **Each option,** "keep it" included, each with:
   - what happens, in one sentence;
   - **for**;
   - **against**;
   - **coherence**: whether it is the same as the rest of the code (the next section);
   - **cost**: the files, the tests to restate, bytes, gas. Each figure is measured, or written "not measured".
7. **The pick, with its reason.** When coherence and another concern (safety, gas, effort) point in different
   directions, say both. When the coherence check changed your first pick, say which fact changed it.
8. **What happens after each answer:** what is built, and what starts it.
9. **One answer line** that the builder can copy, holding your picks.

Do not ask the builder to choose between things whose consequences the message does not state. Do not give an option
without its "against": every option has one, "keep it" included.

## The short form, for a choice at the end of an answer

The builder asked a question ("is this safe after the forks?", "is my app fully on-chain?") and the honest answer
ends in a choice that is theirs. Nine parts there would bury the answer they asked for. The short form is right when
both of these hold: nothing is being built yet, and the answer above the choice already says what each option does to
the users, so that the answer is the context and the choice only has to be named. It keeps what the builder cannot
answer without, in five or six sentences:

1. the question, in one sentence, and why it exists;
2. each option in one sentence: what happens, and its one cost ("keep it" is an option);
3. whether the pick matches how the same kind of thing is done elsewhere in the code, when there is an elsewhere;
4. the pick and its reason;
5. the answer word.

> Keep the lock in transient storage, or move it to ordinary storage? In transient storage it is the cheaper of the
> two (not measured here) and it depends on the compiler clearing it correctly, which solc does from 0.8.34 on with
> the IR pipeline; in ordinary storage it costs more on every call, more again after Glamsterdam, and depends on
> nothing. Your other two contracts already use the transient lock. My pick: keep it, and pin the compiler at 0.8.34
> or newer. Answer `lock: keep` or `lock: move`.

The short form may carry a choice that changes who can lose money: what matters is that the answer above it already
explained that, and that nothing is built on it yet. When the builder takes the choice up ("do it", "tell me more"),
and it changes what the contracts do, put it again in the full shape before you build: the situation with a named
person, each option with its cost measured, the coherence check on their code. When a choice at the end of an answer
has consequences the answer did not explain, it gets the full shape at once.

Two things the full shape asks for can be missing in an answer to a question, and each has a sentence that replaces
it:

- **No code to compare with** (a design in words, a pasted function). The coherence line then says so and names what
  to keep the same once there is code: "I have not seen your code. Whichever you choose, apply it to stakes, to
  stakes made for somebody else and to bounties alike."
- **No measurement yet.** Write "not measured here", or measure in the probe (`assets/probe/` of this skill) and say
  that the figure is the probe's.

## Several decisions that depend on each other

Put them in the order in which they must be answered, and say the dependence in the first line of each ("this one
only exists if you answer B above"). When the answer to one removes another, say so in both. The table on top carries
one more column: "depends on". Never merge two choices into one question: a builder who wants A for the first and B
for the second cannot answer.

## The coherence check

An app in which the same kind of thing is done in one way everywhere is easier to audit, to use and to trust. Each
exception needs its own tests and its own explanation, and an attacker looks for the exceptions first. For every
option, before you recommend:

1. **Find the siblings by grep, not from memory.** List every function, contract or read that does the same kind of
   thing. Write how each behaves today, and count them: "three of the four payouts already credit a receiver that
   refuses".
2. **Read the earlier decisions on the subject** in `audit/WHY.md`. Quote the entry.
3. **Say, per option, what it matches and what it breaks:** which sibling, which rule, which `WHY-n`. An option that
   reverses an earlier decision says so in a line of its own.
4. **Apply the one-sentence test.** After this option, can a stranger state one rule for this kind of thing across the
   contracts? If not, name the places that differ and the reason of each.
5. **Look across the open decisions.** When the answer to one removes or changes the code of another, say it in both.

A coherence line that names no sibling, no rule and no earlier decision is not a check.

## Written for a human

The shape above is what a decision must contain. This is how it must read.

- **Open with what the thing is, in the product's words,** as if to somebody who never opened the code: "A vesting
  lock releases tokens to one person over time". Do not open with the name of a function.
- **Then say why the question exists,** in one or two sentences.
- **Then a small story:** a named person, what they do, what happens today, what would happen instead. When the choice
  changes nothing for that person, say so.
- **Each option under plain labels:** what happens; Good; Bad; Same as elsewhere?; Work.
- **No name from the builder's code in the running text.** Say "the vault rejects the call", "a balance the person
  collects later", "data stored on the chain". The names from the code go once, on a last line, so that "where" is
  still there. A word the builder used in the question (the compiler, a setting, an EIP's number) is the builder's
  own word and stays.
- **Numbers a person can weigh:** the measured figure and what it means ("ten times cheaper", "about 900 gas on every
  deposit"). A bare range of figures says nothing.
- **Whole sentences.** A fragment that only its author understands is not an argument.
- **With several decisions, one table on top:** the question in a line, the pick, the answer word. The full shape of
  each follows; the table does not replace it.
- **Short enough to read in one go.** If it is not, the explanation is too clever, not too thorough.

## An example

An invented staking app. The names and the situation are examples.

> **Refused payout: what happens when a staker's wallet does not accept ETH?**
>
> When someone leaves the staking pool, the pool sends them their ETH. Some wallets are contracts, and a contract can
> refuse ETH. We have to choose what the pool does then. The question comes from finding F-4.
>
> Maya stakes 10 ETH from a shared company wallet. The company later changes the wallet's settings, and the wallet
> stops accepting plain transfers. Maya asks to leave the pool. Today the wallet refuses the ETH, the pool cancels the
> whole call, and Maya's 10 ETH stay in the pool until the company changes the wallet back. A person with an ordinary
> wallet never meets this.
>
> **A. Keep it.** The whole exit is cancelled when the wallet refuses.
> - Good: nothing to build. Maya's stake is not lost, and she can try again.
> - Bad: a wallet that can never accept ETH locks its stake for ever.
> - Same as elsewhere? No. The pool pays ETH in three places. The other two, rewards and the refund of an unused
>   deposit, already keep the money for the person when the wallet refuses.
> - Work: none.
>
> **B. Keep the money for the person.** The exit goes through, and the 10 ETH wait under Maya's name in the pool. She
> collects them later and names any address to receive them.
> - Good: nobody's money can be stuck by their own wallet, and leaving always works.
> - Bad: Maya has one more transaction to send, and the website must show her that money is waiting.
> - Same as elsewhere? Yes. All three payouts then follow one rule, the rule we chose for rewards (WHY-6).
> - Work: one function and its tests; the piece that keeps the money exists already. Extra gas on a normal exit: not
>   measured yet.
>
> **My pick: B.** It is the only option in which an exit always works, and it makes the three payouts the same.
>
> **After your answer.** With A, I write down that the design accepts this, and close F-4 as accepted. With B, I build
> it, run the whole suite and send you the gas figure.
>
> **Answer line:** `refused payout: B`
>
> *In the code: `StakingPool.exit`; the piece that exists already is `StakingPool._payOrCredit`, used by `claim` and
> `stake`.*
