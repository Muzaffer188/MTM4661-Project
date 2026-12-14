# compare.py : Dogruluk kontrolu, iki programin ciktisini karsilastirir
#
# Kullanim:  python compare.py <cpp_program> <python_main.py> file1.csv [file2.csv ...]
# Ornek   :  python compare.py ../cpp/matching ../python/main.py ../data/sample_8_orders.csv
#
# Her dosya icin iki programi "-v" ile calistirir. Islem listeleri ve
# trades / volume / remaining_bids / remaining_asks degerleri BIREBIR ayni olmalidir.
# time_ms dogal olarak farklidir, karsilastirmaya katilmaz.

import subprocess
import sys


def run(command):
    output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    lines = output.strip().splitlines()
    trades = [s for s in lines if s.startswith("TRADE")]
    summary = dict(field.split("=") for field in lines[-1].split())
    for key in ("time_ms", "read_ms", "tracemalloc_peak_mb"):
        summary.pop(key, None)
    return trades, summary


def main():
    if len(sys.argv) < 4:
        print("Usage: python compare.py <cpp_program> <python_main.py> file.csv ...")
        return 1

    cpp, py = sys.argv[1], sys.argv[2]
    all_same = True
    # Python'un tum varyantlari da C++ ile ayni islemleri uretmeli
    variants = [[], ["--slots"], ["--lt"], ["--slots", "--lt"]]
    for file in sys.argv[3:]:
        cpp_trades, cpp_summary = run([cpp, file, "-v"])
        for v in variants:
            py_trades, py_summary = run([sys.executable, py, file, "-v"] + v)
            same = (cpp_trades == py_trades) and (cpp_summary == py_summary)
            all_same = all_same and same
            status = "SAME" if same else "DIFFERENT"
            name = "Python " + " ".join(v) if v else "Python"
            print(f"{status}  {file}  [{name}]  C++={cpp_summary}  Py={py_summary}")

    print("Result:", "passed, measurement can start" if all_same else "FAILED, do not measure")
    return 0 if all_same else 2


if __name__ == "__main__":
    sys.exit(main())
