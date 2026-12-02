#include <cstddef>
#include <vector>
#include <map>
#include <unordered_map>
#include <memory>

using Id = size_t;
using Price = long;
using Quantity = int;

class Order {
public:
    enum OrderType {
        BUY,
        SELL
    };
    Order(Id orderId, Price level, bool isBuy, Quantity quantity)
        : orderId_{orderId},
          level_{level},
          orderType_{isBuy ? OrderType::BUY : OrderType::SELL},
          quantity_{quantity},
          initialQuantity_{quantity} {}

    Id Priority() const { return instance_; }
    Id OrderId() const { return orderId_; }
    Price Level() const { return level_; }
    OrderType orderType() const { return orderType_; }

    Quantity GetRemainingQuantity() const { return quantity_; }
    bool IsFilled() const { return GetRemainingQuantity() == 0; }

    void Fill(Quantity quantity) {
        if (quantity > GetRemainingQuantity()) {
            throw std::logic_error("Cannot fill for more than what exists.");
        }
        quantity_ -= quantity;
    }

private:
    Id       orderId_;
    Price    level_;
    OrderType     orderType_;
    Quantity quantity_;
    Quantity initialQuantity_;

    Id instance_{InstanceId++};
    static inline Id InstanceId = 0;
};

using Orders = std::vector<Order>;

// DO NOT MODIFY.
struct Trade {
    Id OrderIdA;
    Id OrderIdB; // Aggressor's OrderId
    Id AggressorOrderId;
    bool AggressorIsBuy;
    Price Level;
    Quantity Size;
};

using Trades = std::vector<Trade>;


class Orderbook {
public:
    using OrderType = Order::OrderType;
    // Implement AddOrder and CancelOrder.
    Trades AddOrder(const Order& order) {
        Order newOrder = order;
        orderLog_[order.OrderId()] = std::make_shared<Order>(newOrder);
        switch (order.orderType()){
            case (OrderType::BUY):
                return AddOrder(buyBook_, sellBook_, newOrder, std::greater<Price>());
            
            case (OrderType::SELL):
                return AddOrder(sellBook_, buyBook_, newOrder, std::less<Price>());
            default:
                throw;
        }
        
    }

    void CancelOrder(Id orderId) {
        auto orderIt = orderLog_.find(orderId);
        if (orderIt == orderLog_.end()) return;

        auto orderPtr = orderIt->second;
        Price price = orderPtr->Level();
        
        switch (orderPtr->orderType()){
            case (OrderType::BUY):
                CancelOrder(buyBook_, *orderPtr);
                break;
            
            case (OrderType::SELL):
                CancelOrder(sellBook_,*orderPtr);
                break;
            default:
                throw;
        }
        
    }


private:
    template <class SameBook, class OppoBook, class Cmp>
    Trades AddOrder(SameBook& sameBook, OppoBook& oppoBook, Order& order, Cmp compare){
        Trades trades;
        while (!oppoBook.empty() && compare(order.Level(), oppoBook.begin()->first) && order.GetRemainingQuantity() > 0){
            auto& oppoLevel = *(oppoBook.begin());
            while (order.GetRemainingQuantity() > 0 && !oppoLevel.second.empty()){
                auto& topOppoOrder = *(oppoLevel.second.begin());
                auto fillQ = std::min(order.GetRemainingQuantity(), topOppoOrder.GetRemainingQuantity());
                order.Fill(fillQ);
                topOppoOrder.Fill(fillQ);
                trades.push_back({
                    topOppoOrder.OrderId(),
                    order.OrderId(),
                    order.OrderId(),
                    order.orderType() == OrderType::BUY,
                    oppoLevel.first,
                    fillQ
                });
                if (topOppoOrder.IsFilled()){
                    oppoLevel.second.erase(oppoLevel.second.begin());
                }
            }
            if (oppoLevel.second.empty()){
                oppoBook.erase(oppoBook.begin());
            }
        }
        
        // if order left, add to samebook
        if (order.GetRemainingQuantity() > 0) {
            sameBook[order.Level()].push_back(order);
        }

        return trades;
    }

    template <typename SameBook>
    void CancelOrder(SameBook& book, const Order& order){
        auto it = book.find(order.Level());
        if (it != book.end()){
            auto& orders = it->second;
            orders.erase(std::remove_if(orders.begin(), orders.end(), [&order](const Order& o){return o.OrderId() == order.OrderId();}), orders.end());
            if (orders.empty()){
                book.erase(it);
            }
        }
    }


    std::map<Price, Orders, std::greater<Price> > buyBook_;  // front is the biggest buy;
    std::map<Price, Orders, std::less<Price>> sellBook_; // front is the smallest price;
    std::unordered_map<Id, std::shared_ptr<Order>> orderLog_;
};

// WRITE SOME TEST
int main(){
    Orderbook ob;
    auto trades = ob.AddOrder(Order(1, 100, true, 10));
    for (const auto& trade : trades){
        std::cout << "Trade: " << trade.OrderIdA << " " << trade.OrderIdB << " " << trade.AggressorOrderId << " " << trade.AggressorIsBuy << " " << trade.Level << " " << trade.Size << std::endl;
    }
    ob.AddOrder(Order(2, 101, true, 10));
    ob.AddOrder(Order(3, 99, false, 5));
    ob.AddOrder(Order(4, 99, false, 10));
    ob.CancelOrder(2);
}