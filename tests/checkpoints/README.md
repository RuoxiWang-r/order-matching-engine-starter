# Checkpoint tests

These tests check each phase through the public interface only, so they
pass for any correct design. They are the "done when" for each phase, not
a replacement for your own tests in `tests/`.

```bash
python3 -m pytest tests/checkpoints/test_phase1_order.py      # after phase 1
python3 -m pytest tests/checkpoints/test_phase2_order_book.py # after phase 2
python3 -m pytest tests/checkpoints/test_phase3_matching.py   # after phase 3
python3 -m pytest tests/checkpoints/test_phase4_replay.py     # after phase 4
python3 -m pytest tests/checkpoints/test_variants.py          # optional: variant rules
```

Until a phase is written, its tests fail with `NotImplementedError`: that's expected.
