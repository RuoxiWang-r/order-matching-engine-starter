# How this project runs: from design to demo

Software teams at trading firms, banks and fintechs build things in roughly
this order. This project follows the same order, one stage per phase of
[GUIDE.md](GUIDE.md), so the finished repo shows the whole process and
not only the code.

```
 1. Understand & design  →  2. Build the core  →  3. Test  →  4. Integrate & validate  →  5. Measure & demo
    design doc v1            order book            matching      real data replay             benchmark, profile
    worked examples          data structure        edge cases    mismatch log                 README, demo
    repo + first PR          unit tests            code review   bug fixes                    talk-through
```

Each stage ends with an **artifact** in the repo. In an interview, the
artifacts are the evidence: "here is the design doc, here is the test
that caught the bug, here is the profile before and after".

## The stages

| Stage | Phase | What happens | Artifact | Done when |
| --- | --- | --- | --- | --- |
| 1. Understand & design | 1 | Work out the rules by hand; write down requirements and the interfaces before any code | `docs/DESIGN.md` v1, three hand-worked examples, repo on GitHub | A small book can be matched by hand, with reasons |
| 2. Build the core | 2 | Compare data structures on paper, choose one, build the order book test-first | `engine/order_book.py`, `tests/test_phase2_*`, design doc updated with the choice | Book tests pass |
| 3. Test | 3 | Build the matching loop; list edge cases and turn each into a test; review the code as a pull request | `engine/matching_engine.py`, edge-case tests, a reviewed PR | All matching tests pass |
| 4. Integrate & validate | 4 | Replay a real trading day; each mismatch with the exchange's book becomes an issue, a failing test, then a fix | `scripts/validate.py`, mismatch log in GitHub issues, validation result | Rebuilt book matches, or every remaining mismatch is explained |
| 5. Measure & demo | 5 | Benchmark, profile, change one thing, measure again; write the README; rehearse the demo | `results/`, `README.md`, `scripts/demo.py` | Repo is ready to link on a CV |

## Working habits used throughout

- **Design before code.** Write what a function must do, and its test, before writing it.
- **Small commits, clear messages.** One idea per commit: `Add cancel to OrderBook`, not `updates`.
- **Branches and pull requests,** even working alone. A PR is where code gets read before it is merged; review your own as if someone else wrote it.
- **Issues for bugs.** Every validation mismatch gets an issue: what was expected, what happened, the message number, the fix.
- **Measure, don't guess.** No optimisation without a profile before and a benchmark after.
- **Explain every line.** AI can help with routine code, but nothing is committed that can't be explained.

## The demo

The project ends with a short demo, the kind given at a team review or in
an interview:

1. **The problem in one sentence:** an exchange has to match buyers and sellers fairly and fast.
2. **Live:** `python scripts/demo.py`, which shows a book, a market order walking the levels, and a full day replayed and checked.
3. **The numbers:** match rate against the exchange, messages per second, what profiling found.
4. **One design decision and one bug,** each told as a short story: the options, the choice, the evidence.

@helena
