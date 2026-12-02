# Code review practice: three order books with bugs

Three short C++ order books, written as interview practice. Each one
compiles (or nearly does) and looks plausible, and each has bugs worth
finding. Reading code critically is a skill interviews test directly:
"here is some code, what's wrong with it?"

**How to use these.** For each file, before opening the answers:

1. Say what data structure it uses for the price levels and for the queue at each price, and what each operation costs.
2. Find the bugs. For each one, write the **test that would catch it**: a few orders in, the trades you expect out.
3. Then compare with the answers, and use what you found when you write your own C++ book in [`../cpp/`](../cpp/orderbook.hpp).

## The problem behind files 1 and 2: price-size priority

An exchange normally matches resting orders by price, then time (first
in, first out). For a new product, matching changes to **price, then
quantity**. At the same price, the resting order with the larger
quantity trades first, whichever arrived earlier.

Example: an ask of 10 rests at 300. A buy of 6 at 300 arrives. It should
trade once, 6 at 300, leaving 4 resting. No cancels or changes need to
be supported.

---

## Exercise 1: `review_1_single_heap.cpp`

One priority queue holds every resting sell order, ordered by price,
then size.

<details><summary>Answers</summary>

**Doesn't compile:**
- The comparator uses `a.Price`, but `Price` is a type alias; the member is `Cost`.
- `order.IsBuy()` calls a data member as if it were a function.

**Logic bugs** (each needs a test):
1. **The incoming order never shrinks.** It's a `const&`, so `GetRemainingQuantity()` stays the same and the loop keeps trading until the book is empty. *Test:* asks of 5 and 5 at 300, buy 5 at 300 → exactly one trade.
2. **Trades pile up across calls.** `Trades t` is a class member, so each call returns every trade so far. *Test:* two separate buys; the second call returns only its own trades.
3. **Sells never trade and buys never rest.** Only a buy is ever matched; a sell always rests, even if it crosses a resting buy. *Test:* buy 5 at 300 rests, then sell 5 at 300 → one trade.
4. **No early stop.** When the cheapest ask is above the buy's price, everything behind it is too, but the loop pops the whole heap into `temp` and pushes it back: O(n log n) per order.

**Design point:** one heap of all orders mixes two orderings (price, then size), and there is no way to see the book by level. File 2 fixes this by splitting it: a map of price levels, each with its own heap.
</details>

## Exercise 2: `review_2_size_priority_map.cpp`

`std::map<Price, priority_queue<Order>>` per side: price order from the
map, size order from a heap inside each level.

<details><summary>Answers</summary>

1. **Equal prices never trade.** A buy is matched with `std::greater<Price>`, so it only crosses when buy price > ask price, never when they're equal. The problem's own example (ask 10 @ 300, buy 6 @ 300) gives **zero trades**. Use `>=` (and `<=` for sells). *Test:* exactly that example.
2. **Ties in size have no order.** `CmpMax` compares only remaining quantity, so two equal orders come out in whatever order the heap gives. Add arrival time as a second key so the result is deterministic. *Test:* two resting orders of 5; the earlier one trades first.
3. **Rank after a partial fill:** a partly filled order goes back into the heap ranked by its *smaller* remaining size. That's a reasonable reading of the rule, but it's a decision to state, not an accident. Ranking by original size is the other choice.
4. **Missing headers:** `<algorithm>` for `std::min` and `<functional>` for `std::greater`.

**What's good:** the structure. A map of levels, each with a container that defines the priority rule, is the right design. Changing the container changes the rule; nothing else needs to change.
</details>

## Exercise 3: `review_3_fifo_with_cancel.cpp`

Standard price-time book with cancels: `std::map<Price, vector<Order>>`
per side, plus `unordered_map<Id, shared_ptr<Order>>`.

<details><summary>Answers</summary>

1. **Equal prices never trade** (the same strict-comparison bug as exercise 2). *Test:* sell 5 @ 100, buy 5 @ 100 → one trade.
2. **Taking the front of a `vector` is O(n).** `erase(begin())` shifts every remaining order. Use `std::list` or `std::deque`.
3. **Cancel is a linear search** (`remove_if` over the level). To cancel in O(1), store a `std::list::iterator` in the id map; list iterators stay valid when other elements are erased.
4. **The id map holds stale copies.** `orderLog_` stores a `shared_ptr` to a *copy* of the order, while the book holds another copy by value. Fills update the book copy only. Filled orders are never removed from the map, so it grows forever, and `shared_ptr` adds a reference count for no benefit.
5. **`throw;` with no active exception** calls `std::terminate`. Throw a real exception, or rely on the enum covering every case.
6. **Missing headers and an unused variable** (`<iostream>`, `<algorithm>`, `<stdexcept>`; `price` in `CancelOrder`).

**What to build instead:** a `std::list` per price and an id map storing iterators. That's `FifoLevel` in your own [`../cpp/orderbook.hpp`](../cpp/orderbook.hpp).
</details>

---

## Tests that catch these bugs

These are in [`../cpp/test_orderbook.cpp`](../cpp/test_orderbook.cpp) or [`../tests/checkpoints/test_variants.py`](../tests/checkpoints/test_variants.py). Exercise 1's bugs need the tests described in its answers; writing them is part of the exercise.

| Test | Catches |
| --- | --- |
| Equal prices cross | The strict comparison bug (exercises 2 and 3) |
| Price-size practice example (ask 10 @ 300, buy 6 @ 300) | Exercise 2's bug 1 |
| Equal sizes fall back to arrival order | Exercise 2's bug 2 |
| Cancel from the middle, twice | Exercise 3's bugs 3 and 4 |
| Market order never rests | A remainder resting without a price |

@helena
