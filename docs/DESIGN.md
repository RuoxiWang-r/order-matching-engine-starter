# Design: order matching engine

*Fill in sections 1–4 in phase 1, before writing engine code. Add section 5 in phase 2 and section 6 in phase 4. Keep it short: tables and a few sentences, not essays. Replace every prompt in italics.*

## 1. Goal

*One or two sentences: what does this engine do, and how will you know it's right?*

## 2. Requirements

| Must | Detail |
| --- | --- |
| Order types | *Which order types, and what happens to the part that can't trade?* |
| Matching rule | *State the priority rule exactly. At what price does a trade happen?* |
| Partial fills | *What happens to each side of a partial fill?* |
| Cancels | *Full, partial? What happens with an unknown id?* |
| Queries | *What can be asked of the book?* |
| Output | *What does a trade record contain?* |
| Validation | *How will you check against real data?* |

Out of scope: *list what you are deliberately not building.*

## 3. Interfaces

*The classes and methods other code will call, with their arguments and what they return or raise. The docstrings in `engine/` give the interface the tests expect; add anything else you decide on.*

```python
Order(...)
OrderBook.add(...)      OrderBook.cancel(...)
MatchingEngine.submit(...) -> ...
```

*How are prices stored, and why?*

## 4. Operations and how often they happen

*Which operations does the book perform, and roughly what share of all messages is each? Estimate first, then count on the real or synthetic LOBSTER file (event types 1, 2–3 and 4).*

| Operation | Share of messages | What the book must do |
| --- | --- | --- |
| New limit order | | |
| Cancel / delete | | |
| Execution | | |

*So the book must be fast at: ...*

## 5. Data structure decision (phase 2)

| Need | Options considered | Chosen | Why (cost, and the evidence) |
| --- | --- | --- | --- |
| Order by id | | | |
| Queue at one price | | | |
| Best price | | | |

*What did `scripts/compare_structures.py` show, and did it match your prediction?*

## 6. Replay policy for LOBSTER data (phase 4)

*A level-N file only has events inside the top N price levels. Say how your replay handles what it can't see.*

| Case | Policy | Why |
| --- | --- | --- |
| A price comes into the visible window | | |
| A known order's price leaves the window | | |
| An event on an order id never seen | | |
| Orders resting before the file starts | | |
| Executions (type 4) | | |
| Hidden executions (5), cross trades (6) | | |
| Trading halt (7) | | |
| Levels compared | | |

## 7. Testing plan

*Which kinds of tests, and what each one catches: unit tests per rule, invariants, differential tests, validation against real data.*

## Decision log

| Date | Decision | Why | Alternatives |
| --- | --- | --- | --- |
| | | | |
