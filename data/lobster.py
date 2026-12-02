"""Phase 4 — loading LOBSTER files.

Message file (no header), one row per event:
    time, event_type, order_id, size, price, direction
Order-book file (no header), one row per message = the book *after* it:
    ask_px1, ask_sz1, bid_px1, bid_sz1, ask_px2, ...   (N levels x 4 columns)
Empty levels hold dummy prices (asks 9999999999, bids -9999999999), size 0.

Format reference: https://php.lobsterdata.com/info/DataStructure.php
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

MESSAGE_COLUMNS = ["time", "event_type", "order_id", "size", "price", "direction"]

NEW, PARTIAL_CANCEL, DELETE, EXECUTE_VISIBLE, EXECUTE_HIDDEN, CROSS, HALT = range(1, 8)

DUMMY_ASK = 9_999_999_999
DUMMY_BID = -9_999_999_999


def load_messages(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, header=None)
    df = df.iloc[:, :6]               # some files carry extra empty columns
    df.columns = MESSAGE_COLUMNS
    return df.astype({"time": "float64", "event_type": "int8", "order_id": "int64",
                      "size": "int64", "price": "int64", "direction": "int8"})


def load_orderbook(path: str | Path) -> np.ndarray:
    """Returns an int64 array of shape (rows, levels, 4): ask_px, ask_sz, bid_px, bid_sz."""
    arr = pd.read_csv(path, header=None).to_numpy(dtype=np.int64)
    if arr.shape[1] % 4:
        raise ValueError(f"{path}: {arr.shape[1]} columns is not a multiple of 4")
    return arr.reshape(arr.shape[0], -1, 4)


def row_to_depth(row: np.ndarray, n: int) -> dict[str, list[tuple[int, int]]]:
    """One order-book row as the same shape OrderBook.depth(n) returns, dummies dropped."""
    asks, bids = [], []
    for ask_px, ask_sz, bid_px, bid_sz in row[:n]:
        if ask_px != DUMMY_ASK and ask_sz > 0:
            asks.append((int(ask_px), int(ask_sz)))
        if bid_px != DUMMY_BID and bid_sz > 0:
            bids.append((int(bid_px), int(bid_sz)))
    return {"bids": bids, "asks": asks}
