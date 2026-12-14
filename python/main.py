# main.py : CSV okuma, zaman olcumu, ozet ciktisi
#
# Kullanim:
#   python main.py orders.csv                 -> tek satir ozet (C++ ile ayni bicim)
#   python main.py orders.csv -v              -> once tum islemler, sonra ozet (dogruluk testi)
#   python main.py orders.csv --slots         -> ek deney: __slots__'lu siniflar
#   python main.py orders.csv --gc-off        -> ek deney: dongu boyunca gc.disable()
#   python main.py orders.csv --lt            -> ek deney: heap'te tuple yerine __lt__'li nesne
#   python main.py orders.csv --tracemalloc   -> yalnizca bellek (bu modda sure olculmez)

import csv
import gc
import sys
import time
import tracemalloc

from order_book import OrderBook


def read_orders(path, module):
    # CSV bicimi: id,side,type,price,quantity (ilk satir baslik)
    orders = []
    with open(path, newline="") as file:
        reader = csv.reader(file)
        next(reader)                       # baslik satirini atla
        seq_no = 0
        for row in reader:
            if not row:
                continue
            order_id = int(row[0])
            side = module.BUY if row[1] == "B" else module.SELL
            price = int(row[3])
            quantity = int(row[4])
            seq_no += 1                    # seq_no = dosyadaki satir sirasi
            if row[2] == "L":
                orders.append(module.LimitOrder(order_id, side, quantity, seq_no, price))
            else:
                orders.append(module.MarketOrder(order_id, side, quantity, seq_no))
    return orders


def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py orders.csv [-v] [--slots] [--gc-off] [--lt] [--tracemalloc]")
        return 1

    path = sys.argv[1]
    options = sys.argv[2:]
    verbose = "-v" in options
    gc_off = "--gc-off" in options
    trace = "--tracemalloc" in options

    if "--slots" in options:
        import order_slots as module
    else:
        import order as module

    if "--lt" in options:
        from order_book_lt import OrderBook as BookClass
    else:
        BookClass = OrderBook

    if trace:
        tracemalloc.start()

    # 1) Once tum dosyayi oku (eslestirme suresine katilmaz, ayri raporlanir)
    read_start = time.perf_counter()
    orders = read_orders(path, module)
    read_ms = (time.perf_counter() - read_start) * 1000.0
    N = len(orders)

    book = BookClass(module.Trade, module.BUY)
    all_trades = []                        # yalnizca -v modunda doldurulur

    if gc_off:
        gc.disable()

    # 2) Yalnizca eslestirme dongusunu olc (dongude print yok)
    start = time.perf_counter()

    for i in range(N):
        incoming = orders[i]
        orders[i] = None                   # sahipligi deftere devret (C++ move karsiligi)
        result = book.add_order(incoming)
        if verbose:
            all_trades.extend(result)
    incoming = None                        # son emre kalan referansi da birak

    time_ms = (time.perf_counter() - start) * 1000.0

    if gc_off:
        gc.enable()

    # 3) Cikti C++ ile ayni bicimde yazilir
    if verbose:
        for t in all_trades:
            print(f"TRADE buyer={t.buyer_id} seller={t.seller_id} "
                  f"price={t.price} quantity={t.quantity}")

    line = (f"N={N} time_ms={time_ms:.1f} trades={book.trade_count()} "
            f"volume={book.total_volume()} remaining_bids={book.bid_count()} "
            f"remaining_asks={book.ask_count()} read_ms={read_ms:.1f}")

    if trace:
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        line += f" tracemalloc_peak_mb={peak / (1024 * 1024):.1f}"

    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
