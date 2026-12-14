# order_generator.py : Sabit tohumla N emirlik ortak CSV dosyasi uretir
#
# Kullanim:  python order_generator.py N seed output.csv
# Ornek   :  python order_generator.py 100000 42 ../benchmark/inputs/orders_100000.csv
#
# Dagilim: %50 alis (B) / %50 satis (S), %90 limit (L) / %10 piyasa (M),
#          fiyat 9500-10500 kurus (tamsayi), miktar 1-100.
# Iki program da ayni dosyayi okur, cunku iki dilin rastgele sayi
# uretecleri ayni tohumla farkli sayilar uretir.

import random
import sys


def main():
    if len(sys.argv) != 4:
        print("Usage: python order_generator.py N seed output.csv")
        return 1

    n = int(sys.argv[1])
    seed = int(sys.argv[2])
    output = sys.argv[3]

    rng = random.Random(seed)
    with open(output, "w", newline="") as f:
        f.write("id,side,type,price,quantity\n")
        for i in range(1, n + 1):
            side = "B" if rng.random() < 0.5 else "S"
            if rng.random() < 0.9:
                order_type = "L"
                price = rng.randint(9500, 10500)
            else:
                order_type = "M"
                price = 0                  # piyasa emrinde fiyat 0
            quantity = rng.randint(1, 100)
            f.write(f"{i},{side},{order_type},{price},{quantity}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
