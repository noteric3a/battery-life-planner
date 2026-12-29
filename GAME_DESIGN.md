# Battery Quest and Signal Island game design

Make the game easier to pick up, more satisfying to play and worth returning to. Improve how the existing game plays and introduce new decisions for players. The active project goal sets the deadline for each cycle.

## Player experience comes first

Design for a high schooler who has never used a breadboard. Make the controls obvious and leave the interesting electrical deduction to the player. A first-time player should be able to try an idea, see its effect, recover without losing their work and use what they learned somewhere new. A returning player should have a reason to try a different solution.

Use roughly 70% of design and implementation effort to improve the existing player experience and 30% to build new playable features. This is a planning guide across the cycle. Do not count PRs, lines of code or hours to meet a quota. Fix blockers first. When an addition introduces clutter or friction, simplify it or move it into optional play.

## What to deliver each cycle

- Improve a complete journey from first encounter through a mistake, recovery, success and independent use. Look beyond hints. Check how the board directs attention, how a wire feels to place, how quickly a player can retry and whether winning changes something they care about.
- Ship at least one genuinely new playable feature. It should let players make a decision, perform an action or pursue a challenge that the current `main` build does not offer. New text, diagrams, visual polish and extra copies of an existing puzzle do not meet this requirement by themselves.
- Pick a promising feature during the first design pass. Build the smallest playable version early and test it alongside the existing game. If it fails, narrow it or try the next idea. Keep delivering worthwhile features as time permits, while protecting the experience of existing players. Never merge an unverified change to hit a target.

For example, let a player who just lit a beacon choose “Keep it flashing until dawn.” Carry their working circuit into a safe copy. Give them a battery budget and a rescue pattern, show how their choices affect the night and let them retry or return to their original circuit intact. This gives a familiar skill a new purpose without interrupting a first win. Check what already exists before choosing this or another idea.

## First playthrough

Start by playing the current `main` build on a disposable fresh profile with the story skipped, using only player-visible information. Record the first choices and uncertainties before reading solutions, walkthroughs, tests or implementation details. If you already know the answers, say so. Capture real screens and short sequences at supported window sizes. Then inspect code, existing help, recent PRs and any actual player feedback. Keep verified observations, suspected misconceptions and human reports separate.

## Research and apply what you learn

Study all six games below across the cycle. Start with the reference most relevant to the first player decision, try the idea in the game, then continue the comparison as you build. For each, examine at least one concrete playable sequence using accessible gameplay, a developer commentary or a detailed analysis. Cite the exact link and relevant passage, puzzle or timestamp. Store descriptions are leads. Never claim to have played a game or watched footage you could not access. If a source fails, look for another and label remaining gaps.

For each sequence record what the player sees, what they can try, a plausible wrong theory, how the game exposes it, how the next puzzle checks understanding and one technique that would work poorly for our audience. Pair each finding with an existing Signal Island screen and an original design experiment. Preserve our own art, levels, characters, writing, interface and electrical rules.

1. **Turing Complete.** Study how solving a small circuit can make a larger problem approachable. Explore letting players reuse a verified circuit they built and inspect its internals later.
2. **SHENZHEN I/O.** Study behavioral specifications, test traces, datasheets and optimization. Present a clear job with several valid implementations. Make efficiency an optional reason to replay after a working solution.
3. **Portal 2.** Study how geometry, framing and feedback narrow attention. Read the Fizzler Intro developer commentary. Test whether changing a layout removes a misunderstanding while preserving alternative solutions.
4. **The Witness.** Study a short sequence of examples and counterexamples. Change one relevant variable at a time, then vary the layout so memorizing a position stops working.
5. **Baba Is You.** Study how a visible rule becomes something players can manipulate. Let players reconfigure a real logic function, such as a lookup table, and immediately observe which cases change. Keep physics fixed.
6. **Patrick's Parabox.** Study how familiar rules produce surprising consequences when combined. Look for a puzzle where two already-understood components do something unexpected together.

Also read primary work on game tutorials, interactive science simulations and motivation. Compare the case for timely instruction with the case for unguided exploration. Identify which decisions require explicit controls, which benefit from discovery and where evidence is weak. Record which evidence changed your mind, if any, and test the strongest counterargument. Keep a concise working record in `docs/signal-island-design.md` and update it as experiments change decisions. Continue into playable changes in the same cycle.

## How to test a design decision

1. Rank trouble spots by severity, recurrence, confidence in the evidence and how many later puzzles depend on the skill. Begin with the first jumper, Two keys and Freeze frame. Check their current state before proposing work. Examine the transitions between levels as well as each level alone. Also look for dull stretches, forced repetition and moments when players might want to experiment but the game moves them along. Pair a problem worth fixing with an opportunity for a new choice.

2. Before coding, state the exact player decision, intended feeling, likely wrong belief or unmet desire and a result that would make you reject the change. Identify whether the issue is finding a control, interpreting feedback, understanding electronics, or lacking an interesting choice. Identify the thinking the player should still have to do.

3. For a major interaction or feature, compare the current build with two small playable alternatives. Make at least one work through the controls, layout or puzzle sequence alone. Use the same starting state, mistakes and follow-up challenge. Choose the simplest version that improves play. For small fixes, test a focused before-and-after change directly. Remove obsolete cues and abandoned prototypes.

4. Teach through a small playable sequence. Offer a safe experiment, a contrasting case that breaks a plausible wrong rule, then a new situation with fewer cues. Let an experienced player act immediately. Avoid a mandatory quiz after every action. A prediction can be a wiring decision, a chosen test input or a repair. Make failure cheap, informative and reversible.

5. Test the follow-up with the answer cues absent and optional help still reachable. Can someone win by copying highlights, blindly pressing Check or memorizing a button? If so, redesign the follow-up. Check whether an alternative solution is legitimate before treating it as an exploit. Do not hide essential labels or break accessibility to create difficulty.

6. Track what the design lets you verify. Record actual observations of independent first actions, recovery, use of clues, predictions on a new layout, explanations and voluntary experimentation when authorized human sessions exist. Report sample sizes and uncertainty. In their absence run a fresh independent walkthrough from screens and controls alone, then test likely mistakes programmatically. Label both as proxies. Never infer student learning, enjoyment or confusion rates from agent opinions, test counts, stars or replay completion. Do not contact students or add tracking.

## Experiments to try against `main`

### First jumper

Can players discover why two different holes are interchangeable? Compare a temporary view of the metal clip under the focused contact with a practice board where moving a plug along one strip leaves a lamp lit, then crossing the center gap breaks the circuit. Reuse existing views where possible. Ask for a repair on a rearranged layout with the original hole occupied. Accept either endpoint order and every electrically equivalent free contact.

### Two keys

Check whether the current guide gives away the next input. Demonstrate one switch safely, then let the player test a powered, fully wired lock. A candidate mission is to find a fault in a dock door that must open only when both operators agree. A correct AND controller and a faulty OR controller agree at 00 and 11. Let the player discover a test that distinguishes them. Accept 01 and 10. Do not name the winning input in the objective. Afterward, let them fix the controller and verify all four cases. A missing input is a different fault from a driven zero.

### Freeze frame and beyond

Let the player change D before and after a rising edge and watch a beacon hold Q. Then offer two input histories with the same final D and different stored Q. Challenge them to make a rescue beacon remember a brief signal that overlaps a sampling edge. Reuse Clock practice and What if where suitable. Test reset, missing inputs and simultaneous updates from the same prior state.

### Battery Quest

Give the circuit a purpose. For example, power a storm beacon through a night while meeting a required flash pattern. Let the player trade battery choice against permitted load and duty cycle. Compare predicted and simulated runtime. Verify the model supports the claimed behavior and disclose simplifying assumptions. Reject solutions that save power by failing the rescue signal. Keep optional optimization separate from a first win.

### Returning players

Consider a bench where players save a verified circuit as a reusable part, inspect its pins and use it in a new problem. Another option is a repair challenge where players choose which signals to probe to diagnose a hidden fault. Prefer one finished experience with an introduction, meaningful variation, feedback and replay over several half-built modes.

### Apply ECE 270 concepts to future worlds

Study available ECE 270 GitHub lab examples of input synchronizers, shift registers and finite state machines. Keep private sources and solutions out of public notes. Map concepts to original puzzles about sampling, shifting, state transitions and FPGA logic. Distinguish clocked state from combinational logic, synchronization from debouncing, and a teaching model from real hardware timing. Check behavior against independent truth tables and clock traces. Reuse concepts without copying lab solutions. Extend the existing FPGA practice only when the new challenge teaches a distinct skill.

## Visual and interaction rules

Call numbered playable stops levels in the game, player guides and playthrough chapters. Use **Level N** on the campaign route, **Pier bonus level N** for the optional pier puzzles and **Meter Bay level N** for the measurement route. Use practice for unscored exercises.

Make special LEDs, gates and flip-flops larger and proportionate. Verify terminal spacing, legibility, actual click targets, wire routing and keyboard focus at 640, 960 and 1280 pixels where supported. Keep labels and terminals accessible under wires and overlays. Match the real part, icon, visual part sheet and live diagram in orientation and pin identity. Show a small example and a useful failure state. Keep optional detail available on demand.

Use staged character walkthroughs beside the relevant object. Start with a short observation after a meaningful mistake or a help request, then offer a question, then a small related experiment. Keep clues dismissible and replayable. Never cover a needed terminal or treat quiet thinking time as failure. Distinguish instruction about controls from a puzzle spoiler. Keep the Sandbox quiet.

Use expressive reactions, animation and transitions to clarify cause, consequence and world progress. Show exactly which state changed. Let players act again promptly. Provide equivalent static feedback with reduced motion, shape or text in addition to color, and no animation-dependent timing. Do not imply false propagation delays, current flow or clock behavior.

## Merge rules

For every player-facing PR, show the player decision before and after, what you checked and any remaining uncertainty. A short comparison is enough for a small fix. For major changes, add the research finding, alternatives tried, a realistic mistake and recovery, multiple valid approaches where possible and a fresh follow-up with fewer cues. Show what players still need to figure out.

For each new feature, demonstrate how players discover it through normal play, what choice it adds, how the game responds and how to retry, leave and return safely. Test a fresh profile and a returning player's save. Verify that skipping optional content preserves ordinary progression. Check the opening, middle and payoff together, including the transition back to the rest of the game.

Request an independent design review before sharing the intended answer. Give the reviewer the playable build or sequential screens, controls and player-facing objective. Ask what they expect, where they would act, what could mislead them and whether the puzzle gives away its own answer. Then obtain independent technical review of the exact proposed revision, including simulator correctness, accessible controls, reduced motion, existing and resumed saves, and regressions. Never label self-review independent. Fix material findings and recheck affected behavior.

Use isolated branches and PRs. Keep a short record of design decisions and pending tests so the next iteration can resume without repeating completed research. Run relevant focused tests, the repository's full suite and native replay or equivalent integration checks. Check for regressions against current `main`. Merge passing, independently reviewed changes to `main`. Leave unverified work unmerged. Revisit unresolved learning problems, simplify or remove ineffective additions, and verify merged behavior.

## End-of-cycle report

Before the deadline, report in chat what got easier or more satisfying to play, what new feature shipped, where to try it and what remains unproven. Give merged PR links, the `main` revision, checks actually run, evidence from people versus proxies, unresolved risks and deferred work. If either delivery target was missed, say so and explain why. Stop at the deadline in the active goal.

## Research starting points

- [Turing Complete on Steam](https://store.steampowered.com/app/1444480/Turing_Complete/)
- [SHENZHEN I/O by Zachtronics](https://www.zachtronics.com/shenzhen-io/)
- [Portal 2 developer commentary, including Fizzler Intro](https://www.theportalwiki.com/wiki/Portal_2_developer_commentary)
- [Let’s Study The Witness](https://intermittentmechanism.blog/2017/08/18/lets-study-the-witness/)
- [Baba Is You on Steam](https://store.steampowered.com/app/736260/Baba_Is_You/)
- [System-Centric Puzzle Design in Patrick’s Parabox](https://www.gdcvault.com/play/1034415/System-Centric-Puzzle-Design-in)
- [The Impact of Tutorials on Games of Varying Complexity](https://grail.cs.washington.edu/projects/game-abtesting/chi2012/)
- [PhET research on interface design for engagement and learning](https://phet.colorado.edu/publications/PhET_Interviews_I.pdf)
- [Ryan, Rigby and Przybylski on motivation in video games](https://selfdeterminationtheory.org/wp-content/uploads/2020/10/2006_RyanRigbyPrzybylski_MandE.pdf)
