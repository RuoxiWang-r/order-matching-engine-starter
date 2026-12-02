// Optional phase after the five: the order book in C++.
//
// Build and test (from the repo root):
//   g++ -std=c++20 -O2 -Wall cpp/test_orderbook.cpp -o cpp/test_orderbook && ./cpp/test_orderbook
//
// Goal: the same book as your Python one, using the standard library, with
// the priority rule as a template parameter:
//   OrderBook<FifoLevel>   price-time priority
//   OrderBook<SizeLevel>   price-size priority (larger remaining size first, then arrival)
//
// Design questions to answer first (docs/KNOWLEDGE.md, phase 2):
//   - Price levels in order: std::map with a comparator, so begin() is always the best price.
//     Which comparator for bids, which for asks?
//   - The queue at one price: why std::list rather than std::vector or std::deque?
//   - Cancel by id in O(1): what does the id map store? (Hint: list iterators
//     stay valid when other elements are erased.)
//   - Size priority: std::priority_queue can't remove or re-rank an element.
//     What can? (Hint: std::set and extract.)
//   - Crossing: a buy at 100 must trade with a sell at 100. Which comparison?
//
// Suggested Level interface (both FifoLevel and SizeLevel):
//   using Handle = ...;                  locates one order inside the level
//   Handle add(const Order&, std::uint64_t arrival);
//   Handle top();                        the order that trades next
//   const Order& get(Handle) const;
//   Handle reduce(Handle, Quantity by);  after a partial fill; may return a new handle
//   void erase(Handle);
//   bool empty() const;  Quantity total() const;
#pragma once

#include <algorithm>
#include <cstdint>
#include <functional>
#include <list>
#include <map>
#include <optional>
#include <set>
#include <stdexcept>
#include <unordered_map>
#include <vector>

namespace ome {

using Price = std::int64_t;      // integer ticks (LOBSTER: dollars x 10,000)
using Quantity = std::int64_t;
using OrderId = std::uint64_t;

enum class Side { Buy, Sell };

struct Order {
    OrderId id;
    Side side;
    Price price;
    Quantity qty;                // quantity still open
};

struct Trade {
    OrderId aggressor;
    OrderId passive;
    Side aggressor_side;
    Price price;                 // always the resting order's price
    Quantity qty;
    bool operator==(const Trade&) const = default;
};
using Trades = std::vector<Trade>;

class FifoLevel {
    // TODO: price-time priority at one price
};

class SizeLevel {
    // TODO: price-size priority at one price
};

template <class Level>
class OrderBook {
public:
    // Match an incoming limit order (price) or market order (std::nullopt).
    // Any limit remainder rests. Throws std::invalid_argument for qty <= 0
    // or a duplicate id.
    Trades add(OrderId id, Side side, std::optional<Price> price, Quantity qty) {
        (void)id; (void)side; (void)price; (void)qty;
        throw std::logic_error("TODO: OrderBook::add");
    }

    // Remove a resting order. Returns false for an unknown id; the book is unchanged.
    bool cancel(OrderId id) {
        (void)id;
        throw std::logic_error("TODO: OrderBook::cancel");
    }

    std::optional<Price> best_bid() const { throw std::logic_error("TODO: best_bid"); }
    std::optional<Price> best_ask() const { throw std::logic_error("TODO: best_ask"); }

    // Top n levels as (price, total quantity), best first.
    std::vector<std::pair<Price, Quantity>> depth(Side side, std::size_t n) const {
        (void)side; (void)n;
        throw std::logic_error("TODO: depth");
    }

    std::size_t size() const { throw std::logic_error("TODO: size"); }   // resting orders

private:
    // TODO: two maps of price levels, an id index, an arrival counter.
};

}  // namespace ome
