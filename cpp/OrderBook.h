//OrderBook.h : Alis ve satis kuyruklarini tutan emir defteri (order book)

#ifndef ORDERBOOK_H
#define ORDERBOOK_H

#include <queue>
#include <vector>
#include <memory>
#include "Order.h"
#include "Trade.h"

// priority_queue karsilastiricisi "a, b'den kucuk mu?" sorusunu yanitlar,
// en buyuk eleman top()'ta durur. Alis ve satis icin ayni sinifin iki nesnesi kullanilir.
class PriceTimeComparator {
private:
    bool buySide;

public:
    PriceTimeComparator(bool buy = true) : buySide(buy) {}

    bool operator()(const std::unique_ptr<Order>& a,
                    const std::unique_ptr<Order>& b) const {
        if (a->getPrice() != b->getPrice()) {
            if (buySide)
                return a->getPrice() < b->getPrice();   // alis: yuksek fiyat uste
            else
                return a->getPrice() > b->getPrice();   // satis: dusuk fiyat uste
        }
        return a->getSeqNo() > b->getSeqNo();           // fiyat esitse kucuk seqNo uste
    }

}; // class PriceTimeComparator

// Polimorfik nesneler unique_ptr ile tutulur (deger olarak tutulursa dilimlenir)
typedef std::priority_queue<std::unique_ptr<Order>,
                            std::vector<std::unique_ptr<Order>>,
                            PriceTimeComparator> OrderQueue;

class OrderBook {
private:
    OrderQueue bids;
    OrderQueue asks;
    long tradeCount;
    long long totalVolume;

public:
    OrderBook();

    // Gelen emrin sahipligi deftere devredilir (move)
    std::vector<Trade> addOrder(std::unique_ptr<Order> incoming);

    long getTradeCount() const { return tradeCount; }
    long long getTotalVolume() const { return totalVolume; }
    long getBidCount() const { return (long)bids.size(); }
    long getAskCount() const { return (long)asks.size(); }

}; // class OrderBook

#endif
