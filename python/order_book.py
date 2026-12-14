# order_book.py : OrderBook ve eslestirme mantigi
#
# heapq min-heap kurar, bu yuzden heap'e (anahtar, seq_no, emir) demeti konur:
#   satis: anahtar = fiyat    (en dusuk fiyat onde)
#   alis : anahtar = -fiyat   (en yuksek fiyat onde)
# seq_no ikinci eleman oldugu icin karsilastirma emir nesnesine ulasmaz.

import heapq


class OrderBook:
    def __init__(self, trade_class, buy_code):
        self._bids = []              # (-fiyat, seq_no, emir)
        self._asks = []              # ( fiyat, seq_no, emir)
        self._trade_count = 0
        self._total_volume = 0
        self._Trade = trade_class
        self._BUY = buy_code

    def add_order(self, incoming):
        trades = []
        is_buy = incoming.side == self._BUY

        # gelen emrin yonune gore karsi heap'i sec
        opposite = self._asks if is_buy else self._bids

        while not incoming.is_filled() and opposite:
            best = opposite[0][2]            # en iyi emre bak, cikarma

            if not incoming.can_match(best.price):
                break

            qty = min(incoming.quantity, best.quantity)
            price = best.price               # islem defterdeki emrin fiyatindan olur

            if is_buy:
                trades.append(self._Trade(incoming.id, best.id, price, qty))
            else:
                trades.append(self._Trade(best.id, incoming.id, price, qty))

            self._trade_count += 1
            self._total_volume += qty

            incoming.reduce_quantity(qty)
            best.reduce_quantity(qty)        # anahtar degismedigi icin heap sirasi bozulmaz

            if best.is_filled():
                heapq.heappop(opposite)      # baska referans yoksa emir hemen silinir

        # limit emrin kalani kendi heap'ine girer, piyasa emrinin kalani iptal edilir
        if not incoming.is_filled() and incoming.can_rest():
            if is_buy:
                heapq.heappush(self._bids, (-incoming.price, incoming.seq_no, incoming))
            else:
                heapq.heappush(self._asks, (incoming.price, incoming.seq_no, incoming))

        return trades

    def trade_count(self):
        return self._trade_count

    def total_volume(self):
        return self._total_volume

    def bid_count(self):
        return len(self._bids)

    def ask_count(self):
        return len(self._asks)
