"""Phase 4 checkpoint: replay on tiny hand-made LOBSTER files (including the
cases a level-N file creates), then a short synthetic day checked end to end."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from data.lobster import DUMMY_ASK, DUMMY_BID, MESSAGE_COLUMNS, load_messages, load_orderbook
from data.replay import Replayer

ROOT = Path(__file__).resolve().parents[2]


def frames(messages, book_rows, levels=2):
    msgs = pd.DataFrame(messages, columns=MESSAGE_COLUMNS)
    rows = np.array(book_rows, dtype=np.int64).reshape(len(book_rows), levels, 4)
    return msgs, rows


def row(asks, bids, levels=2):
    out = []
    for k in range(levels):
        ap, asz = asks[k] if k < len(asks) else (DUMMY_ASK, 0)
        bp, bsz = bids[k] if k < len(bids) else (DUMMY_BID, 0)
        out += [ap, asz, bp, bsz]
    return out


def test_new_cancel_delete_and_execution():
    msgs, rows = frames(
        [
            [1.0, 1, 11, 50, 1000, -1],      # new ask
            [2.0, 1, 12, 40, 995, 1],        # new bid
            [3.0, 2, 12, 10, 995, 1],        # partial cancel: 30 left
            [4.0, 4, 11, 50, 1000, -1],      # a buyer takes all of order 11
            [5.0, 3, 12, 30, 995, 1],        # delete the rest of order 12
        ],
        [
            row([(1000, 50)], []),
            row([(1000, 50)], [(995, 40)]),
            row([(1000, 50)], [(995, 30)]),
            row([], [(995, 30)]),
            row([], []),
        ],
    )
    r = Replayer(msgs, None, compare_levels=2); r.orderbook = rows
    stats = r.run(start=0)
    assert stats.rows_matched == stats.rows_compared == 5
    assert stats.execution_groups_matched == stats.execution_groups == 1
    assert len(r.book) == 0


def test_pre_file_orders_use_placeholders():
    # row 0 = book after message 0: includes 100 at 990 that no message created
    msgs, rows = frames(
        [
            [1.0, 1, 11, 50, 1000, -1],
            [2.0, 2, 777, 40, 990, 1],       # unknown id: partial cancel of a pre-file bid
            [3.0, 4, 888, 60, 990, 1],       # unknown id: a seller hits the pre-file bid
        ],
        [
            row([(1000, 50)], [(990, 100)]),
            row([(1000, 50)], [(990, 60)]),
            row([(1000, 50)], []),
        ],
    )
    stats = Replayer(msgs, rows, compare_levels=2).run()
    assert stats.rows_matched == stats.rows_compared == 2
    assert stats.execution_groups_direct == 1        # it hit an order the engine never saw
    assert stats.unknown_order_events == 0


def test_execution_sweeping_two_levels_is_one_group():
    msgs, rows = frames(
        [
            [1.0, 1, 1, 10, 1000, -1],
            [2.0, 1, 2, 10, 1001, -1],
            [3.0, 4, 1, 10, 1000, -1],
            [3.0, 4, 2, 5, 1001, -1],
        ],
        [
            row([(1000, 10)], []),
            row([(1000, 10), (1001, 10)], []),
            row([(1001, 10)], []),
            row([(1001, 5)], []),
        ],
    )
    r = Replayer(msgs, None, compare_levels=2)
    r.orderbook = rows
    stats = r.run(start=0)
    assert stats.execution_groups == 1 and stats.execution_groups_matched == 1
    # rows inside a group are not compared; only the state after the whole group
    assert stats.rows_compared == 3 and stats.rows_matched == 3


def test_priority_violation_is_detected():
    # LOBSTER says the *second* order at 1000 traded first: the engine disagrees
    msgs, rows = frames(
        [
            [1.0, 1, 1, 10, 1000, -1],
            [2.0, 1, 2, 10, 1000, -1],
            [3.0, 4, 2, 10, 1000, -1],
        ],
        [row([(1000, 10)], []), row([(1000, 20)], []), row([(1000, 10)], [])],
    )
    r = Replayer(msgs, None); r.orderbook = rows
    stats = r.run(start=0)
    assert stats.execution_groups_matched == 0
    assert stats.first_mismatches[0]["kind"] == "fills"
    assert stats.rows_matched == stats.rows_compared   # repaired: the book still matches


def test_halt_and_hidden_are_skipped():
    msgs, rows = frames(
        [[1.0, 1, 1, 10, 1000, -1], [2.0, 5, 0, 100, 1000, -1],
         [3.0, 7, 0, 0, -1, -1], [4.0, 7, 0, 0, 1, -1]],
        [row([(1000, 10)], [])] * 4,
    )
    r = Replayer(msgs, None); r.orderbook = rows
    stats = r.run(start=0)
    assert stats.skipped == {5: 1, 7: 2}
    assert stats.rows_matched == stats.rows_compared == 2   # halts not compared


def test_synthetic_day_matches(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    from make_synthetic import generate
    msgs, rows = generate(events=3000, levels=10, seed=3)
    (tmp_path / "m.csv").write_text("".join(",".join(map(str, m)) + "\n" for m in msgs))
    (tmp_path / "b.csv").write_text("".join(",".join(map(str, r)) + "\n" for r in rows))
    stats = Replayer(load_messages(tmp_path / "m.csv"), load_orderbook(tmp_path / "b.csv")).run()
    assert stats.match_rate == 1.0
    assert stats.execution_groups_matched == stats.execution_groups > 0
    assert stats.crossing_new_orders == 0


# --- level-N files: events outside the top N levels are not in the file ----
# Each test is a tiny level-1 file. Message 0 is a hidden execution (skipped),
# so row 0 is just the starting book.

HIDDEN = [0.5, 5, 0, 1, 990, 1]


def run_level1(messages, book_rows):
    msgs, rows = frames([HIDDEN] + messages, book_rows, levels=1)
    return Replayer(msgs, rows, compare_levels=1).run()


def r1(asks, bids):
    return row(asks, bids, levels=1)


def test_level_coming_into_view_is_synced():
    """Only the best ask is visible. When it trades away, the next ask
    appears with quantity no message ever mentioned."""
    stats = run_level1(
        [[2.0, 4, 77, 50, 1000, -1],          # execution of an order we never saw
         [3.0, 3, 88, 20, 1005, -1]],         # delete part of the newly visible level
        [r1([(1000, 50)], [(990, 10)]),
         r1([(1005, 70)], [(990, 10)]),
         r1([(1005, 50)], [(990, 10)])])
    assert stats.rows_matched == stats.rows_compared == 2
    assert stats.execution_groups_direct == 1 and stats.unknown_order_events == 0


def test_silent_cancel_out_of_view_then_unknown_delete():
    """Order 1 leaves the window and is cancelled silently; order 3 arrives
    silently at the same price and size. The totals agree when the price
    comes back, so only the later delete of order 3 reveals it."""
    stats = run_level1(
        [[2.0, 1, 1, 100, 990, 1],
         [3.0, 1, 2, 100, 995, 1],            # 990 drops out of view
         [4.0, 3, 2, 100, 995, 1],            # 990 back in view (order 1 gone, 3 there)
         [5.0, 3, 3, 100, 990, 1]],           # delete of an id the engine never saw
        [r1([(1000, 10)], []),
         r1([(1000, 10)], [(990, 100)]),
         r1([(1000, 10)], [(995, 100)]),
         r1([(1000, 10)], [(990, 100)]),
         r1([(1000, 10)], [])])
    assert stats.rows_matched == stats.rows_compared == 4
    assert stats.unknown_order_events == 0


def test_sync_took_from_the_wrong_order_and_a_delete_corrects_it():
    """Two orders out of view; the 1-share one is cancelled silently. The
    sync can't know which shrank, takes 1 from the older one, and the later
    full delete of that order makes up the difference."""
    stats = run_level1(
        [[2.0, 1, 1, 8, 1013, -1],
         [3.0, 1, 2, 1, 1013, -1],
         [4.0, 1, 3, 1, 1002, -1],            # 1013 out of view; order 2 cancelled silently
         [5.0, 3, 3, 1, 1002, -1],            # 1013 back in view with 8
         [6.0, 3, 1, 8, 1013, -1]],
        [r1([], [(990, 10)]),
         r1([(1013, 8)], [(990, 10)]),
         r1([(1013, 9)], [(990, 10)]),
         r1([(1002, 1)], [(990, 10)]),
         r1([(1013, 8)], [(990, 10)]),
         r1([], [(990, 10)])])
    assert stats.rows_matched == stats.rows_compared == 5


def test_delete_after_a_silent_partial_cancel():
    """Order 2 shrinks out of view. The sync removes the shrink from the
    older order 1 instead; deleting order 2 at its true size returns it."""
    stats = run_level1(
        [[2.0, 1, 1, 100, 1013, -1],
         [3.0, 1, 2, 400, 1013, -1],
         [4.0, 1, 3, 1, 1002, -1],            # out of view: order 2 shrinks to 300 silently
         [5.0, 3, 3, 1, 1002, -1],            # back in view: 400 in total
         [6.0, 3, 2, 300, 1013, -1],
         [7.0, 3, 1, 100, 1013, -1]],
        [r1([], [(990, 10)]),
         r1([(1013, 100)], [(990, 10)]),
         r1([(1013, 500)], [(990, 10)]),
         r1([(1002, 1)], [(990, 10)]),
         r1([(1013, 400)], [(990, 10)]),
         r1([(1013, 100)], [(990, 10)]),
         r1([], [(990, 10)])])
    assert stats.rows_matched == stats.rows_compared == 6


def test_compare_levels_never_exceeds_the_file():
    msgs, rows = frames([HIDDEN, [2.0, 1, 1, 5, 1001, -1]],
                        [r1([(1002, 3)], [(990, 10)]), r1([(1001, 5)], [(990, 10)])], levels=1)
    r = Replayer(msgs, rows, compare_levels=5)
    assert r.compare_levels == 1
    assert r.run().rows_matched == 1
