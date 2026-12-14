# order_slots.py : order.py ile ayni siniflar, tek fark __slots__ (ek deney)
#
# __slots__ her nesnenin ayri bir __dict__ tasimasini engeller.
# Calistirma: python main.py orders.csv --slots

from abc import ABC, abstractmethod
from dataclasses import dataclass

BUY = "B"
SELL = "S"


class Order(ABC):
    __slots__ = ("_id", "_side", "_quantity", "_seq_no")

    def __init__(self, order_id, side, quantity, seq_no):
        self._id = order_id
        self._side = side
        self._quantity = quantity
        self._seq_no = seq_no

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

    def __lt__(self, other):         # yalnizca --lt deneyi
        if self.price != other.price:
            if self._side == BUY:
                return self.price > other.price
            return self.price < other.price
        return self._seq_no < other._seq_no


class LimitOrder(Order):
    __slots__ = ("_price",)

    def __init__(self, order_id, side, quantity, seq_no, price):
        super().__init__(order_id, side, quantity, seq_no)
        self._price = price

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
    __slots__ = ()

    def can_match(self, opposite_price):
        return True

    @property
    def price(self):
        return 0

    def can_rest(self):
        return False


@dataclass(slots=True)
class Trade:
    buyer_id: int
    seller_id: int
    price: int
    quantity: int
