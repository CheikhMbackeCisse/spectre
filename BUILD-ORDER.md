# How to drive Kiro on this, with as few credits as possible

Drop the contents of this folder at the root of your repo. You should end up
with `.kiro/` and `ui-reference.html` at the top level. Do not add `.kiro/` to
`.gitignore` — that alone can disqualify the submission.

## The economy

Credits go on *thinking*, not on typing. Kiro burns them when it has to work out
what you want. Everything it would have had to work out is already written in
`.kiro/`, so your job is to stop it from re-deciding anything.

Three rules:

1. **One task per message.** Point at a numbered task in `tasks.md` and nothing
   else. "Implement task 5 from the signal-engine spec." Not "build the engine."
2. **Never ask for options.** No "what do you think", no "suggest an approach",
   no "is this a good design". Every such exchange costs credits and the answer
   is already in the steering files.
3. **Stop it exploring.** If it starts reading the whole repo or proposing
   refactors, interrupt. The specs say what exists and where.

## Order

Engine first, UI last. The engine is the part only Kiro can do and the part the
judges will check; the UI is already drawn.

    1.  signal-engine tasks 1-3      skeleton, ingest, synthetic generator
    2.  signal-engine tasks 4-7      detrend, search, significance, fold
    3.  signal-engine task 8         the referee            <- the differentiator
    4.  signal-engine tasks 9-10     pipeline, injection-recovery suite
    5.  signal-engine task 11        MCP server, then call inject_recover from Kiro chat
    6.  signal-engine task 12        the API
    7.  web-app tasks 1-4            split the reference, wire it, the four states
    8.  web-app tasks 5-8            clinic view, Ask, responsive, accessibility

If credits run short, stop after step 6 and wire only the patient view. An engine
with a referee and no clinic view still wins on every criterion. A pretty UI over
an engine that cannot defend its numbers wins on none.

## Hard stops

Do not let Kiro add: a framework, a bundler, a database, Docker, authentication,
a design system, or a second chart library. Do not let it weaken a test threshold
to make a suite pass — the hook's prompt already forbids this, but check.

## When the hook fires

Every save under `spectre/engine/` re-runs injection-recovery. Let it run. That
loop — change the science, immediately prove it still finds known periods — is
the single best thing you have to film and to write up.

## Language

Everything a judge reads must be understandable in English: the Devpost
description, the README, and the testing instructions. The demo video may be in
French provided it carries English subtitles. Write the README and the test
instructions in English from the start rather than translating at the end.

## Proof of Kiro usage

Judges look at `.kiro/` and at your history. So, as you go:

- Let specs be executed from the spec panel, not pasted as chat prompts. The
  task checkboxes update, and that is visible evidence.
- Keep the hook enabled and let it fail at least once. A green-from-the-start
  repo looks untested.
- Use the MCP server from Kiro chat at least once (`inject_recover` on a 15-day
  injected period) and keep that exchange.
- Commit `.kiro/` with the code, in real increments.

## What to write in the Devpost "how Kiro was used" section

Be exact. The rules require an accurate write-up and a project genuinely built
with Kiro, and inaccurate information is grounds for disqualification.

State plainly: Kiro wrote the application — engine, referee, MCP server, API and
the wiring of the interface — driven by the specs in `.kiro/specs/` under the
guardrails in `.kiro/steering/`, with the injection-recovery hook gating every
change to the science. State equally plainly that the research, the written
specs and steering files, and the UI mockup at `ui-reference.html` were prepared
with Claude before Kiro started. That is pre-existing work incorporated into the
project, and the rules ask you to disclose it. Disclosing it costs you nothing —
specs written by a human and executed by the agent is exactly what spec-driven
development is — and hiding it risks everything.
