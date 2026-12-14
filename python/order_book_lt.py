# order_book_lt.py : order_book.py ile ayni algoritma, tek fark heap icerigi (ek deney)
#
# order_book.py heap'e (anahtar, seq_no, emir) demeti koyar ve karsilastirma
# C duzeyinde tamsayilarla yapilir. Burada heap'e emir nesnesinin kendisi konur
# ve her karsilastirmada Order.__lt__ (Python metot cagrisi) calisir.
# Calistirma: python main.py orders.csv --lt

import heapq


class OrderBook:
    def __init__(self, trade_class, buy_code):
        self._bids = []              # emir nesneleri, sira Order.__lt__ ile
        self._asks = []
        self._trade_count = 0
        self._total_volume = 0
        self._Trade = trade_class
        self._BUY = buy_code

    def add_order(self, incoming):
        trades = []
        is_buy = incoming.side == self._BUY
        opposite = self._asks if is_buy else self._bids

        while not incoming.is_filled() and opposite:
            best = opposite[0]

            if not incoming.can_match(best.price):
                break

            qty = min(incoming.quantity, best.quantity)
            price = best.price

            if is_buy:
                trades.append(self._Trade(incoming.id, best.id, price, qty))
            else:
                trades.append(self._Trade(best.id, incoming.id, price, qty))

            self._trade_count += 1
            self._total_volume += qty

            incoming.reduce_quantity(qty)
            best.reduce_quantity(qty)

            if best.is_filled():
                heapq.heappop(opposite)

        if not incoming.is_filled() and incoming.can_rest():
            heapq.heappush(self._bids if is_buy else self._asks, incoming)

        return trades

    def trade_count(self):
        return self._trade_count

    def total_volume(self):
        return self._total_volume

    def bid_count(self):
        return len(self._bids)

    def ask_count(self):
        return len(self._asks)
