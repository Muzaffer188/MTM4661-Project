# run_benchmark.py : Tum olcum deneyini bastan sona calistirir.
#
# Kullanim (proje kok klasorunden):
#   python benchmark/run_benchmark.py            -> tam deney
#   python benchmark/run_benchmark.py --quick    -> kucuk N degerleriyle deneme (betigi test etmek icin)
#   python benchmark/run_benchmark.py --cxx clang++   -> baska derleyici
#
# Cikti: benchmark/results/ altinda
#   environment.json       makine, isletim sistemi, derleyici, Python, bayraklar, sarj durumu
#   memory_tool_test.txt   bellek olcum aracinin dogru calistigini gosteren kontrol
#   correctness.txt        compare.py ciktisi + buyuk N'de tum yapilandirmalarin tutarliligi
#   raw_results.csv        her calistirma ayri satir
#   summary.csv            her (yapilandirma, N) icin ortalama ve standart sapma
#   ratios.csv             her N icin hiz ve bellek oranlari
#   compile_times.csv      C++ -O0 / -O2 derleme sureleri, Python bayt kodu derleme suresi
#   line_counts.csv        dosya bazinda kod satiri
#
# Bellek ve islemci suresi IKI DILDE DE ayni yontemle, isletim sisteminden alinir:
#   Linux/macOS: benchmark/launcher.cpp (fork + exec + wait4 -> rusage), /usr/bin/time ile
#                ayni yontem. Python'dan dogrudan wait4 kullanilmaz: Linux'ta cocuk surec
#                Python'un bellek goruntusunu miras alir ve kucuk degerler gorunmez olur.
#   Windows    : GetProcessMemoryInfo (PeakWorkingSetSize) + GetProcessTimes
# Yalnizca standart kutuphane kullanir.

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "benchmark"
RESULTS = BENCH / "results"
INPUTS = BENCH / "inputs"
BIN = BENCH / "bin"
WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""

CPP_SOURCES = ["cpp/main.cpp", "cpp/OrderBook.cpp"]
STD = "-std=c++17"
EXTRA_FILES = ("order_slots.py", "order_book_lt.py")      # ek deney dosyalari


def log(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def child_env():
    # Cocuk surecler normal bir terminaldeki gibi calissin: bayt kodu onbellegi acik olsun
    return {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}


# ---------------------------------------------------------------------------
# Tek bir sureci calistirip duvar suresi, tepe bellek ve islemci suresini olcer
# ---------------------------------------------------------------------------

def _windows_measure(p):
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = wintypes.HANDLE(int(p._handle))        # surec bitince de tutamac gecerli kalir

    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    if not k32.K32GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
        raise OSError(ctypes.get_last_error(), "GetProcessMemoryInfo failed")

    ft = [wintypes.FILETIME() for _ in range(4)]
    k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    if not k32.GetProcessTimes(handle, *[ctypes.byref(f) for f in ft]):
        raise OSError(ctypes.get_last_error(), "GetProcessTimes failed")

    def seconds(f):                                  # 100 ns birimi -> saniye
        return ((f.dwHighDateTime << 32) | f.dwLowDateTime) / 1e7

    return pmc.PeakWorkingSetSize / (1024 * 1024), seconds(ft[3]), seconds(ft[2])


LAUNCHER = BIN / "launcher"


def build_launcher(cxx):
    """Linux/macOS: olcum baslaticisini derler (Windows'ta gerekmez)."""
    if WINDOWS:
        return
    BIN.mkdir(parents=True, exist_ok=True)
    subprocess.run([cxx, "-O2", "-o", str(LAUNCHER), str(BENCH / "launcher.cpp")], check=True)


def measure(command):
    """Komutu calistirir. (stdout, wall_ms, peak_mb, user_s, sys_s) dondurur."""
    with tempfile.TemporaryFile(mode="w+") as out, tempfile.TemporaryFile(mode="w+") as err:
        if WINDOWS:
            t0 = time.perf_counter()
            p = subprocess.Popen(command, stdout=out, stderr=err, cwd=ROOT, env=child_env())
            p.wait()
            wall_ms = (time.perf_counter() - t0) * 1000
            peak_mb, user_s, sys_s = _windows_measure(p)
            code = p.returncode
        else:
            fd, result_path = tempfile.mkstemp(suffix=".txt")
            os.close(fd)
            try:
                t0 = time.perf_counter()
                code = subprocess.call([str(LAUNCHER), result_path] + list(map(str, command)),
                                       stdout=out, stderr=err, cwd=ROOT, env=child_env())
                wall_ms = (time.perf_counter() - t0) * 1000
                values = dict(a.split("=") for a in open(result_path).read().split())
            finally:
                os.unlink(result_path)
            peak_mb = float(values["peak_kb"]) / 1024
            user_s, sys_s = float(values["user_s"]), float(values["sys_s"])
        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(), err.read()
    if code != 0:
        raise RuntimeError(f"Command failed ({code}): {' '.join(map(str, command))}\n{stderr}")
    return stdout, wall_ms, peak_mb, user_s, sys_s


def parse_summary_line(stdout):
    last = stdout.strip().splitlines()[-1]
    return {k: v for k, v in (field.split("=", 1) for field in last.split())}


# ---------------------------------------------------------------------------
# Ortam bilgisi
# ---------------------------------------------------------------------------

def command_output(command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        return ""


def environment_info(cxx, py):
    version = command_output([cxx, "--version"])
    info = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "os": platform.platform(),
        "arch": platform.machine(),
        "logical_cores": os.cpu_count(),
        "compiler": version.splitlines()[0] if version else cxx,
        "compile_flags": {"main": f"{STD} -O2", "extra_experiment": f"{STD} -O0"},
        "python": command_output([py, "-c", "import sys,platform;print(platform.python_implementation(), sys.version.split()[0])"]),
        "python_path": py,
        "memory_method": ("Windows GetProcessMemoryInfo PeakWorkingSetSize + GetProcessTimes"
                          if WINDOWS else "benchmark/launcher.cpp: fork+exec+wait4, rusage ru_maxrss + ru_utime/ru_stime "
                                          "(same source and method as /usr/bin/time)"),
        "bytecode_cache": "enabled (PYTHONDONTWRITEBYTECODE removed for child processes)",
    }
    # Islemci modeli ve RAM
    cpu, ram_gb = platform.processor(), None
    if sys.platform.startswith("linux"):
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
            for line in open("/proc/meminfo"):
                if line.startswith("MemTotal"):
                    ram_gb = int(line.split()[1]) / 1024 / 1024
                    break
        except OSError:
            pass
    elif sys.platform == "darwin":
        cpu = command_output(["sysctl", "-n", "machdep.cpu.brand_string"]) or cpu
        m = command_output(["sysctl", "-n", "hw.memsize"])
        ram_gb = int(m) / 1024 ** 3 if m.isdigit() else None
    elif WINDOWS:
        cpu = command_output(["powershell", "-NoProfile", "-Command",
                              "(Get-CimInstance Win32_Processor).Name"]) or cpu
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        ms = MS()
        ms.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            ram_gb = ms.ullTotalPhys / 1024 ** 3
    info["cpu"] = cpu
    info["ram_gb"] = round(ram_gb, 1) if ram_gb else None
    # Varsa: fiziksel cekirdek ve sarj durumu (psutil istege bagli)
    try:
        import psutil
        info["physical_cores"] = psutil.cpu_count(logical=False)
        battery = psutil.sensors_battery()
        info["charger_connected"] = None if battery is None else bool(battery.power_plugged)
    except ImportError:
        info["physical_cores"] = None
        info["charger_connected"] = "unknown (psutil not installed)"
    return info


# ---------------------------------------------------------------------------
# Adimlar
# ---------------------------------------------------------------------------

def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def memory_tool_test(py):
    """Olcum aracinin dogru calistigini bilinen bir ayirmayla kontrol eder."""
    rows = []
    for mb in (0, 200):
        code = f"b = bytearray({mb} * 1024 * 1024); b[::4096] = b'x' * len(b[::4096])"
        _, _, peak, _, _ = measure([py, "-c", code])
        rows.append((mb, peak))
    diff = rows[1][1] - rows[0][1]
    passed = 190 <= diff <= 230
    text = (f"Empty Python process peak memory: {rows[0][1]:.1f} MB\n"
            f"Python process allocating 200 MB: {rows[1][1]:.1f} MB\n"
            f"Difference: {diff:.1f} MB (expected ~200) -> {'PASSED' if passed else 'FAILED'}\n")
    (RESULTS / "memory_tool_test.txt").write_text(text, encoding="utf-8")
    log("Memory tool test: " + text.replace("\n", " | "))
    if not passed:
        sys.exit("Memory measurement tool gave an unexpected value. Stopping.")


def compile_cpp(cxx, flag, output):
    t0 = time.perf_counter()
    subprocess.run([cxx, STD, flag, "-o", str(output)] + CPP_SOURCES, cwd=ROOT, check=True)
    return (time.perf_counter() - t0) * 1000


def compile_step(cxx, py, repeat):
    BIN.mkdir(parents=True, exist_ok=True)
    rows = []
    for flag in ("-O0", "-O2"):
        compile_cpp(cxx, flag, BIN / f"warmup{EXE}")                 # isinma (olcume katilmaz)
        for t in range(1, repeat + 1):
            ms = compile_cpp(cxx, flag, BIN / f"matching{flag}{EXE}")
            rows.append({"target": f"C++ {flag}", "rep": t, "time_ms": round(ms, 1)})
            log(f"Compile {flag} #{t}: {ms:.0f} ms")
    # Python'da ayri derleme adimi yok, kaynak calisma aninda bayt koduna cevrilir.
    # Karsilastirma icin python/*.py dosyalarinin compile() suresi olculur (bilgi amacli).
    code = ("import time,glob\n"
            "files=sorted(glob.glob('python/*.py'))\n"
            "t=time.perf_counter()\n"
            "for f in files: compile(open(f,encoding='utf-8').read(), f, 'exec')\n"
            "print((time.perf_counter()-t)*1000)")
    for t in range(1, repeat + 1):
        ms = float(subprocess.run([py, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
        rows.append({"target": "Python bytecode (compile)", "rep": t, "time_ms": round(ms, 2)})
    (BIN / f"warmup{EXE}").unlink(missing_ok=True)
    write_csv(RESULTS / "compile_times.csv", rows)


def count_lines(path):
    total = code = comment = blank = 0
    in_block = False
    for line in open(path, encoding="utf-8"):
        total += 1
        s = line.strip()
        if in_block:
            comment += 1
            if "*/" in s:
                in_block = False
            continue
        if not s:
            blank += 1
        elif path.suffix == ".py" and s.startswith("#"):
            comment += 1
        elif path.suffix != ".py" and s.startswith("//"):
            comment += 1
        elif path.suffix != ".py" and s.startswith("/*"):
            comment += 1
            in_block = "*/" not in s
        else:
            code += 1
    return total, code, comment, blank


def line_count_step():
    rows = []
    for lang, pattern in (("C++", "cpp/*"), ("Python", "python/*.py")):
        for path in sorted(ROOT.glob(pattern)):
            if path.suffix not in (".h", ".cpp", ".py"):
                continue
            t, k, y, b = count_lines(path)
            extra = " (extra experiment)" if path.name in EXTRA_FILES else ""
            rows.append({"lang": lang, "file": path.name + extra, "total": t, "code": k, "comment": y, "blank": b})
    write_csv(RESULTS / "line_counts.csv", rows)


def input_step(py, n_list):
    INPUTS.mkdir(parents=True, exist_ok=True)
    paths = {}
    for n in n_list:
        path = INPUTS / f"orders_{n}.csv"
        if not path.exists():
            if n == 0:
                path.write_text("id,side,type,price,quantity\n")
            else:
                subprocess.run([py, "tools/order_generator.py", str(n), "42", str(path)], cwd=ROOT, check=True)
            log(f"Input generated: {path.name}")
        paths[n] = path
    return paths


def correctness_step(py, paths):
    files = ["data/sample_8_orders.csv"] + [str(paths[n]) for n in sorted(paths) if 0 < n <= 100000]
    result = subprocess.run([py, "tools/compare.py", str(BIN / f"matching-O2{EXE}"),
                             "python/main.py"] + files, cwd=ROOT, capture_output=True, text=True)
    text = result.stdout
    # El cozumuyle karsilastirma
    expected = (ROOT / "data/sample_8_orders_expected.txt").read_text().strip().splitlines()
    c = subprocess.run([str(BIN / f"matching-O2{EXE}"), "data/sample_8_orders.csv", "-v"],
                       cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
    c_trades = [s for s in c if s.startswith("TRADE")]
    o = parse_summary_line(c[-1])
    c_summary = f"trades={o['trades']} volume={o['volume']} remaining_bids={o['remaining_bids']} remaining_asks={o['remaining_asks']}"
    hand_ok = c_trades == expected[:-1] and c_summary == expected[-1]
    text += f"\nHand-solved 8-order sample: {'SAME' if hand_ok else 'DIFFERENT'}\n"
    (RESULTS / "correctness.txt").write_text(text, encoding="utf-8")
    log("Correctness check:\n" + text)
    if result.returncode != 0 or not hand_ok:
        sys.exit("Correctness check FAILED. Measurement was not started.")


METRICS = ["config", "N", "rep", "time_ms", "read_ms", "wall_ms", "peak_mb",
           "user_s", "sys_s", "cpu_s", "tracemalloc_mb", "trades", "volume", "remaining_bids", "remaining_asks"]


def configurations(py):
    m = "python/main.py"
    return [
        # ad, program, secenekler (dosya yolundan SONRA gelir), yalnizca bellek mi
        ("cpp_O2", [str(BIN / f"matching-O2{EXE}")], [], False),
        ("cpp_O0", [str(BIN / f"matching-O0{EXE}")], [], False),
        ("py", [py, m], [], False),
        ("py_slots", [py, m], ["--slots"], False),
        ("py_gc_off", [py, m], ["--gc-off"], False),
        ("py_lt", [py, m], ["--lt"], False),
        ("py_tracemalloc", [py, m], ["--tracemalloc"], True),
        ("py_slots_tracemalloc", [py, m], ["--slots", "--tracemalloc"], True),
    ]


def measurement_step(py, paths, n_main, n_cpp_extra, repeat):
    raw_path = RESULTS / "raw_results.csv"
    with open(raw_path, "w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=METRICS).writeheader()

    for name, program, options, memory_only in configurations(py):
        n_list = n_main + (n_cpp_extra if name == "cpp_O2" else [])
        for n in n_list:
            command = program + [str(paths[n])] + options
            measure(command)                        # isinma calistirmasi (kaydedilmez)
            for t in range(1, repeat + 1):
                stdout, wall, peak, u, s = measure(command)
                o = parse_summary_line(stdout)
                row = {
                    "config": name, "N": n, "rep": t,
                    "time_ms": "" if memory_only else o["time_ms"],
                    "read_ms": "" if memory_only else o["read_ms"],
                    "wall_ms": "" if memory_only else round(wall, 1),
                    "peak_mb": round(peak, 2),
                    "user_s": "" if memory_only else round(u, 3),
                    "sys_s": "" if memory_only else round(s, 3),
                    "cpu_s": "" if memory_only else round(u + s, 3),
                    "tracemalloc_mb": o.get("tracemalloc_peak_mb", ""),
                    "trades": o["trades"], "volume": o["volume"],
                    "remaining_bids": o["remaining_bids"], "remaining_asks": o["remaining_asks"],
                }
                with open(raw_path, "a", newline="", encoding="utf-8") as f:
                    csv.DictWriter(f, fieldnames=METRICS).writerow(row)
                log(f"{name:22s} N={n:>9} #{t}  time={row['time_ms'] or '-':>9} ms  "
                    f"peak={peak:8.1f} MB  cpu={row['cpu_s'] or '-'} s")
    return raw_path


# ---------------------------------------------------------------------------
# Ozet ve oranlar
# ---------------------------------------------------------------------------

def mean_sd(values):
    d = [float(x) for x in values if x != ""]
    if not d:
        return "", ""
    return statistics.mean(d), (statistics.stdev(d) if len(d) > 1 else 0.0)


def summary_step(raw_path):
    raw = list(csv.DictReader(open(raw_path, encoding="utf-8")))
    groups = {}
    for r in raw:
        groups.setdefault((r["config"], int(r["N"])), []).append(r)

    # Buyuk N'de tum yapilandirmalarin ayni sonucu verdigini kontrol et
    outcomes = {}
    for (name, n), rs in groups.items():
        for r in rs:
            outcomes.setdefault(n, set()).add((r["trades"], r["volume"], r["remaining_bids"], r["remaining_asks"]))
    inconsistent = {n: v for n, v in outcomes.items() if len(v) > 1}
    with open(RESULTS / "correctness.txt", "a", encoding="utf-8") as f:
        f.write("\nConsistency of all configurations in the measurement runs (per N):\n")
        for n in sorted(outcomes):
            f.write(f"  N={n}: {'SAME' if n not in inconsistent else 'DIFFERENT ' + str(outcomes[n])}\n")

    # Temel bellek (N=0) her yapilandirma icin
    base = {name: mean_sd([r["peak_mb"] for r in rs])[0] for (name, n), rs in groups.items() if n == 0}

    summary = []
    for (name, n), rs in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1])):
        row = {"config": name, "N": n, "runs": len(rs)}
        for field in ("time_ms", "read_ms", "wall_ms", "peak_mb", "user_s", "sys_s", "cpu_s", "tracemalloc_mb"):
            m, s = mean_sd([r[field] for r in rs])
            row[f"{field}_mean"] = round(m, 3) if m != "" else ""
            row[f"{field}_sd"] = round(s, 3) if s != "" else ""
        t = row["time_ms_mean"]
        row["time_cv_pct"] = round(100 * row["time_ms_sd"] / t, 1) if t not in ("", 0) and t > 0 else ""
        row["throughput_orders_s"] = round(n / (t / 1000)) if t not in ("", 0) and t > 0 and n > 0 else ""
        b = base.get(name)
        row["peak_minus_base_mb"] = round(row["peak_mb_mean"] - b, 2) if b is not None else ""
        row["bytes_per_order"] = (round((row["peak_mb_mean"] - b) * 1024 * 1024 / n, 1)
                                  if b is not None and n > 0 else "")
        r0 = rs[0]
        row["trades"] = r0["trades"]
        row["volume"] = r0["volume"]
        row["orders_left_in_book"] = int(r0["remaining_bids"]) + int(r0["remaining_asks"])
        row["book_depth_ratio"] = round(row["orders_left_in_book"] / n, 4) if n > 0 else ""
        summary.append(row)
    write_csv(RESULTS / "summary.csv", summary)

    # Oranlar: her N icin
    index = {(s["config"], s["N"]): s for s in summary}

    def ratio(a, b, field, n):
        x, y = index.get((a, n)), index.get((b, n))
        if not x or not y or x[field] in ("", 0) or y[field] in ("", 0):
            return ""
        return round(float(x[field]) / float(y[field]), 3)

    ratios = []
    for n in sorted({s["N"] for s in summary if s["N"] > 0}):
        ratios.append({
            "N": n,
            "time_py_over_cppO2": ratio("py", "cpp_O2", "time_ms_mean", n),
            "time_cppO0_over_cppO2": ratio("cpp_O0", "cpp_O2", "time_ms_mean", n),
            "time_py_over_cppO0": ratio("py", "cpp_O0", "time_ms_mean", n),
            "time_pyslots_over_py": ratio("py_slots", "py", "time_ms_mean", n),
            "time_pygcoff_over_py": ratio("py_gc_off", "py", "time_ms_mean", n),
            "time_pylt_over_py": ratio("py_lt", "py", "time_ms_mean", n),
            "read_py_over_cppO2": ratio("py", "cpp_O2", "read_ms_mean", n),
            "cpu_py_over_cppO2": ratio("py", "cpp_O2", "cpu_s_mean", n),
            "peak_py_over_cppO2": ratio("py", "cpp_O2", "peak_mb_mean", n),
            "peak_minus_base_py_over_cppO2": ratio("py", "cpp_O2", "peak_minus_base_mb", n),
            "peak_pyslots_over_py": ratio("py_slots", "py", "peak_mb_mean", n),
            "tracemalloc_slots_over_normal": ratio("py_slots_tracemalloc", "py_tracemalloc", "tracemalloc_mb_mean", n),
        })
    write_csv(RESULTS / "ratios.csv", ratios)
    return inconsistent


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="kucuk N ile deneme")
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--cxx", default="g++")
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args()

    if a.quick:
        n_main, n_cpp_extra = [0, 1000, 5000, 10000], [50000]
    else:
        n_main, n_cpp_extra = [0, 10000, 50000, 100000, 500000, 1000000], [5000000, 10000000]

    RESULTS.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    env = environment_info(a.cxx, a.python)
    env["n_values"] = {"all_configs": n_main, "cpp_O2_only": n_cpp_extra}
    env["repeats"] = a.repeat
    env["warmup"] = "1 unrecorded run before each (config, N) series"
    env["quick_mode"] = a.quick
    log("Environment: " + json.dumps(env, ensure_ascii=False))

    build_launcher(a.cxx)
    memory_tool_test(a.python)
    compile_step(a.cxx, a.python, a.repeat)
    line_count_step()
    paths = input_step(a.python, n_main + n_cpp_extra)
    correctness_step(a.python, paths)
    raw_path = measurement_step(a.python, paths, n_main, n_cpp_extra, a.repeat)
    inconsistent = summary_step(raw_path)

    env["total_minutes"] = round((time.perf_counter() - started) / 60, 1)
    env["finished"] = datetime.now().isoformat(timespec="seconds")
    (RESULTS / "environment.json").write_text(json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8")

    if inconsistent:
        log(f"WARNING: configurations gave different results for these N values: {sorted(inconsistent)}")
    log(f"Done. Total {env['total_minutes']} min. Results: {RESULTS}")


if __name__ == "__main__":
    main()
