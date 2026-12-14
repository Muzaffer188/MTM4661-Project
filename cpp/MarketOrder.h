//MarketOrder.h : Fiyati olmayan, her zaman eslesebilen emir

#ifndef MARKETORDER_H
#define MARKETORDER_H

#include "Order.h"

class MarketOrder : public Order {
public:
    MarketOrder(int i, Side s, int q, long n)
        : Order(i, s, q, n) {}

    bool canMatch(int /*oppositePrice*/) const override { return true; }

    // Piyasa emri deftere girmedigi icin bu deger hicbir yerde kullanilmaz
    int getPrice() const override { return 0; }

    bool canRest() const override { return false; }   // kalan miktar iptal edilir

}; // class MarketOrder

#endif
