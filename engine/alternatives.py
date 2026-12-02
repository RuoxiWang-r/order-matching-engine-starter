"""Phase 2 / phase 5 — other ways to store the price levels, for comparison.

scripts/compare_structures.py runs the same work through every entry in
STRUCTURES and reports operations per second. To use it:

  1. Make OrderBook accept side_cls: the class that stores one side's
     price levels (for example a class named BookSide in order_book.py).
  2. Add your own structure to STRUCTURES below.
  3. Write at least one alternative here (an unsorted dict you scan for
     the best price, or a heap with lazy deletion; see the tables in
     docs/GUIDE.md, phase 2), and add it too.
  4. Run the script on a normal day and on a deep book. Before you look
     at the numbers, predict which will win in each case.

Every structure must pass the same tests. A good extra test: run them all
on the same random orders and require identical trades and books
(a differential test, docs/KNOWLEDGE.md 3.7).
"""

STRUCTURES: dict = {
    # "sorted list (mine)": BookSide,
    # "unsorted dict scan": UnsortedSide,
    # "heap, lazy deletion": HeapSide,
}
