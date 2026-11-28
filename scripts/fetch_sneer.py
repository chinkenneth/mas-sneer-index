import csv
import re
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from bs4 import BeautifulSoup

URL = "https://www.mas.gov.sg/statistics/exchange-rates/s$neer"
OUT_PATH = Path("data/sneer_recent.csv")


def format_week_ending(raw_date: str) -> str:
    """Convert dates like '30 Oct 2026' or '09 Oct 2026' to '30-Oct-26' / '9-Oct-26'."""
    cleaned = re.sub(r"\s+", " ", raw_date.strip())
    for fmt in ("%d %b %Y", "%d-%b-%y", "%d %B %Y"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            # %-d works on Linux (GitHub Actions); fallback strips leading zero cleanly
            day_str = str(dt.day)
            return f"{day_str}-{dt.strftime('%b-%y')}"
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date format: {raw_date!r}")


def parse_rows_from_html(html: str) -> list[tuple[datetime, str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    rows: list[tuple[datetime, str, str]] = []

    for tr in soup.select("table tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if len(cells) < 2:
            continue
        date_cell, val_cell = cells[0], cells[1]
        try:
            formatted_date = format_week_ending(date_cell)
            dt = datetime.strptime(formatted_date, "%d-%b-%y")
            val_num = float(val_cell.replace(",", ""))
            formatted_val = f"{val_num:.2f}"
            rows.append((dt, formatted_date, formatted_val))
        except ValueError:
            # Skip header or non-data rows
            continue

    # Deduplicate by date and sort newest first
    by_date: dict[datetime, tuple[str, str]] = {}
    for dt, d_str, v_str in rows:
        by_date[dt] = (d_str, v_str)

    sorted_items = sorted(by_date.items(), key=lambda item: item[0], reverse=True)
    return [(dt, d_str, v_str) for dt, (d_str, v_str) in sorted_items]


def main() -> None:
    req = Request(
        URL,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        },
    )
    with urlopen(req, timeout=30) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    parsed = parse_rows_from_html(html)
    if not parsed:
        raise RuntimeError(
            "No S$NEER rows found in HTML table. The page may require JavaScript "
            "or block automated HTTP requests."
        )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Use newline="\r\n" to match CRLF line endings used in your CSVs
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\r\n")
        writer.writerow(["Week_Ending", "S$NEER_INDEX"])
        for _, d_str, v_str in parsed:
            writer.writerow([d_str, v_str])

    print(f"Wrote {len(parsed)} rows to {OUT_PATH}")


if __name__ == "__main__":
    main()
