"""CSV export helpers (stdlib only). Cells come from user-controlled text, so they are neutralised against
spreadsheet formula injection (a cell starting with = + - @ would be executed by Excel/Sheets)."""
import csv
import io

_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(v) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s.startswith(_DANGEROUS) else s


def to_csv(header: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(header)
    for r in rows:
        w.writerow([safe_cell(c) for c in r])
    return "\ufeff" + buf.getvalue()  # BOM so Excel opens Arabic text correctly
