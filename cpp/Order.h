//Order.h : Soyut emir sinifi (abstract base class)

/*
                 Order  (soyut)
                   |
          -------------------
          |                 |
      LimitOrder        MarketOrder
*/

#ifndef ORDER_H
#define ORDER_H

enum class Side { BUY, SELL };

class Order {
private:
    int id;
    Side side;
    int quantity;        // kalan miktar, kismi dolumda azalir
    long seqNo;          // dosyadaki satir sirasi (zaman onceligi)

public:
    Order(int i, Side s, int q, long n)
        : id(i), side(s), quantity(q), seqNo(n) {}

    // Nesneler unique_ptr<Order> ile silinecegi icin yikici sanal olmali
    virtual ~Order() {}

    // Saf sanal fonksiyonlar: alt sinif yazmazsa derleme hatasi verir
    virtual bool canMatch(int oppositePrice) const = 0;
    virtual int getPrice() const = 0;
    virtual bool canRest() const = 0;     // kalan miktar defterde beklesin mi

    int getId() const { return id; }
    Side getSide() const { return side; }
    int getQuantity() const { return quantity; }
    long getSeqNo() const { return seqNo; }

    void reduceQuantity(int q) { quantity -= q; }
    bool isFilled() const { return quantity == 0; }

}; // class Order

#endif
