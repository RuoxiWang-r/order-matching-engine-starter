# Build an order matching engine: step-by-step guide

You will build the core of a stock exchange in Python: a limit order
book and a matching engine. Then you'll replay a real trading day
through it, check it against the exchange's own records, and measure its
speed. No finance background is needed; the few terms used are explained
in phase 1.

The project runs in five phases. They follow the order real software
teams work in: design, build, test, validate, then measure and demo (see
[WORKFLOW.md](WORKFLOW.md)).

| Phase | What you build | Done when |
| --- | --- | --- |
| 1. Understand & design | The rules worked by hand, a design doc, the `Order` class | You can match a small book by hand and explain why |
| 2. Order book | The book: add, cancel, best bid and ask | Book tests pass |
| 3. Matching engine | The matching loop and its edge-case tests | All matching tests pass |
| 4. Real data | Replay of a full trading day, checked against the exchange | The rebuilt book matches, or every mismatch is explained |
| 5. Speed & demo | Benchmark, profile, one optimisation, README, demo | The repo is ready to link on a CV |

## How to use this guide

Every phase has the same parts:

- **Goal:** what exists at the end.
- **Learn:** the ideas you need first.
- **Steps:** what to do, in order.
- **Checkpoint:** how you know you're done.
- **Files:** what you write in this phase, and the checkpoint tests that check it.
- **Check your understanding:** questions to answer out loud. The answers are folded underneath; try first.
- **Interview angle:** how this phase comes up in software and quant-developer interviews.
- **Go deeper:** optional knowledge points around the phase, with Python and C++ side by side, in [KNOWLEDGE.md](KNOWLEDGE.md).

**What's provided and what you write.** This starter provides the
docs, the data tools (a LOBSTER loader, a synthetic test-day generator)
and the scripts (validate, benchmark, compare, demo). The engine files
describe the interface the tests expect and leave the design and logic to
you. Each phase has **checkpoint tests** in `tests/checkpoints/`: they
check behaviour through the public interface only, so any correct design
passes. Your own tests go in `tests/`.

### Ground rules

1. **Write the core logic by hand:** the order book (phase 2) and the matching loop (phase 3). These are the parts you'll be asked about.
2. **Use AI freely for routine parts:** setup, file loading, plotting, test scaffolding, explaining error messages.
3. **Read every line before committing it,** and comment anything that isn't obvious in your own words.
4. **Change it and predict:** alter a line, predict what happens, run the tests.
5. **Never commit code you can't explain.** At the start of each phase, pick a few random lines from the last one and explain them out loud.

### Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pytest tests/checkpoints/test_phase1_order.py   # fails until phase 1 is written
```

---

## Phase 1: Understand & design

**Goal.** You can match a small order book by hand. A design doc exists before any engine code. The repo is on GitHub with the `Order` class.

**Learn.** These eight terms are all the finance you need:

| Term | Meaning |
| --- | --- |
| Order book | All open buy and sell orders for one stock, grouped by price |
| Bid / ask | The highest price someone will buy at / the lowest price someone will sell at |
| Spread | Ask minus bid |
| Limit order | "Buy 100 at £10 or less": waits in the book if it can't trade immediately |
| Market order | "Buy 100 now at whatever price": trades at once against the book |
| Price-time priority | Best price first; at the same price, the earliest order first |
| Trade (fill) | A new order meeting a resting one; can be partial |
| Cancel | Removing all or part of a resting order before it trades |

Worked example: the book holds sells of 50 at £10.02 and 30 at £10.03. A
market order to buy 60 fills 50 at £10.02, then 10 at £10.03, leaving 20
at £10.03.

**Steps**
1. Match three books by hand on paper. Include one price with two orders queued, and one limit order that partly fills and rests.
2. Write `docs/DESIGN.md` sections 1–4: goal, requirements, interfaces, and which operations happen most often. [DESIGN.md](DESIGN.md) has the template with a prompt for each section.
3. Copy this starter into your own GitHub repo (see the README). The layout is:
4. On a branch, write `Order` (id, side, price, quantity, timestamp) and its tests. Open a pull request and merge it.
5. Read the [LOBSTER data format](https://php.lobsterdata.com/info/DataStructure.php), which you'll need in phase 4.

```
engine/    order.py, order_book.py, matching_engine.py
data/      loader and replay
tests/     one test file per phase
scripts/   validate.py, benchmark.py, demo.py
results/   benchmark tables and charts
docs/      DESIGN.md
```

**Checkpoint.** Three worked examples written up; design doc sections 1–4; `Order` tests pass; repo on GitHub.

**Files.** You write `engine/order.py` and `tests/test_phase1_order.py`, and fill in `docs/DESIGN.md`. Check: `python3 -m pytest tests/checkpoints/test_phase1_order.py`.

**Check your understanding**

<details><summary>Why store prices as integers, not floats?</summary>

Floats are binary fractions, so 0.1 + 0.2 ≠ 0.3. Two orders at the same price must compare equal, or price-time priority breaks. Exchanges and LOBSTER use integer ticks (LOBSTER: dollars × 10,000).
</details>

<details><summary>What happens to the unfilled part of a market order?</summary>

It's dropped (cancelled back to the sender). It has no price, so there's nowhere to rest it.
</details>

<details><summary>Why write the design doc before the code?</summary>

Ideas are cheap to change on paper; written requirements become tests; and someone reviewing the design can spot problems before code exists.
</details>

**Interview angle.** "Walk me through what happens when a market order arrives." Answer with the worked example: which levels it touches, in what order, and at what prices.


**Go deeper** ([KNOWLEDGE.md](KNOWLEDGE.md#phase-1-representing-orders)): prices as floats, integers or decimals · sequence numbers versus timestamps · the order lifecycle and order types (IOC, FOK, stop) · modelling data with dataclasses and enums in Python, structs and `enum class` in C++.

---

## Phase 2: Order book (choosing the data structure)

**Goal.** An `OrderBook` with add, cancel (full and partial) and best bid, best ask and spread, all tested. The data structure choice is written into your design doc, with reasons.

**Learn.** Start from what the book has to do most often. On a typical day, roughly half of all messages are new orders and a third are cancels; the rest are trades. So the book must be fast at three things:

1. **Finding the best price.**
2. **Finding an order by its id** (every cancel).
3. **Removing an order from the middle of a first-in-first-out queue** (most cancels aren't at the front).

Options for finding the best price (L = number of price levels on one side):

| Structure | Best price | New level | Remove level | Notes |
| --- | --- | --- | --- | --- |
| Unsorted dict, scan for best | O(L) | O(1) | O(1) | Simplest; fine until the book is deep |
| Sorted list + `bisect` | O(1) | O(L) | O(L) | `list.insert` shifts memory, but in fast C code |
| Heap with lazy deletion | O(1) amortised | O(log L) | O(1), popped later | Listing the top N levels needs a sort |
| Balanced tree / skip list (`sortedcontainers`) | O(log L) | O(log L) | O(log L) | The textbook answer; not in the standard library |
| Array indexed by price tick | O(1) with a best pointer | O(1) | O(1) | What production C++ engines use |

Options for the queue at one price (n = orders at that price):

| Structure | Cancel from the middle | Take the first |
| --- | --- | --- |
| `list` | O(n) | O(n) (`pop(0)` shifts everything) |
| `collections.deque` | O(n) | O(1) |
| Doubly linked list + id → node map | O(1) | O(1) |
| Insertion-ordered `dict` | O(1) | O(1) via `next(iter(...))` |

**Steps**
1. Fill in the two tables above for yourself before looking at the answers, then pick one structure for each need.
2. Write the tests first: a resting order appears at the right price, best bid and ask, spread, a partial cancel keeps the order's place in its queue, cancelling an unknown id fails without changing anything.
3. Implement the book until the tests pass.
4. Add the decision and your reasons to `DESIGN.md` section 5.

**Checkpoint.** Book tests pass; design doc section 5 written.

**Files.** You write `engine/order_book.py` and `tests/test_phase2_order_book.py`. Check: `python3 -m pytest tests/checkpoints/test_phase2_order_book.py`.

**Measure the choice.** Write at least one alternative structure in `engine/alternatives.py` (instructions at the top of that file), then run `python3 scripts/compare_structures.py` (with message and order-book file paths to include a trading day). Predict the result first. For comparison, here are the results on one test machine:

| Structure | Synthetic day (messages/s) | Real day: AMZN, level 5 (messages/s) | Deep book, 5,000 levels a side (operations/s) |
| --- | --- | --- | --- |
| Sorted list | ~126k | ~100k | ~270k |
| Unsorted dict scan | ~139k | ~58k | ~24k |
| Heap, lazy deletion | ~144k | ~30k | ~300k |

Three results, three lessons:
- **Synthetic day** (a few dozen levels near the top): the simple scan and the heap edge ahead. `max()` over a few levels runs in C.
- **Real day:** the sorted list wins clearly. The real book is wider, and the replay also *reads* the top levels after many messages, to track the visible window (phase 4). A sorted list answers that without sorting; the others sort every time. The operation mix includes every read, not just the obvious operations.
- **Deep book:** the scan is about 12× slower. Complexity tells you what happens as things grow.

Measure on the data you actually have. The winner changed with the data, even though the code didn't.

**Check your understanding**

<details><summary>Why group orders by price instead of keeping one sorted list of all orders?</summary>

With one list, every add and cancel costs O(total orders). Grouping by price limits the expensive part to the number of price levels, which is much smaller.
</details>

<details><summary>Why an ordered dict per level rather than a deque?</summary>

Cancels are about a third of all messages and usually hit the middle of a queue. A deque needs O(n) to remove from the middle; an insertion-ordered dict does it in O(1) and still iterates in arrival order.
</details>

<details><summary>Why does a partial cancel keep the order's place in the queue?</summary>

That's the exchange rule: reducing size doesn't lose time priority (increasing it would). In code, changing the quantity in place keeps the order where it is.
</details>

**Interview angle.** "Design the data structures for an order book" is a classic question. Name each operation, its frequency and the structure that makes it cheap. Then ask: "What changes at a million orders a second?" A strong answer covers moving to C++ or Rust, preallocated arrays indexed by price tick, intrusive linked lists, object pools instead of allocation, and one thread per instrument so no locks are needed.


**Go deeper** ([KNOWLEDGE.md](KNOWLEDGE.md#phase-2-data-structures-python-and-c)): cost = operations × frequency · hash maps (`dict` / `std::unordered_map`) · ordered containers (sorted list / `std::map` with a comparator) · queues, and why `std::list` iterators make cancel O(1) · heaps and lazy deletion (`heapq` / `priority_queue` / `std::set`) · arrays indexed by tick · C++ ownership and iterator invalidation.

**C++ version of this phase (optional, or after phase 5):** fill in [`cpp/orderbook.hpp`](../cpp/orderbook.hpp). It lists the design questions; the tests are in `cpp/test_orderbook.cpp`. Build and run: `g++ -std=c++20 -O2 -Wall cpp/test_orderbook.cpp -o cpp/test_orderbook && ./cpp/test_orderbook`.

---

## Phase 3: Matching engine (and how to test it)

**Goal.** `MatchingEngine.submit(order)` matches an incoming order by price-time priority, records trades, and rests any limit remainder. It has a full set of edge-case tests.

**Learn.** The matching loop, in words:

1. Look at the best level on the opposite side.
2. If the incoming order's price can't reach it (or the side is empty), stop.
3. Trade against the first order in that level's queue, for the smaller of the two quantities, **at the resting order's price**.
4. Remove the resting order if it's used up, and remove the level if it's now empty.
5. Repeat until the incoming order is filled or stops crossing.
6. If it's a limit order with quantity left, rest it in the book. If it's a market order, drop the rest.

**Steps**
1. Write the loop by hand from the six lines above.
2. List edge cases, then turn each into a test:
   - an exact fill empties a level;
   - a market order bigger than the whole book;
   - a market order into an empty book;
   - price beats time;
   - price improvement (a buy limit above the ask trades at the ask);
   - the sell-side mirror of each case.
3. Add invariant checks: quantity is conserved, and the best bid is below the best ask after every order.
4. Review your own pull request as if it were someone else's: what if this is `None`? What if the quantity is 0?

**Checkpoint.** All matching tests pass, including fills that walk across several price levels.

**Files.** You write `engine/matching_engine.py` and `tests/test_phase3_matching.py`. Check: `python3 -m pytest tests/checkpoints/test_phase3_matching.py`. It includes a random-order invariant test.

**Testing ideas worth knowing**
- **Unit tests** check one rule each. Name them after the rule: `test_price_beats_time`.
- **Invariants** must always hold, whatever the input.
- **Differential testing:** run two implementations on the same random input and require identical output. Try it: run each of your book structures on the same random orders and require identical trades and books. It catches bugs that hand-written cases miss.

**Check your understanding**

<details><summary>At what price does a trade happen?</summary>

The resting order's price. The incoming order gets any price improvement.
</details>

<details><summary>What's the cost of matching one order?</summary>

O(number of fills + levels crossed), plus whatever removing emptied levels costs in your structure.
</details>

<details><summary>How would you make it thread-safe?</summary>

Usually you don't: one matching thread per instrument, with queues in and out. Locks in the hot path cost more than they save.
</details>

**Interview angle.** "How do you know it's correct?" Answer: unit tests per rule, invariants, a differential test, and validation against real exchange data (phase 4).


**Variant rules exercise.** Change the rule to **price-size priority**: at one price, the larger resting order trades first, with arrival as the tie-break. Then try **pro-rata**, where one price is shared in proportion to size. Only one piece should change each time: the container inside a price level for price-size, the per-level step for pro-rata. Prove nothing else changed with a test: with no cancels, every rule must trade the same amount at each price and leave the same depth. Put the rules in `engine/rules.py` with a `make_engine(rule)` function; the optional checkpoint `tests/checkpoints/test_variants.py` runs once that file exists, and includes that invariant test. Also add time in force: IOC (drop the remainder) and FOK (all or nothing, checked before touching the book).

**Code review practice.** [`practice/`](../practice/README.md) has three short C++ order books with bugs to find, including one every candidate should spot: equal prices that never trade.

**Go deeper** ([KNOWLEDGE.md](KNOWLEDGE.md#phase-3-matching-rules-and-designing-for-change)): where each rule plugs in · price-time, price-size and pro-rata in detail · iceberg, post-only, self-trade prevention, stop orders, auctions · plug-in mechanics (Python duck typing and overriding; C++ templates versus virtual functions) · invariants, differential and property-based testing, sanitizers.

---

## Phase 4: Real data (replay and validate)

**Goal.** A full trading day replayed through the engine. After every message, the rebuilt book is compared with the exchange's book, and the match rate is recorded.

**Learn.** LOBSTER gives two files per day:

- **Message file:** one event per row: time, event type, order id, size, price (dollars × 10,000), direction.
- **Order-book file:** the book *after* each message, as ask price, ask size, bid price, bid size for each level. Empty levels hold ±9999999999 with size 0.

**Levels matter.** A *level-N* file shows the top N price levels on each
side, and its message file **only contains events that change those top N
levels**. Orders added, cancelled or shrunk deeper in the book are left
out entirely. Level 1 is just the best bid and ask. For Amazon on
21 June 2012, the level-1 message file has 57,515 events and the level-5
file has 155,935: the same day, seen through a narrower or wider window.
Use level 1 for a small first run and level 5 (or 10) for the main
result. You can only compare as many levels as the file has.

**Data.** LOBSTER's free sample files need no subscription: one day for
several stocks (for example AMZN, AAPL, GOOG, INTC, MSFT on 21 June 2012)
at 1, 5 or 10 levels, from the
[sample page](https://lobsterdata.com/info/DataSamples.php). Unzip into
`data/lobster/`. To test the pipeline without real data, generate a
synthetic day in the same format, including the missing deep events:
`python3 scripts/make_synthetic.py --levels 5`.

How each event maps to the engine, and how to handle what the file can't show:

| Case | Action | Why |
| --- | --- | --- |
| The visible window | Trust the book only from the best price to the Nth level. When a price comes into view, set its quantity to what the file shows: add an *unseen* placeholder order for missing quantity, remove quantity that has gone | Changes outside the window aren't in the file, so the engine can't know them |
| Orders resting before the file starts | The first order-book row is the first window sync | Same reason: the engine never saw them arrive |
| A known order leaves the window | Mark it *uncertain*: it may be cancelled without a message. Cancels and executions of ids the engine never saw take from unseen placeholders first, then uncertain orders at that price | The exchange's event refers to an order the engine can't see |
| Message sizes are the truth | If a cancel or execution removes more than the engine holds for that order, take the rest from unseen or uncertain orders at that price; if a delete removes less, give the difference back as unseen | An earlier sync may have adjusted the wrong order |
| 1 New limit order | Add it. It should never cross the book; count it if it would | If it crosses, the book has drifted |
| 2 Partial cancel · 3 Full delete | Cancel that quantity · cancel the order | |
| 4 Visible execution | Group rows with the same time and direction into one incoming order. If every order it hit is known, `submit` the rebuilt order and compare its fills with LOBSTER's; otherwise apply the executions as given. After a mismatch, count it, then repair the book to what the exchange did | This tests your matching loop against the exchange; repairing stops one disagreement spreading |
| 5 Hidden execution, 6 cross trade | Skip and count | They never touch the visible book |
| 7 Trading halt | Skip the comparison for that row | The book doesn't change |

**How the match rate grew on the real data.** Each rule above was added
after investigating the first remaining mismatch on the Amazon files,
while the replay was being built. This is what phase 4 feels like:

| Replay policy | Level 1 | Level 5 |
| --- | --- | --- |
| Every event applied, book seeded from the first row | 2.5% | 0.1% |
| + window sync when a price comes into view | 24% | 3% |
| + uncertain orders for those that left the window | 94.5% | 67% |
| + message sizes are the truth (cancel more than held) | 99.99% | 99.2% |
| + repair the book after a fill mismatch | 100% | 99.97% |
| + a delete smaller than held gives the rest back | 100% | 100% |

Try it: `python3 scripts/validate.py ... --no-sync` switches the window sync off.

**Steps**
1. Load both files with `data/lobster.py` (provided) and check that prices come out as integers.
2. Write the event-to-engine mapping above (`_apply` and `_execute_group` in `data/replay.py`). Read the provided helper methods first: they implement the window rules.
3. Replay the day, comparing the top N levels after every message (after a whole group of executions, not in the middle of one).
4. For each mismatch: find the message, print the book before and after, form a hypothesis, write a failing test, fix it, and log it as a GitHub issue.

**Checkpoint.** The full day replays and the match rate is recorded. Aim for 100% of book states, and explain every fill mismatch.

**Files.** `data/lobster.py` (the loader) is provided. In `data/replay.py` the loop, the comparison and the window bookkeeping (the window sync, unseen and uncertain orders, the repair) are provided; you write the event mapping and the execution check (`_apply` and `_execute_group`, marked TODO), and your own `tests/test_phase4_replay.py`. Check: `python3 -m pytest tests/checkpoints/test_phase4_replay.py`, then `python3 scripts/validate.py MESSAGE_FILE ORDERBOOK_FILE`.

Targets for a correct engine:

| Data | Book states matched | Execution groups matched through the engine |
| --- | --- | --- |
| Synthetic day, levels 1 / 5 / 10 | 100% | all |
| AMZN 21 June 2012, level 1 (57,515 messages) | 100% | about 4,060 of 4,080 |
| AMZN 21 June 2012, level 5 (155,935 messages) | 100% | about 5,540 of 5,545 |

The few remaining fill mismatches are real exchange behaviour, not
bugs: some are the same fills in a different order within one
nanosecond, and the others, mostly near the open and close, are orders
filled in an order plain price-time priority doesn't predict. Explain
each one in an issue.

**Bugs you are likely to meet**
- Assuming the message file has every event: it only has events inside the top N levels.
- Comparing more levels than the file has (a level-1 file can't check level 2).
- Reading `direction` on an execution as the buyer's or seller's side. It's the *resting* order's side: an executed sell order was a buyer-initiated trade.
- Comparing the book in the middle of a group of executions.
- Forgetting the dummy prices for empty levels.
- Prices loaded as floats.

**Check your understanding**

<details><summary>Why does the level-1 file have fewer messages than the level-5 file for the same day?</summary>

A level-N message file only records events that change the top N levels. Activity at levels 2–5 is in the level-5 file but not the level-1 file.
</details>

<details><summary>Why validate against real data when all the tests pass?</summary>

Tests check only the cases you thought of. Real data contains the ones you didn't. Here, the synthetic test day had every event in it, so it never showed that real files leave events out.
</details>

**Interview angle.** "Tell me about a hard bug." Use one from this phase: the symptom (a mismatch at message k), your hypothesis, the test that reproduced it, the fix, and how you knew it was fixed. The table above shows the shape of a good answer: a number that moved because of a specific discovery.


**Go deeper** ([KNOWLEDGE.md](KNOWLEDGE.md#phase-4-market-data-and-replay)): L1, L2 and L3 market data · snapshots, incremental updates and sequence gaps · event sourcing and deterministic replay · a debugging method against ground truth · fast data handling with pandas and NumPy.

---

## Phase 5: Speed & demo

**Goal.** Measured throughput and latency; one optimisation found by profiling and proved by re-measuring; a README with results; a short demo.

**Learn.**
- **Throughput:** messages per second over the whole day.
- **Latency:** time per message. Report the median *and* the 99th percentile. Trading cares about the worst moments, and an average hides them.
- **Profiling:** cProfile reports *own time* (inside a function itself) and *cumulative time* (including everything it calls). Optimise where own time is high.
- **Noise:** the same benchmark varies between runs. Run it several times; report the best or the median, never a single run.

**Steps**
1. Run `python3 scripts/benchmark.py MESSAGE_FILE ORDERBOOK_FILE --profile`.
2. Read `results/profile.txt`. Find the largest cost that your own code causes.
3. Change one thing, re-run the benchmark and the tests, and record before and after.
4. Write the README: what it is, how to run it, a results table with the machine it ran on, one chart, and a diagram of the five parts (order, book, engine, replay, validation).
5. Rehearse the demo (below).

<details><summary>Hint: what a typical profile shows</summary>

One of the largest costs is often not matching at all, but `enum.__call__`: `Side(...)` called for every message in the replay and again inside `Order`. Mapping directions through a plain dict, and only converting in `Order` when the value isn't already a `Side`, gives a measurable speed-up. The exact gain varied a lot from run to run, which is a good example of benchmark noise.
</details>

**Files.** `scripts/benchmark.py`, `scripts/compare_structures.py` and `scripts/demo.py` are provided; your results go in `results/` and the README. For scale: a plain-Python engine on one cloud machine with Python 3.13 reached about 100,000 messages per second on the real AMZN level-5 day (median about 6 µs, 99th percentile about 42 µs per message, including the window bookkeeping), and about 230,000 on the synthetic day.

**The demo** (`python3 scripts/demo.py MESSAGE_FILE ORDERBOOK_FILE`):
1. The problem in one sentence: an exchange has to match buyers and sellers fairly and fast.
2. A book, and a market order walking through its levels.
3. A full day replayed and checked against the exchange.
4. The numbers: match rate, messages per second, what profiling found.
5. One design decision and one bug, each told as a short story.

**Check your understanding**

<details><summary>Why is Python slow here, and what would C++ change?</summary>

Every object is a separate heap allocation with type checks, attribute lookups are dictionary lookups, and the interpreter loop adds overhead to every line. C++ gives inlined code, contiguous memory and no interpreter. Rewriting the matching loop in C++ is the natural next step.
</details>

**Interview angle.** "How would you design an exchange?" A gateway (validation, risk checks) feeds a sequencer (one total order of events). That feeds a matching engine per instrument (single-threaded, in memory), then market-data publishing and trade reporting. Every event is journalled so the state can be rebuilt by replaying it, which is exactly what phase 4 did.


**Go deeper** ([KNOWLEDGE.md](KNOWLEDGE.md#phase-5-performance-and-system-design)): benchmarking properly · deterministic versus sampling profilers · making Python faster (PyPy, Cython, Numba, pybind11) · making C++ fast (memory layout, no allocation, pools) · single-threaded matching and lock-free queues · designing an exchange.

---

## After the five phases

- **C++ rewrite:** port the matching loop and compare speed on the same day. Start from [`cpp/orderbook.hpp`](../cpp/orderbook.hpp): it has the types, the interface and the design questions to answer, and `cpp/test_orderbook.cpp` has the tests to pass (the build command is at the top of the header).
- **Prediction extension:** measure the order-book imbalance I = (Vbid − Vask) / (Vbid + Vask) after each message. Test whether it predicts the next mid-price move: fit on the morning, test on the afternoon, and compare with always guessing the more common direction.

---

## Write it up for your CV

The CV entry is the last artifact. A reader gives it a few seconds, so
it should say what you built, how you know it works, and how fast it is,
with numbers. An interviewer will then pick one bullet and ask you to
explain it, so every claim must be one you can talk through.

### The entry

Put it under **Projects** (or **Technical projects**), with the repo link:

> **Order Matching Engine** | Python, C++ | github.com/[you]/order-matching-engine | [Month Year]
> - Built a limit order book and price-time-priority matching engine in Python (limit and market orders, partial fills, cancels), with [N] unit and differential tests.
> - Replayed a full NASDAQ trading day ([M] messages, LOBSTER data) and matched the exchange's own order book on [X]% of events; traced each mismatch to a root cause and a regression test.
> - Profiled and optimised the hot path to [Y] messages/s (median [L] µs per message), a [Z]% speed-up from removing [what you changed].

Three bullets is usually right; four if one is clearly strong. Each one
follows the same pattern: **action verb → what you built → how you know
it works or how much it improved.**

### Bullet bank

Choose the bullets that match the role, and fill the brackets with your own measured numbers.

| Angle | Bullet | Best for |
| --- | --- | --- |
| Data structures | Chose the book's data structures from the operation mix (≈50% adds, ≈33% cancels): O(1) best price, O(1) cancel by order id; benchmarked three alternatives on real and deep books | Software engineer |
| Correctness | Validated the engine against [M] real exchange messages: [X]% of book states matched exactly, plus fill-by-fill checks of every trade | All |
| Testing | Wrote [N] tests, including differential tests that run several implementations on random order flow and require identical results | Software engineer |
| Performance | Benchmarked throughput and tail latency (median and p99); found the main cost with cProfile and cut it by [Z]% | Quant developer |
| Flexible design | Made the matching rule pluggable (price-time, price-size, pro-rata; IOC and FOK orders) without changing the core loop, with tests proving all rules trade the same quantity at each price | Software engineer, quant developer |
| C++ | Ported the order book to C++20 (std::map levels, list + iterator index for O(1) cancel, template policy for the priority rule); [W]× faster than the Python version on the same data | Quant developer, low-latency roles |
| Research (extension) | Tested order-book imbalance as a short-term price signal: trained on the morning, tested on the afternoon, compared with a baseline; [result, stated honestly] | Quant researcher, data science |

### Skills line

List only what the project actually used: *Python (pandas, NumPy, pytest, cProfile), C++20 (STL, templates), data structures and algorithms, Git/GitHub, market microstructure (limit order books, LOBSTER/NASDAQ data).*

### Rules for the numbers

- **Real data, not synthetic.** The match rate and throughput on a CV must come from the real LOBSTER day, not the synthetic test day.
- **Say what the number is.** "[Y] messages/s on one laptop core" is credible; an unqualified big number invites suspicion.
- **Best or median of several runs,** with the machine recorded in the README.
- **An honest result is a strong result.** "The signal was real but too small to profit from after costs" is a better interview story than an overclaimed one.
- **Only claim what you wrote.** If AI helped with the file loading, that's fine; the bullets should be about the parts you designed and can explain.

### Back every bullet with a story

Before an interview, prepare a two-minute answer for each bullet: the
problem, the options, what you chose and why, and the evidence. The
"Interview angle" in each phase above is the starting point:

| Bullet | Story to prepare |
| --- | --- |
| Data structures | Phase 2: the operation mix, the options table, the measurement that surprised you |
| Correctness | Phase 4: the hardest mismatch, from symptom to fix |
| Performance | Phase 5: what the profile showed, what you changed, before and after |
| Flexible design | Phase 3: which rule changes which component, and the test that proves nothing else changed |

### A short version for LinkedIn or a personal site

> Built an order matching engine (the core of a stock exchange) in Python and C++. It rebuilds a real NASDAQ trading day message by message, matches the exchange's own order book on [X]% of events, and processes [Y] messages a second. Design notes, tests and benchmarks are on GitHub: [link].

### Before you add it

- [ ] Repo public, with a README that shows the results table, the machine, and how to run it
- [ ] Numbers measured on the real LOBSTER day, best or median of several runs
- [ ] Each bullet backed by a story you've said out loud at least once
- [ ] Link checked: it opens the repo, and the README renders

@helena
