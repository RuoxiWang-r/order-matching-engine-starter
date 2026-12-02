// Acceptance tests for cpp/orderbook.hpp. No framework needed: a failed CHECK prints
// the line and the run exits non-zero.   g++ -std=c++20 -O2 -Wall cpp/test_orderbook.cpp -o cpp/test_orderbook && ./cpp/test_orderbook
#include <iostream>

#include "orderbook.hpp"

using namespace ome;

static int failures = 0;
#define CHECK(cond)                                                              \
    do {                                                                         \
        if (!(cond)) { std::cerr << "FAIL line " << __LINE__ << ": " #cond "\n"; \
                       ++failures; }                                             \
    } while (0)

using Fifo = OrderBook<FifoLevel>;
using BySize = OrderBook<SizeLevel>;
constexpr auto MKT = std::nullopt;

void equal_prices_cross() {
    // The classic bug: a strict > or < comparison means a buy at 100 never
    // meets a sell at 100. Crossing needs >= and <=.
    Fifo ob;
    ob.add(1, Side::Sell, 100, 5);
    auto t = ob.add(2, Side::Buy, 100, 5);
    CHECK(t.size() == 1 && t[0].qty == 5 && t[0].price == 100);
    CHECK(ob.size() == 0 && !ob.best_ask());
}

void worked_example_walks_levels() {
    Fifo ob;
    ob.add(1, Side::Sell, 100'200, 50);    // $10.02
    ob.add(2, Side::Sell, 100'300, 30);    // $10.03
    auto t = ob.add(10, Side::Buy, MKT, 60);
    CHECK((t == Trades{{10, 1, Side::Buy, 100'200, 50}, {10, 2, Side::Buy, 100'300, 10}}));
    CHECK((ob.depth(Side::Sell, 5) == std::vector<std::pair<Price, Quantity>>{{100'300, 20}}));
}

void fifo_time_priority_and_partial_keeps_place() {
    Fifo ob;
    ob.add(1, Side::Buy, 99, 30);
    ob.add(2, Side::Buy, 99, 30);
    auto t = ob.add(3, Side::Sell, 99, 40);
    CHECK(t.size() == 2 && t[0].passive == 1 && t[1].passive == 2 && t[1].qty == 10);
    t = ob.add(4, Side::Sell, 99, 5);       // order 2 (20 left) is still first
    CHECK(t.size() == 1 && t[0].passive == 2);
}

void cancel_from_the_middle_is_exact() {
    Fifo ob;
    ob.add(1, Side::Sell, 101, 10);
    ob.add(2, Side::Sell, 101, 10);
    ob.add(3, Side::Sell, 101, 10);
    CHECK(ob.cancel(2));
    CHECK(!ob.cancel(2));                   // second cancel: unknown id, no change
    CHECK(!ob.cancel(999));
    auto t = ob.add(4, Side::Buy, 101, 20);
    CHECK(t.size() == 2 && t[0].passive == 1 && t[1].passive == 3);
    CHECK(ob.size() == 0);
}

void market_order_never_rests() {
    Fifo ob;
    ob.add(1, Side::Sell, 100, 5);
    auto t = ob.add(2, Side::Buy, MKT, 50);
    CHECK(t.size() == 1 && ob.size() == 0 && !ob.best_bid());
}

void size_priority_practice_example() {
    // Rest an ask of 10 @ 300; a buy of 6 @ 300 trades once, leaving 4.
    BySize ob;
    ob.add(110, Side::Sell, 300, 10);
    auto t = ob.add(111, Side::Buy, 300, 6);
    CHECK((t == Trades{{111, 110, Side::Buy, 300, 6}}));
    CHECK((ob.depth(Side::Sell, 1) == std::vector<std::pair<Price, Quantity>>{{300, 4}}));
}

void size_priority_order() {
    BySize ob;
    ob.add(1, Side::Buy, 10, 5);            // A arrives first
    ob.add(2, Side::Buy, 10, 9);            // B is bigger
    ob.add(3, Side::Buy, 10, 5);            // same size as A, later
    auto t = ob.add(4, Side::Sell, 10, 4);
    CHECK(t.size() == 1 && t[0].passive == 2);           // B first: 5 left
    t = ob.add(5, Side::Sell, 10, 1);
    CHECK(t.size() == 1 && t[0].passive == 1);           // 5,5,5: arrival breaks the tie
    t = ob.add(6, Side::Sell, 10, 1);
    CHECK(t.size() == 1 && t[0].passive == 2);           // A is now 4: B (5) and C (5) lead, B earlier
}

void size_priority_price_still_first_and_cancel() {
    BySize ob;
    ob.add(1, Side::Sell, 101, 100);
    ob.add(2, Side::Sell, 100, 1);
    ob.add(3, Side::Sell, 100, 7);
    CHECK(ob.cancel(3));
    auto t = ob.add(4, Side::Buy, 101, 1);
    CHECK(t.size() == 1 && t[0].passive == 2 && t[0].price == 100);
}

template <class F>
void run(const char* name, F test) {
    try { test(); }
    catch (const std::exception& e) { std::cerr << "FAIL " << name << ": " << e.what() << "\n"; ++failures; }
}

int main() {
    run("equal_prices_cross", equal_prices_cross);
    run("worked_example_walks_levels", worked_example_walks_levels);
    run("fifo_time_priority_and_partial_keeps_place", fifo_time_priority_and_partial_keeps_place);
    run("cancel_from_the_middle_is_exact", cancel_from_the_middle_is_exact);
    run("market_order_never_rests", market_order_never_rests);
    run("size_priority_practice_example", size_priority_practice_example);
    run("size_priority_order", size_priority_order);
    run("size_priority_price_still_first_and_cancel", size_priority_price_still_first_and_cancel);
    if (failures) { std::cerr << failures << " check(s) failed\n"; return 1; }
    std::cout << "all C++ tests passed\n";
}
