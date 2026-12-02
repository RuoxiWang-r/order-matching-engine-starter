// Write your solution here
// C++23 using GCC 14.2
// Debug with std::cerr or std::clog.
// All headers are already included for you in the test environment.
// !!! IMPORTANT !!!
// 99% of headers are pre-compiled for you server-side. 
// If your submission fails to compile due to a missing header, add it to your submission.

// Problem: see practice/README.md, exercise 1 (price-size priority).

using Price = long;
using Quantity = int;
using OrderId = size_t;

struct Order {
    OrderId Id;
    bool IsBuy;
    Quantity Size;
    Price Cost;
    Quantity Filled;
    Quantity GetRemainingQuantity() const { return Size - Filled; }
    bool IsFilled() const { return Filled == Size; }
};

struct Trade {
    OrderId AggressorId;
    OrderId PassiveId;
    bool IsAggressorBuy;
    Quantity Size;
    Price Cost;
};

using Trades = std::vector<Trade>;

class Orderbook {
private:
    struct CmpMin{
        bool operator()(const Order& a, const Order& b){
            if (a.Cost == b.Cost) {
                return a.GetRemainingQuantity() < b.GetRemainingQuantity();
            }
            return a.Price > b.Price;
        }

    };
    priority_queue<Order, vector<Order>, CmpMin> sellLog;
    Trades t;
public:
    Trades AddOrder(const Order& order) {
        if (!order.IsBuy()) {
            sellLog.push(order);
            return t;
        }
        vector<Order> temp;
        while (!sellLog.empty() && order.GetRemainingQuantity() > 0) {
            auto top = sellLog.top();
            if (top.Cost > order.Cost) {
                temp.push_back(top);
                sellLog.pop();
            }
            else {
                sellLog.pop();
                Quantity tradeSize = min(order.GetRemainingQuantity(), top.GetRemainingQuantity());
                t.push_back(Trade{ .AggressorId=order.Id, .PassiveId=top.Id, .IsAggressorBuy=true, .Size=tradeSize, .Cost=top.Cost });
                if (tradeSize < top.GetRemainingQuantity()) {
                    top.Filled += tradeSize;
                    temp.push_back(top);
                }
            }
                
        }
        for (const auto& o : temp) {
            sellLog.push(o);
        }
        return t;
    }
};

