#include <vector>
#include <queue>
#include <map>
#include <memory>

using Price = long;
using Quantity = int;
using OrderId = size_t;

struct Order {
    OrderId Id;
    bool IsBuy;
    Quantity Size;
    Price Cost;
    Quantity Filled;
    
    Order(OrderId id, bool isBuy, Quantity size, Price cost)
        : Id(id), IsBuy(isBuy), Size(size), Cost(cost), Filled(0) {}
    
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
    struct CmpMax {
        bool operator()(const Order& a, const Order& b) {
            return a.GetRemainingQuantity() < b.GetRemainingQuantity();
        }
    };
    std::map<Price, std::priority_queue<Order, std::vector<Order>, CmpMax>, std::greater<Price> > buyLog;  // maxHeap buy
    std::map<Price, std::priority_queue<Order, std::vector<Order>, CmpMax>, std::less<Price>> sellLog; // minHeap sell

    template<typename OtherLog, typename SameLog, typename Cmp>
    Trades matchOrder(Order order, OtherLog& otherLog, SameLog& sameLog, Cmp cmp) {
        Trades trades;
        while (!otherLog.empty() && cmp(order.Cost, otherLog.begin()->first) && order.GetRemainingQuantity() > 0){
            auto& otherPriceOrders = otherLog.begin()->second;

            while (order.GetRemainingQuantity() > 0 && !otherPriceOrders.empty()){
                auto matchOrder = otherPriceOrders.top();  otherPriceOrders.pop();
                Quantity toFill = std::min(order.GetRemainingQuantity(), matchOrder.GetRemainingQuantity());
                order.Filled += toFill;
                matchOrder.Filled += toFill;
                trades.push_back({order.Id, matchOrder.Id, order.IsBuy, toFill, matchOrder.Cost});
                if (!matchOrder.IsFilled()){
                    otherPriceOrders.push(matchOrder);
                }
            }
            if (otherPriceOrders.empty()){
                otherLog.erase(otherLog.begin()->first);
            }
        }
        if (order.GetRemainingQuantity() > 0){
            sameLog[order.Cost].push(order);
        }
        return trades;
    }
    public:
    Trades AddOrder(const Order& order) {
        // Implement
        Trades trades;
        if (order.IsBuy){
            trades = matchOrder(order, sellLog, buyLog, std::greater<Price>());
        }
        else {
            trades = matchOrder(order, buyLog, sellLog, std::less<Price>());
        }
        return trades;

    }
};

int main() {
    Orderbook ob;

    // Rest an ask that will be partially consumed
    ob.AddOrder(Order(110, false, 10, 300));

    // Buy 6 -> should trade once, leaving 4 resting
    Trades t1 = ob.AddOrder(Order(111, true, 6, 300));
}


