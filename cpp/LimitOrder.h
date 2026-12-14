//LimitOrder.h : Fiyati olan emir

#ifndef LIMITORDER_H
#define LIMITORDER_H

#include "Order.h"

class LimitOrder : public Order {
private:
    int price;           // kurus cinsinden tamsayi

public:
    LimitOrder(int i, Side s, int q, long n, int p)
        : Order(i, s, q, n), price(p) {}

    bool canMatch(int oppositePrice) const override {
        if (getSide() == Side::BUY)
            return oppositePrice <= price;   // alici: karsi fiyat bizimkine esit ya da dusuk
        else
            return oppositePrice >= price;   // satici: karsi fiyat bizimkine esit ya da yuksek
    }

    int getPrice() const override { return price; }

    bool canRest() const override { return true; }

}; // class LimitOrder

#endif
