# Emir Eşleştirme Motoru — C++ ve Python

MTM4661 dönem ödevi. İki uygulama aynı sınıf yapısını, aynı algoritmayı, aynı CSV girdisini ve aynı çıktı biçimini kullanır.

## Klasör yapısı

```
cpp/         Order.h, LimitOrder.h, MarketOrder.h, Trade.h, OrderBook.h/.cpp, main.cpp
python/      order.py, order_book.py, main.py
             order_slots.py (__slots__ ek deneyi), order_book_lt.py (__lt__ ek deneyi)
tools/       order_generator.py (ortak CSV), compare.py (doğruluk kontrolü)
data/        sample_8_orders.csv + elle çözülmüş beklenen çıktı
benchmark/   run_benchmark.py (tüm deney), plot_results.py (grafikler), launcher.cpp (Linux/macOS bellek ölçümü)
             results/ (ölçüm sonuçları ve grafikler)
```

## Tüm ölçümü tek komutla almak

```bash
python benchmark/run_benchmark.py --quick   # önce kısa deneme (yaklaşık 30 sn)
python benchmark/run_benchmark.py           # tam deney (bu makinede yaklaşık 7 dk)
python benchmark/plot_results.py            # grafikler (matplotlib gerekir)
```

`run_benchmark.py` sırasıyla şunları yapar: ortam bilgisini toplar, bellek ölçüm aracını bilinen bir 200 MB ayırmayla test eder, C++'ı -O0 ve -O2 ile 3'er kez derleyip süresini ölçer, satır sayısını çıkarır, girdileri üretir, doğruluk kontrolünü yapar (geçmezse durur). Ardından 8 yapılandırmayı her N için 1 ısınma + 3 tekrar ile çalıştırır. Sonuçlar `benchmark/results/` klasörüne yazılır.

| Yapılandırma | Ne ölçer |
|---|---|
| `cpp_O2` | Ana C++ ölçümü (ek olarak 5M ve 10M emir) |
| `cpp_O0` | Derleyici optimizasyonunun etkisi |
| `py` | Ana Python ölçümü |
| `py_slots` | `__slots__` etkisi (süre ve bellek) |
| `py_gc_off` | Döngüsel çöp toplayıcının etkisi |
| `py_lt` | Heap'te tuple anahtar yerine `__lt__`'li nesne |
| `py_tracemalloc`, `py_slots_tracemalloc` | Yalnızca Python nesne belleği (süre kaydedilmez) |

N = 0 (boş girdi) her yapılandırma için temel belleği verir. Ham değerler `peak_minus_base_mb` ve `bytes_per_order` alanlarında bu temel çıkarılmış olarak da raporlanır.

Sonuç dosyaları: `raw_results.csv` (her çalıştırma), `summary.csv` (ortalama ve standart sapma), `ratios.csv` (oranlar), `compile_times.csv`, `line_counts.csv`, `environment.json`, `correctness.txt`, `memory_tool_test.txt` ve `figures/` (11 grafik).

## Derleme ve çalıştırma

```bash
# C++ (ölçüm derlemesi -O2, ek deney -O0)
cd cpp
g++ -std=c++17 -O2 -o matching main.cpp OrderBook.cpp
g++ -std=c++17 -O0 -o matching_O0 main.cpp OrderBook.cpp
cd ..

# Girdi üret (aynı tohum = aynı dosya)
python tools/order_generator.py 100000 42 data/orders_100k.csv

# Çalıştır
./cpp/matching data/orders_100k.csv
python python/main.py data/orders_100k.csv
python python/main.py data/orders_100k.csv --slots        # ek deney
python python/main.py data/orders_100k.csv --gc-off       # ek deney
python python/main.py data/orders_100k.csv --lt           # ek deney
python python/main.py data/orders_100k.csv --tracemalloc  # yalnızca bellek, süreyi bu modda ölçmeyin

# Doğruluk kontrolü (ölçümden önce zorunlu)
python tools/compare.py ./cpp/matching python/main.py data/sample_8_orders.csv data/orders_100k.csv
```

Windows/MinGW'de program adı `matching.exe` olur.

Girdi biçimi: `id,side,type,price,quantity` (side: `B` alış / `S` satış, type: `L` limit / `M` piyasa).

Çıktı (tek satır):
```
N=100000 time_ms=... trades=85122 volume=2175048 remaining_bids=7141 remaining_asks=6814 read_ms=...
```
`time_ms` yalnızca eşleştirme döngüsüdür. `read_ms` CSV okuma ve nesne oluşturma süresidir, ayrı raporlanır.
`-v` eklenirse önce her işlem `TRADE buyer=.. seller=.. price=.. quantity=..` olarak yazılır. Bunlar zamanlayıcı durduktan sonra yazdırılır.

## Tasarım kararları (kodda böyle uygulandı)

| Karar | Uygulama |
|---|---|
| Piyasa emrinin fiyatı | `getPrice()` / `price` 0 döner. Piyasa emri deftere hiç girmediği için bu değer kullanılmaz. |
| "Piyasa emri deftere yazılmaz" kuralı | Soyut sınıfa `canRest()` eklendi (Limit: true, Market: false). OrderBook tür kontrolü yapmaz, bu metodu polimorfik olarak çağırır. |
| İki karşılaştırıcı | C++'ta tek bir `PriceTimeComparator` sınıfının alış ve satış için iki nesnesi kullanıldı. Böylece iki kuyruk aynı türde olur ve eşleştirme döngüsü bir kez yazılır. |
| `addOrder` dönüşü | O emrin oluşturduğu işlemlerin listesi (`vector<Trade>` / `list`). Sayaçlar defterde tutulur. |
| Hacim | İşlem miktarlarının toplamı (adet, fiyat × miktar değil). |
| Kapsülleme | C++: `private` alan + `const` getter. Python: `_alan` + `@property`. |
| Sahiplik devri | C++: `move(orders[i])`. Python: `orders[i] = None`. Liste referansı bırakılmazsa Python'da doldurulan emirler bellekten silinmez ve bellek karşılaştırması bozulur. |

## Bilinen tasarım asimetrisi

C++ karşılaştırıcısı her karşılaştırmada sanal `getPrice()` çağırır. Ana Python sürümü ise heap'e `(anahtar, seq_no, emir)` demeti koyar ve karşılaştırma C düzeyinde tamsayılarla yapılır, metot çağrılmaz. Bu fark Python'un lehinedir. `py_lt` deneyi C++'a daha yakın tasarımı (her karşılaştırmada `__lt__` ve polimorfik `price`) ölçerek bu farkın büyüklüğünü gösterir.

## Elle çözülen 8 emirlik örnek (`data/sample_8_orders.csv`)

Bu örnek zaman önceliğini (2 ve 3 aynı fiyatta), kısmi dolumu, eşleşemeyince durmayı, piyasa emrinin kalanının iptalini ve limit emrin kalanının deftere yazılmasını gösterir. Raporda algoritmanın adım adım örneği olarak kullanılmıştır.

| Gelen emir | Olan |
|---|---|
| 1 B L 10000 ×50 | Satış tarafı boş → alış defterine yazılır |
| 2 B L 10050 ×30 | Deftere yazılır |
| 3 B L 10050 ×20 | Deftere yazılır (2 ile aynı fiyat, 2'nin arkasında) |
| 4 S L 10020 ×60 | 2'den 30 @10050, 3'ten 20 @10050 alınır. 1'in fiyatı 10000 < 10020 olduğu için durur. Kalan 10 satış defterine yazılır |
| 5 S L 10100 ×40 | En iyi alış 10000, eşleşmez → satış defterine yazılır |
| 6 B M ×30 | 4'ten 10 @10020, 5'ten 20 @10100 alınır (5'te 20 kalır) |
| 7 S M ×70 | 1'den 50 @10000. Alış tarafı biter, kalan 20 iptal edilir |
| 8 B L 10100 ×25 | 5'ten 20 @10100. Kalan 5 alış defterine yazılır |

Sonuç: 6 işlem, hacim 150, kalan alış 1, kalan satış 0. İki program da bunu birebir üretiyor.

## Yapay zekâ kullanımı

Bu çalışmada yapay zekâ araçları (Claude) kullanılmıştır. Algoritma tasarımı, Python uygulama kodları, ek deney sürümleri, girdi üreteci, doğruluk karşılaştırıcısı, ölçüm ve grafik betikleri ile rapor taslağı yapay zekâ ile hazırlanmıştır. Üretilen kodlar ve ölçüm sonuçları grup tarafından incelenmiştir. Aracın hangi amaçla ve ne şekilde kullanıldığı ile grubun denetimleri raporun "Yapay Zekâ Araçlarının Kullanımı" bölümünde (6.2) ayrıntılı olarak verilmiştir.

`benchmark/results/` altındaki sonuçlar bu depodaki koddan alınmıştır.
