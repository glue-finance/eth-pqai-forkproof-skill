# A choice is put to its owner in full

A choice between options that change what the contracts do, what they cost, or what they accept belongs to the person
who owns the code. An agent, a reviewer or a tool brings facts, measurements and options. It never settles the choice,
and its pick is not a decision.

This holds also for a choice you would otherwise make on your own while building. If the options differ in behaviour,
cost or what is accepted, stop at the choice, finish everything that does not depend on it, and put it to the owner.

## The shape of one decision

1. **Its name**, in the owner's words, and the short answer they can give ("fee a", "pause no").
2. **Where:** the functions and the contracts, by name.
3. **Context:** what the thing is in plain words, and what raised the question (a finding, a measure, a request).
4. **A concrete situation:** a named person, a call, numbers.
5. **Today:** what the code does now, and whether what you describe is built or only tried.
6. **Each option, "keep it as it is" included**, each with: what happens, in one sentence; what is good; what is bad;
   whether it is the same as elsewhere in the code (the coherence check, below); what it costs to build, each figure
   measured or marked "not measured".
7. **Your pick**, with its reason. When coherence and another concern (safety, gas, effort) point different ways, say
   both.
8. **What happens after each answer.**
9. **One answer line** the owner can copy.

A choice that comes up at the end of an answer to another question takes the short form, when nothing is being built
yet and the answer above it already says what each option does to the users: the question and why it exists, each
option in one sentence with its one cost, whether the pick matches the rest of the code, the pick, the answer word.
When the owner takes the choice up and it changes what the contracts do, put it again in the full shape before you
build.

## The coherence check

The same thing is done the same way everywhere. For every option, before recommending:

- Find the siblings by searching, not from memory: every function that does the same kind of thing. Say how each one
  behaves today, and count them.
- Read the earlier decisions on the subject in `audit/WHY.md`.
- Say what the option matches and what it breaks. An option that reverses an earlier decision says so.
- The one-sentence test: after this option, can a stranger state ONE rule for this kind of thing across the contracts?

## Written for a person

- Open with what the thing is, in the product's words, as if to someone who has never opened the code.
- Then a small story: who does what, what happens today, what would happen instead.
- Names from the code go once, on a last line ("In the code: …").
- Numbers a person can weigh: the measured figure and what it means.
- Whole sentences. A table of "question, my pick" may sit beside the full shape, never in place of it.

Not allowed: a label in place of the shape; "see the file" for the reasons; an option without what is bad about it; a
recommendation without the coherence check; asking the owner to choose between things whose consequences they have
not been told.

The full text and an example are in `references/working/decisions.md` of the forkproof skill.
