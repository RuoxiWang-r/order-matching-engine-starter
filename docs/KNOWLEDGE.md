# Going deeper: knowledge points by phase

[GUIDE.md](GUIDE.md) covers what to build. This file covers the ideas
around it: the computer science, the Python and C++ details, and the
variations interviewers like to ask about. Each phase in the guide ends
with a "Go deeper" list pointing here.

Each knowledge point has the same parts: what it is, why it matters in
this project, how it looks in **Python** and in **C++**, and something
to try or a question to answer.

**Contents**
- [Phase 1: representing orders](#phase-1-representing-orders)
- [Phase 2: data structures, Python and C++](#phase-2-data-structures-python-and-c)
- [Phase 3: matching rules and designing for change](#phase-3-matching-rules-and-designing-for-change)
- [Phase 4: market data and replay](#phase-4-market-data-and-replay)
- [Phase 5: performance and system design](#phase-5-performance-and-system-design)

---

## Phase 1: representing orders

### 1.1 Prices: floats, integers, decimals

Binary floating point can't represent most decimal fractions exactly
(0.1 + 0.2 ≠ 0.3), so two "equal" prices can compare unequal, and
price-time priority breaks. Exchanges trade in **ticks**, the minimum
price step. Storing prices as integer ticks makes equality exact and
arithmetic fast.

| | Python | C++ |
| --- | --- | --- |
| Integer ticks | `int` (no overflow, ever) | `std::int64_t` |
| Exact decimals | `decimal.Decimal` (exact, much slower) | no standard type; libraries exist |
| This project | LOBSTER prices: dollars × 10,000 as `int` | `using Price = std::int64_t` |

**Try it.** In C++, price × quantity can overflow a 32-bit `int` for a
large order. What's the largest notional value an `int64_t` can hold at
LOBSTER's scale?

### 1.2 Time and ordering

Time priority needs a strict "who came first". Timestamps can tie (two
orders in the same nanosecond), and clocks can go backwards. Exchanges
give every event a **sequence number**, a counter that only goes up. The
order of events is defined by the sequence number, not by the clock.

- In Python, a dict's insertion order can serve as arrival order; a price-size level needs an explicit arrival counter, such as `itertools.count()`.
- In C++, a `std::uint64_t` counter incremented for every resting order does the same job.

**Question.** Why does a deterministic engine matter? (Replaying the
same input must give the same output: that's how you debug, audit and
recover after a crash.)

### 1.3 The order lifecycle and order types

An order moves through states: *new → partially filled → filled*, or
*→ cancelled*. Order types change how it enters the book:

| Type | Meaning | In this project |
| --- | --- | --- |
| Limit | Trade at this price or better; rest the remainder | `Order(price=...)` |
| Market | Trade now at any price; drop the remainder | `Order(price=None)` |
| IOC (immediate or cancel) | Limit order whose remainder is dropped, not rested | `tif=TimeInForce.IOC` |
| FOK (fill or kill) | All of it now, or nothing | `tif=TimeInForce.FOK` |
| GTC / day | Rests until cancelled / until the session ends | `GTC` is the default |
| Stop | Becomes a market or limit order when a trigger price trades | Exercise |

FOK is the interesting one to implement: it must check that enough
quantity is available **before** touching the book
(for example, a method that adds up the crossing quantity on the other side). Trading first and undoing it later is
much harder to get right.

### 1.4 Modelling data

| | Python | C++ |
| --- | --- | --- |
| Record type | `@dataclass(slots=True)`: no per-object dict, less memory, faster attributes | `struct` with value semantics |
| Fixed set of values | `IntEnum` (`Side.BUY == 1` matches LOBSTER's codes) | `enum class Side` (no implicit conversion to int) |
| Immutable records | `@dataclass(frozen=True)` for `Trade` | `const` members, or just never mutate |

---

## Phase 2: data structures, Python and C++

### 2.1 Cost = operations × frequency

Big-O describes how the cost grows; the operation mix says which costs
matter. For an order book, roughly half of messages add, a third cancel
and a fifth trade. So *cancel from the middle of a queue* matters as much
as *find the best price*, which surprises most people.

Two more ideas you need:
- **Amortised cost:** a Python list's `append` is O(1) on average, although it occasionally copies everything to grow. A heap with lazy deletion is O(1) amortised for "best price" for the same kind of reason.
- **Constants and locality:** O(L) on 20 levels in fast C code can beat O(log L) in a tree whose nodes are scattered across memory. That's what `scripts/compare_structures.py` shows.

### 2.2 Hash maps: the id index

Every cancel says "order 12345", so the book needs id → order in O(1).

| | Python `dict` | C++ `std::unordered_map` |
| --- | --- | --- |
| How it works | Open addressing; **keeps insertion order** (guaranteed since 3.7) | Buckets of linked nodes |
| Lookup / insert / erase | O(1) average | O(1) average |
| What breaks on growth | Nothing you hold (you hold objects) | Rehash invalidates **iterators**, not references or pointers to elements |
| Gotcha | — | Worst case O(n) with a bad hash; `reserve()` up front avoids rehashing |

### 2.3 Ordered containers: the price levels

| | Python | C++ |
| --- | --- | --- |
| Built in | **None.** A sorted `list` + `bisect` | `std::map` (red-black tree) |
| Library | `sortedcontainers.SortedDict` | `absl::btree_map`, `boost::flat_map` |
| Best price | `prices[0]` or `prices[-1]`: O(1) | `begin()`: O(1) |
| New level | O(L) insert (fast memmove) | O(log L) |
| Bids highest first | read from the end | `std::map<Price, Level, std::greater<Price>>` |

In C++ the comparator gives the order, so `begin()` is the best price on
both sides. That's why one generic matching loop can serve both
(`cpp/orderbook.hpp`).

### 2.4 Queues at one price

| Container | Take the first | Cancel from the middle | Python | C++ |
| --- | --- | --- | --- | --- |
| Dynamic array | O(n) | O(n) | `list.pop(0)` | `vector::erase(begin())` |
| Double-ended queue | O(1) | O(n) | `collections.deque` | `std::deque` |
| Doubly linked list + id → node | O(1) | **O(1)** | (rarely hand-written) | `std::list` + `unordered_map<Id, list::iterator>` |
| Insertion-ordered hash map | O(1) | **O(1)** | `dict` | no direct equivalent |

The C++ trick is that **`std::list` iterators stay valid** when other
elements are inserted or erased. The id index can store an iterator and
cancel with `list.erase(it)` in O(1), with no searching. The price is
locality: list nodes are scattered in memory. Production engines use
*intrusive* lists, where the order object holds its own prev/next
pointers, allocated from a pool.

### 2.5 Heaps

| | Python `heapq` | C++ `std::priority_queue` | C++ `std::set` as a priority queue |
| --- | --- | --- | --- |
| Top | O(1) | O(1) | O(1) (`begin()`) |
| Push / pop | O(log n) | O(log n) | O(log n) |
| Remove any element | no: use lazy deletion | no | **yes**, O(log n), by iterator |
| Change a key | no: push a new entry, skip the stale one | no | `extract` → edit → `insert` (C++17, no allocation) |
| Max-heap | negate the key | it *is* a max-heap by default | choose the comparator |

**Lazy deletion:** leave removed or outdated entries in the heap, and
skip them when they reach the top. It's useful twice in this project: a heap
of price levels, and a heap of orders by size for price-size priority.

### 2.6 Arrays indexed by price tick

If prices stay within a band (say ±10% of the open, in one-cent ticks),
keep a plain array with one slot per tick and an index for the best
price. Add, cancel and best price are all O(1), and memory is
contiguous. When the best level empties, scan to the next non-empty slot.
That's usually a few steps, because books are dense near the top. This is
the usual answer to "what would you do at a million orders a second?"

- Python: `list` of levels (it helps less in Python, where the interpreter dominates).
- C++: `std::vector<Level>` plus a best-index, and a bitmap to skip empty ticks quickly.

### 2.7 Memory, ownership and invalidation (C++)

| Container | Iterators/references invalidated by |
| --- | --- |
| `vector` | growth (all); insert/erase (at and after the point) |
| `deque` | insert at the ends (iterators only); erase in the middle (all) |
| `list`, `map`, `set` | only erasing that element |
| `unordered_map` | rehash (iterators only); erasing that element |

**Ownership:** store orders **by value** in one place, and refer to them by
iterator or index. Copies in two containers drift apart; the second
practice file in [`practice/`](../practice/README.md) shows exactly this.
`shared_ptr` adds an atomic reference count and a heap allocation per
order, and solves nothing here.

**Python:** every object carries overhead (a small object is roughly
50–100 bytes). `__slots__` (or `dataclass(slots=True)`) removes the
per-object `__dict__`.

---

## Phase 3: matching rules and designing for change

### 3.1 Where each rule plugs in

"Best price first" is fixed. Everything else is a separate, swappable
decision. In a good design each lives in exactly one place. Here is one
design that works; yours may name things differently, but each decision
should still have one home:

| Decision | Rule examples | Python (one design) | C++ (`cpp/`) |
| --- | --- | --- | --- |
| Which order first, within a price | time (FIFO), size | the level container: `PriceLevel`, `SizePriorityLevel` (passed as `level_cls`) | template parameter: `OrderBook<FifoLevel>`, `OrderBook<SizeLevel>` |
| How one price is shared out | one at a time, pro-rata | `MatchingEngine._match_level`, overridden by `ProRataEngine` | (exercise) |
| What happens to the remainder | rest, drop (IOC), all-or-nothing (FOK) | `Order.tif` | (exercise) |
| How price levels are stored | sorted list, heap, scan | `side_cls` (`engine/alternatives.py`) | `std::map` |

```python
from engine.rules import make_engine
e = make_engine("price-size")      # or "price-time", "pro-rata"
```

**The property that ties them together** (in `tests/checkpoints/test_variants.py`): with
the same orders and no cancels, every rule trades the **same quantity at
each price** and leaves the **same depth**. The rules only change *which*
resting orders get the fills. If a new rule breaks this, it has a bug.

### 3.2 Price-time priority (FIFO)

The default on most stock exchanges. It rewards being early, which
encourages posting orders and tightens spreads. Container: a queue.

### 3.3 Price-size priority

At the same price, the larger order trades first, with arrival time
breaking ties. It rewards size over speed. Container: a heap or ordered
set keyed on (−size, arrival).

- **A decision to make:** rank by remaining size or original size? Ranking by remaining means a partly filled big order can drop behind a smaller untouched one. Both readings are defensible; say which you chose.
- **Re-keying:** a partial fill changes the key. Python pushes a new heap entry and skips the stale one; C++ uses `set::extract` and re-inserts.

### 3.4 Pro-rata allocation

The incoming quantity is shared across *all* orders at the price, in
proportion to their size. 100 and 300 resting, 200 incoming → 50 and 150.
Some futures markets use this, often with refinements.

- **Rounding:** allocations are whole lots, so `floor(q × size / total)` leaves a few lots over. One simple choice: give them out one at a time in arrival order. Other choices: largest remainder first, or to the biggest order.
- **Real refinements to try:** a *top-order* priority slice for the order that set the best price first; a *minimum allocation* below which an order gets nothing; a cap on how much one order can take.
- **Why it can't just be a container:** pro-rata touches every order at the level in one step, so it replaces the per-level loop (`_match_level`) rather than the queue.

### 3.5 More variants to try as exercises

| Variant | What changes | Where it would go |
| --- | --- | --- |
| Iceberg (hidden size) | Only part of the order is visible; when it's used up, a new slice appears at the **back** of the queue | Level container + depth reporting |
| Post-only | Rejected if it would trade on arrival (it must add liquidity) | `submit`, before matching |
| Self-trade prevention | Two orders from the same owner must not trade | inner loop, before recording a trade |
| Stop orders | Held aside until the last trade price reaches the trigger | a separate trigger book, checked after each trade |
| Opening auction | Collect orders, then trade everything at the one price that maximises volume | a separate "uncross" step |

### 3.6 Polymorphism: how the plug-in points work

| | Python | C++ |
| --- | --- | --- |
| Swap a component | pass a class (`level_cls`), duck typing | template parameter (policy-based design) |
| Override one step | subclass and override `_match_level` | `virtual` function, or CRTP |
| Cost | a method lookup per call | templates: none (resolved at compile time); virtual: an indirect call |
| Downside | errors show up at runtime | template errors are verbose; each policy is a separate compiled type |

**Interview question.** "How would you support a new matching rule
without touching the rest of the engine?" Name the decision that changes,
isolate it behind one interface, and prove nothing else changed with a
differential test.

### 3.7 Testing techniques

- **Invariants:** quantity is conserved; best bid < best ask after matching; a level's total equals the sum of its orders.
- **Differential testing:** two implementations, same random input, identical output. Use it across your book structures (`engine/alternatives.py`) and across rules (`tests/checkpoints/test_variants.py` does this).
- **Property-based testing:** the `hypothesis` library generates inputs and *shrinks* a failure to the smallest case that still fails.
- **C++ sanitizers:** build with `-fsanitize=address,undefined` to catch use-after-free, which dangling iterators cause, and undefined behaviour. Run the C++ tests this way too.
- **Code review:** [`practice/`](../practice/README.md) has three buggy books to review.

---

## Phase 4: market data and replay

### 4.1 Levels of market data

| Level | Contents | Example |
| --- | --- | --- |
| L1 | Best bid and ask (top of book) | a price ticker; a LOBSTER level-1 file |
| L2 | Total size at each price level | LOBSTER's order-book file (top N levels) |
| L3 | Every order event, with order ids | LOBSTER's message file, but only for the top N levels |

LOBSTER's files are reconstructed from NASDAQ's order-level feed (ITCH).
This project rebuilds L2 from L3 and checks it against the given L2,
which is exactly what a market-data system does.

**The "level" in a LOBSTER file name is a window size.** A level-N file
shows the top N price levels, and its message file only includes events
that change those levels. Events deeper in the book are left out. So the
same day is a different file at each level: for Amazon on 21 June 2012,
57,515 messages at level 1 and 155,935 at level 5. A bigger window means
more events, a fuller check, and less guessing about what happened out of
view. Level 5 or 10 is the right choice for the main result.

### 4.2 Snapshots, gaps, and what you can't see

Live feeds send a **snapshot** (the whole book), then **incremental
updates** with sequence numbers. If a sequence number is skipped, the
book can't be trusted until a new snapshot arrives.

A level-N file is a permanent version of that problem: everything outside
the window is a gap. The replay deals with it the way a market-data
system would:
- **Resynchronise from the snapshot when you can.** Each order-book row is a snapshot of the window. When a price comes into view, set its quantity from the row (the *window sync*).
- **Track what you're unsure of.** An order that left the window may have been cancelled without a message: mark it *uncertain*.
- **Let the authoritative source win.** A message's size is the truth. If it disagrees with the engine's view of that order, adjust the unseen or uncertain quantity at the same price.
- **Count every adjustment.** The window syncs are reported, so the result is honest about how much was observed rather than rebuilt.

The "orders already resting before the file starts" problem is the first
case of the same thing: the first row is the first sync.

### 4.3 Event sourcing and replay

If every input event is journalled in order, the state can always be
rebuilt by replaying the journal. That gives crash recovery, audit
("why did this trade happen?") and debugging. It only works if the engine
is **deterministic**: no dependence on wall-clock time, random numbers or
hash-table iteration order.

### 4.4 Debugging against ground truth

1. Find the **first** mismatch; later ones are usually consequences.
2. Print the book before and after that message, plus the message itself.
3. Form one hypothesis, and write the smallest failing test for it.
4. Fix, then re-run the whole day. Log it as an issue with the message number.

### 4.5 Data handling in Python

Iterating over a pandas DataFrame row by row is slow (each row becomes a
new object). The replay pulls each column out as a NumPy array once and
indexes those. Keep integer columns as integer `dtype`s, so prices never
become floats.

---

## Phase 5: performance and system design

### 5.1 Benchmarking properly

- Repeat runs; report the best or the median, with the machine and versions.
- Report **percentiles** (median, p99, max), not the mean: trading cares about the slow tail.
- Warm up first (caches, and the JIT in PyPy or Java).
- Change one thing at a time, and re-run the tests after every speed-up.

### 5.2 Profiling

| | Python | C++ |
| --- | --- | --- |
| Deterministic (every call) | `cProfile` (used here): exact counts, some overhead | `gprof`, `callgrind` |
| Sampling (low overhead) | `py-spy` | `perf`, Instruments (macOS) |
| Read it as | **own time** = inside the function; **cumulative** = including callees | same |

### 5.3 Making Python faster

In rough order of effort:
1. Avoid repeated work in the hot loop: object construction (the `Side(...)` call found in phase 5), attribute lookups, repeated conversions.
2. `__slots__`, local variables for hot lookups, fewer function calls.
3. A different interpreter: PyPy.
4. Compile the hot part: Cython, Numba (for numeric arrays), or C++ called from Python with `pybind11`.

### 5.4 Making C++ fast

- **Memory layout** matters most: contiguous arrays beat pointer-chasing (array of ticks versus `std::map`; intrusive lists versus `std::list`).
- **No allocation in the hot path:** preallocate, and use object pools.
- **Branch prediction:** a predictable loop is fast; random branches stall.
- Measure with Google Benchmark, and build with `-O2` or `-O3`.

### 5.5 Concurrency

Matching is usually **single-threaded per instrument**. One thread owns
the book, so there are no locks. Other threads handle network input,
market data and logging, connected by lock-free queues. The LMAX
Disruptor (a ring buffer shared between threads) is a well-known example
of this design.

### 5.6 System design: an exchange

```
clients → gateway (validation, risk checks) → sequencer (one total order of events, journalled)
        → matching engine per instrument (in memory, single-threaded)
        → market data publisher (L1/L2/L3)  +  trade reporting / clearing
```

Points to make in an interview:
- The journal plus a deterministic engine gives recovery by replay (phase 4).
- Matching rules are per product and pluggable (phase 3).
- Latency budget: where each microsecond goes.

@helena
