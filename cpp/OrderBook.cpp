//OrderBook.cpp : Eslestirme mantigi

#include "OrderBook.h"
#include <algorithm>
#include <utility>

using namespace std;

OrderBook::OrderBook()
    : bids(PriceTimeComparator(true)),
      asks(PriceTimeComparator(false)),
      tradeCount(0), totalVolume(0) {}

vector<Trade> OrderBook::addOrder(unique_ptr<Order> incoming)
{
    vector<Trade> trades;
    bool isBuy = (incoming->getSide() == Side::BUY);

    // gelen emrin yonune gore karsi kuyrugu sec
    OrderQueue &opposite = isBuy ? asks : bids;

    while (!incoming->isFilled() && !opposite.empty())
    {
        Order *best = opposite.top().get();      // en iyi karsi emre bak, cikarma

        if (!incoming->canMatch(best->getPrice()))
            break;

        int qty = min(incoming->getQuantity(), best->getQuantity());
        int price = best->getPrice();            // islem defterdeki emrin fiyatindan olur

        Trade t;
        t.buyerId  = isBuy ? incoming->getId() : best->getId();
        t.sellerId = isBuy ? best->getId() : incoming->getId();
        t.price    = price;
        t.quantity = qty;
        trades.push_back(t);

        tradeCount++;
        totalVolume += qty;

        incoming->reduceQuantity(qty);
        best->reduceQuantity(qty);               // fiyat ve seqNo ayni, kuyruk sirasi bozulmaz

        if (best->isFilled())
            opposite.pop();                      // dolan emir kuyruktan cikar ve silinir
    }

    // limit emrin kalani kendi kuyruguna girer, piyasa emrinin kalani iptal edilir
    if (!incoming->isFilled() && incoming->canRest())
    {
        OrderQueue &own = isBuy ? bids : asks;
        own.push(move(incoming));
    }

    return trades;
}
