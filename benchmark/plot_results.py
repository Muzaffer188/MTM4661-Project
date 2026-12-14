# plot_results.py : run_benchmark.py'nin urettigi CSV'lerden rapor grafiklerini cizer.
#
# Kullanim: python benchmark/plot_results.py      (once run_benchmark.py calistirilmis olmali)
# Gerekli : matplotlib  (pip install matplotlib)
# Cikti   : benchmark/results/figures/*.png
#
# Ana grafikler:
#   g1_time_vs_n.png         N'ye gore calisma suresi, C++ -O2 ve Python, iki eksen log
#   g2_memory_vs_n.png       N'ye gore tepe bellek (ham ve temel bellek cikarilmis)
#   g3_speed_ratio.png       N'ye gore hiz orani (Python / C++ -O2)
# Ek grafikler:
#   g4_all_configs.png, g5_extra_experiments.png, g6_python_memory_slots.png,
#   g7_bytes_per_order.png, g8_throughput.png, g9_read_and_match.png,
#   g10_compile_time.png, g11_time_per_order.png

import csv
import statistics
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# Istege bagli arguman: farkli bir sonuc klasoru
RESULTS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "results"
OUT = RESULTS / "figures"

LABEL = {
    "cpp_O2": "C++ (-O2)", "cpp_O0": "C++ (-O0)", "py": "Python",
    "py_slots": "Python __slots__", "py_gc_off": "Python gc kapalı",
    "py_lt": "Python __lt__", "py_tracemalloc": "Python (tracemalloc)",
    "py_slots_tracemalloc": "Python __slots__ (tracemalloc)",
}
COLOR = {
    "cpp_O2": "#1f5aa6", "cpp_O0": "#7fa7d9", "py": "#d9822b",
    "py_slots": "#2e9e6a", "py_gc_off": "#8e5bb5", "py_lt": "#c0392b",
}


def read(name):
    return list(csv.DictReader(open(RESULTS / name, encoding="utf-8")))


def num(x):
    return float(x) if x not in ("", None) else None


def series(summary, config, field, n_min=1):
    rows = sorted((r for r in summary if r["config"] == config and int(r["N"]) >= n_min
                   and num(r[field]) is not None), key=lambda r: int(r["N"]))
    return [int(r["N"]) for r in rows], [float(r[field]) for r in rows], rows


def save(fig, name, footnote=None):
    if footnote:
        fig.text(0.01, 0.005, footnote, fontsize=7, color="gray", ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.03 if footnote else 0, 1, 1))
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)
    print("saved:", OUT / name)


def line(ax, summary, config, field, sd_field=None, **kw):
    xs, ys, rows = series(summary, config, field)
    if not xs:
        return
    yerr = [float(r[sd_field]) for r in rows] if sd_field else None
    ax.errorbar(xs, ys, yerr=yerr, marker="o", capsize=3, label=LABEL.get(config, config),
                color=COLOR.get(config), **kw)


def largest_common_n(summary, configs):
    sets = [{int(r["N"]) for r in summary if r["config"] == c and num(r["time_ms_mean"])} for c in configs]
    common = set.intersection(*sets) if sets else set()
    return max(common) if common else None


def thousands(n):
    return f"{n:,}".replace(",", ".")          # 1000000 -> 1.000.000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = read("summary.csv")
    ratios = read("ratios.csv")
    compile_times = read("compile_times.csv")
    runs = int(summary[0]["runs"])
    note = f"Her nokta {runs} çalıştırmanın ortalaması, hata çubukları standart sapma."

    # g1: sure - N
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ("cpp_O2", "py"):
        line(ax, summary, c, "time_ms_mean", "time_ms_sd")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("Eşleştirme süresi (ms)")
    ax.set_title("N'ye göre çalışma süresi"); ax.grid(True, which="both", alpha=0.3); ax.legend()
    save(fig, "g1_time_vs_n.png", note)

    # g2: bellek - N
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ("cpp_O2", "py"):
        line(ax, summary, c, "peak_mb_mean", "peak_mb_sd")
        xs, ys, _ = series(summary, c, "peak_minus_base_mb")
        ax.plot(xs, ys, "--", marker="x", color=COLOR[c], label=LABEL[c] + " (temel bellek çıkarılmış)")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("Tepe süreç belleği (MB)")
    ax.set_title("N'ye göre tepe bellek"); ax.grid(True, which="both", alpha=0.3); ax.legend(fontsize=8)
    save(fig, "g2_memory_vs_n.png", "Temel bellek: boş girdiyle (N=0) ölçülen değer. Tepe bellek tüm emirlerin belleğe yüklenmesini de içerir.")

    # g3: hiz orani
    fig, ax = plt.subplots(figsize=(7, 4.5))
    pairs = [(int(r["N"]), float(r["time_py_over_cppO2"])) for r in ratios if num(r["time_py_over_cppO2"])]
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    ax.plot(xs, ys, marker="o", color=COLOR["py"])
    if ys:
        mean = statistics.mean(ys)
        ax.axhline(mean, ls=":", color="gray", label=f"ortalama ≈ {mean:.1f}×")
        for x, y in zip(xs, ys):
            ax.annotate(f"{y:.1f}×", (x, y), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)
    ax.set_xscale("log"); ax.set_ylim(0, max(ys, default=1) * 1.15)   # nokta etiketleri icin ust bosluk
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("Python süresi / C++ (-O2) süresi")
    ax.set_title("N'ye göre hız oranı"); ax.grid(True, alpha=0.3); ax.legend()
    save(fig, "g3_speed_ratio.png")

    # g4: tum yapilandirmalar
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ("cpp_O2", "cpp_O0", "py", "py_slots", "py_gc_off", "py_lt"):
        line(ax, summary, c, "time_ms_mean", "time_ms_sd")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("Eşleştirme süresi (ms)")
    ax.set_title("Tüm yapılandırmalar"); ax.grid(True, which="both", alpha=0.3); ax.legend(fontsize=8)
    save(fig, "g4_all_configs.png", note)

    # g5: ek deneyler, en buyuk ortak N'de
    configs = ["cpp_O2", "cpp_O0", "py", "py_slots", "py_gc_off", "py_lt"]
    n = largest_common_n(summary, configs)
    if n:
        idx = {r["config"]: r for r in summary if int(r["N"]) == n}
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ys = [float(idx[c]["time_ms_mean"]) for c in configs]
        es = [float(idx[c]["time_ms_sd"]) for c in configs]
        bars = ax.bar([LABEL[c] for c in configs], ys, yerr=es, capsize=4, color=[COLOR[c] for c in configs])
        ax.bar_label(bars, labels=[f"{v:.0f}" for v in ys], padding=3, fontsize=8)
        ax.set_ylabel("Eşleştirme süresi (ms)"); ax.set_title(f"Ek deneyler, N = {thousands(n)}")
        plt.setp(ax.get_xticklabels(), rotation=20, ha="right"); ax.grid(True, axis="y", alpha=0.3)
        save(fig, "g5_extra_experiments.png", note)

    # g6: Python bellek, slots etkisi
    n6 = max((int(r["N"]) for r in summary if r["config"] == "py_slots_tracemalloc"), default=None)
    if n6:
        idx = {r["config"]: r for r in summary if int(r["N"]) == n6}
        fig, axs = plt.subplots(1, 2, figsize=(9, 4.2))
        a = [("Python", float(idx["py"]["peak_mb_mean"])), ("Python __slots__", float(idx["py_slots"]["peak_mb_mean"]))]
        b = [("Python", float(idx["py_tracemalloc"]["tracemalloc_mb_mean"])),
             ("Python __slots__", float(idx["py_slots_tracemalloc"]["tracemalloc_mb_mean"]))]
        for ax, data, title in ((axs[0], a, "Tepe süreç belleği (dış ölçüm)"),
                                (axs[1], b, "tracemalloc tepe (Python nesneleri)")):
            bars = ax.bar([k for k, _ in data], [v for _, v in data], color=[COLOR["py"], COLOR["py_slots"]])
            ax.bar_label(bars, labels=[f"{v:.1f}" for _, v in data], padding=3)
            ax.set_ylabel("MB"); ax.set_title(title, fontsize=10); ax.grid(True, axis="y", alpha=0.3)
            ax.set_ylim(0, max(v for _, v in data) * 1.15)       # cubuk etiketleri icin ust bosluk
        fig.suptitle(f"__slots__ etkisi, N = {thousands(n6)}")
        save(fig, "g6_python_memory_slots.png", "İki ölçüm farklı şeyleri ölçer, birbiriyle karıştırılmamalı.")

    # g7: emir basina bellek
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ("cpp_O2", "py", "py_slots"):
        xs, ys, _ = series(summary, c, "bytes_per_order")
        data = [(x, v) for x, v in zip(xs, ys) if x >= 50000]   # kucuk N'de sayfa tanecigi baskin
        if data:
            ax.plot(*zip(*data), marker="o", color=COLOR[c], label=LABEL[c])
    ax.set_xscale("log")
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("(Tepe − temel bellek) / N  [bayt]")
    ax.set_title("Emir başına bellek"); ax.grid(True, alpha=0.3); ax.legend()
    save(fig, "g7_bytes_per_order.png", "N < 50.000 gösterilmedi: küçük N'de bellek sayfası ve ayırıcı tanecikleri değeri bozar.")

    # g8: verim
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ("cpp_O2", "py"):
        xs, ys, _ = series(summary, c, "throughput_orders_s")
        ax.plot(xs, ys, marker="o", color=COLOR[c], label=LABEL[c])
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("Verim (emir / saniye)")
    ax.set_title("N'ye göre verim"); ax.grid(True, which="both", alpha=0.3); ax.legend()
    save(fig, "g8_throughput.png")

    # g9: okuma + eslestirme
    n9 = largest_common_n(summary, ["cpp_O2", "py"])
    if n9:
        idx = {r["config"]: r for r in summary if int(r["N"]) == n9}
        fig, ax = plt.subplots(figsize=(6, 4.5))
        names = ["C++ (-O2)", "Python"]
        read_ms = [float(idx[c]["read_ms_mean"]) for c in ("cpp_O2", "py")]
        match_ms = [float(idx[c]["time_ms_mean"]) for c in ("cpp_O2", "py")]
        ax.bar(names, read_ms, color="#bbbbbb", label="CSV okuma + nesne oluşturma")
        for i, c in enumerate(("cpp_O2", "py")):                 # her dilin rengi aciklamada ayri
            ax.bar(names[i], match_ms[i], bottom=read_ms[i], color=COLOR[c], label="Eşleştirme, " + LABEL[c])
        for i in range(2):
            ax.text(i, read_ms[i] + match_ms[i], f"{read_ms[i] + match_ms[i]:.0f} ms", ha="center", va="bottom", fontsize=8)
        ax.set_ylabel("ms"); ax.set_title(f"Okuma ve eşleştirme süresi, N = {thousands(n9)}")
        ax.legend(); ax.grid(True, axis="y", alpha=0.3)
        save(fig, "g9_read_and_match.png")

    # g10: derleme
    groups = {}
    for r in compile_times:
        groups.setdefault(r["target"], []).append(float(r["time_ms"]))
    fig, ax = plt.subplots(figsize=(7, 4.2))
    names = list(groups)
    ys = [statistics.mean(groups[a]) for a in names]
    es = [statistics.stdev(groups[a]) if len(groups[a]) > 1 else 0 for a in names]
    bars = ax.bar(names, ys, yerr=es, capsize=4, color=["#7fa7d9", "#1f5aa6", "#d9822b"][:len(names)])
    ax.bar_label(bars, labels=[f"{v:.1f}" for v in ys], padding=3, fontsize=8)
    ax.set_ylabel("ms"); ax.set_title("Derleme süresi"); ax.grid(True, axis="y", alpha=0.3)
    save(fig, "g10_compile_time.png", "Python'da ayrı derleme adımı yok; değer yalnızca kaynakların bayt koduna çevrilme süresidir.")

    # g11: emir basina sure (karmasiklik kontrolu)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for c in ("cpp_O2", "py"):
        xs, ys, _ = series(summary, c, "time_ms_mean")
        ax.plot(xs, [v * 1e6 / x for x, v in zip(xs, ys)], marker="o", color=COLOR[c], label=LABEL[c])
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Emir sayısı (N)"); ax.set_ylabel("Emir başına süre (ns)")
    ax.set_title("Emir başına süre (O(N log N) kontrolü)"); ax.grid(True, which="both", alpha=0.3); ax.legend()
    save(fig, "g11_time_per_order.png", "Sabit kalırsa maliyet N ile doğrusal; yavaşça artarsa log(defter derinliği) etkisi görülür.")


if __name__ == "__main__":
    main()
