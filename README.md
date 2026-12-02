# Order matching engine: project starter

Build the core of a stock exchange in Python: a limit order book and a
price-time-priority matching engine. Replay a real NASDAQ trading day
through it, check it against the exchange's own book, then measure and
speed it up. No finance background needed.

**Start here:** open [`docs/index.html`](docs/index.html) in a browser
(the overview, the five phases and a repo guide), then work through
[`docs/GUIDE.md`](docs/GUIDE.md).

## Make it your own repo

You received this folder as the starting point. Your work goes in a repo
on your own GitHub account, so the history and the result are yours.

1. On GitHub, create a new **empty** repository on your account called `order-matching-engine` (no README, no .gitignore, no licence). It can stay private while you build; make it public when it's ready for your CV.
2. Turn this folder into that repo (run from the folder that holds this README):
   ```bash
   git init
   git add .
   git commit -m "Start from the project starter"
   git branch -M main
   git remote add origin https://github.com/<your-username>/order-matching-engine.git
   git push -u origin main
   ```
3. Set up Python (3.10 or newer):
   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   python3 -m pip install -r requirements.txt
   ```

## What's provided and what you write

| Path | Status |
| --- | --- |
| `docs/` | Provided: the web guide (`index.html`), `GUIDE.md`, `KNOWLEDGE.md` (go deeper), `WORKFLOW.md`, and a `DESIGN.md` template you fill in |
| `engine/order.py`, `order_book.py`, `matching_engine.py` | **You write these** (phases 1–3). Each file describes the interface the tests expect |
| `engine/alternatives.py` | **You write** at least one alternative book structure (phase 2), for the comparison script |
| `engine/rules.py` | Optional: **you create it** for the variant rules (phase 3 exercise) |
| `data/lobster.py` | Provided: loads LOBSTER message and order-book files |
| `data/replay.py` | Loop and checking provided; **you write** the event mapping (marked TODO, phase 4) |
| `scripts/` | Provided: `make_synthetic.py` (a LOBSTER-format test day), `validate.py`, `benchmark.py`, `compare_structures.py`, `demo.py` |
| `tests/` | **Your tests**, one file per phase, each with a list of cases to cover |
| `tests/checkpoints/` | Provided: the "done when" tests for each phase. They use the public interface only |
| `cpp/` | Optional: the C++ version. The interface, design questions and tests are provided; you write the book |
| `practice/` | Code review: three buggy C++ order books, with folded answers |
| `results/` | Your benchmark tables, profile and charts (phase 5) |

## Checking your progress

```bash
python3 -m pytest tests/checkpoints/test_phase1_order.py   # after phase 1 (likewise phase2..4)
python3 -m pytest tests/                                   # your own tests
python3 scripts/make_synthetic.py --events 30000           # a test day, before you have real data
python3 scripts/validate.py data/synthetic/*message_10.csv data/synthetic/*orderbook_10.csv
```

For real data, download a free LOBSTER sample (no subscription needed;
for example AMZN on 21 June 2012 at level 1 and level 5) from
[LOBSTER](https://lobsterdata.com/info/DataSamples.php) and unzip it into
`data/lobster/`. Start with level 1 (smaller) and use level 5 for your main
result: a level-N file only contains events inside the top N price levels
(see `docs/GUIDE.md`, phase 4). Market data stays out of git (see `.gitignore`).

When the project is finished, replace this README with your own: what it
is, how to run it, your results table with the machine it ran on, and a
diagram. The guide's last section covers the CV write-up.

@helena
