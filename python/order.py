# order.py : Order (soyut), LimitOrder, MarketOrder, Trade
#
#                  Order  (soyut)
#                    |
#           -------------------
#           |                 |
#       LimitOrder        MarketOrder

from abc import ABC, abstractmethod
from dataclasses import dataclass

BUY = "B"
SELL = "S"


class Order(ABC):
    def __init__(self, order_id, side, quantity, seq_no):
        self._id = order_id
        self._side = side
        self._quantity = quantity    # kalan miktar
        self._seq_no = seq_no        # dosyadaki satir sirasi (zaman onceligi)

    # Soyut metotlar: alt sinif yazmazsa nesne olusturulamaz (TypeError)
    @abstractmethod
    def can_match(self, opposite_price):
        ...

    @property
    @abstractmethod
    def price(self):
        ...

    @abstractmethod
    def can_rest(self):
        ...

    @property
    def id(self):
        return self._id

    @property
    def side(self):
        return self._side

    @property
    def quantity(self):
        return self._quantity

    @property
    def seq_no(self):
        return self._seq_no

    def reduce_quantity(self, q):
        self._quantity -= q

    def is_filled(self):
        return self._quantity == 0

    # Yalnizca --lt deneyinde kullanilir (order_book_lt.py); ana surumde heap'e tuple konur
    def __lt__(self, other):
        if self.price != other.price:
            if self._side == BUY:
                return self.price > other.price     # alis: yuksek fiyat once
            return self.price < other.price         # satis: dusuk fiyat once
        return self._seq_no < other._seq_no


class LimitOrder(Order):
    def __init__(self, order_id, side, quantity, seq_no, price):
        super().__init__(order_id, side, quantity, seq_no)
        self._price = price          # kurus cinsinden tamsayi

    def can_match(self, opposite_price):
        if self._side == BUY:
            return opposite_price <= self._price
        return opposite_price >= self._price

    @property
    def price(self):
        return self._price

    def can_rest(self):
        return True


class MarketOrder(Order):
    def can_match(self, opposite_price):
        return True

    @property
    def price(self):
        return 0                     # defterde beklemedigi icin kullanilmaz

    def can_rest(self):
        return False


@dataclass
class Trade:
    buyer_id: int
    seller_id: int
    price: int
    quantity: int
