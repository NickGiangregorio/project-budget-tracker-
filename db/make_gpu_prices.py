"""Downloads real GPU hourly rental prices from Lambda Cloud's public
pricing page and writes them to data/gpu_price.csv.

Run with: uv run python db/make_gpu_prices.py

Lambda's page (https://lambda.com/instances) shows four tabs, one per
instance size (how many GPUs come in one instance: 8x, 4x, 2x, 1x). This
script keeps only the 1x tab, because that's the smallest instance a small
team would actually rent, and it has exactly one row per GPU type.
"""

import csv
import re
from pathlib import Path

import requests

SOURCE_URL = "https://lambda.com/instances"
DATA_DIR = Path(__file__).parent / "data"

# Matches one pricing table row, e.g.:
# data-plan="NVIDIA A10">...VRAM/GPU">24 GB<...PRICE/GPU/HR*">$1.29<
ROW_PATTERN = re.compile(
    r'data-plan="(?P<plan>[^"]+)".*?'
    r'data-label="VRAM/GPU">(?P<vram>[^<]+)<.*?'
    r'data-label="PRICE/GPU/HR\*">\$(?P<price>[^<]+)<',
    re.DOTALL,
)


def get_1x_tab_html(page_html):
    # The page has four <div role="tabpanel"> blocks in order 8x, 4x, 2x, 1x.
    # Splitting on that marker and taking the last piece keeps only the 1x
    # tab's HTML.
    panels = page_html.split('<div role="tabpanel"')
    if len(panels) < 5:
        raise RuntimeError(
            "Expected 4 tabpanel sections on the Lambda pricing page, found "
            f"{len(panels) - 1}. The page layout may have changed."
        )
    one_x_panel = panels[-1]

    # Trim to just this tab's <table>...</table>, so a later, unrelated part
    # of the page can't accidentally match ROW_PATTERN.
    table_start = one_x_panel.index("<table")
    table_end = one_x_panel.index("</table>") + len("</table>")
    return one_x_panel[table_start:table_end]


def parse_vram_gb(text):
    # "180 GB" -> 180
    return int(text.strip().split(" ")[0])


def fetch_gpu_prices():
    response = requests.get(SOURCE_URL, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    response.raise_for_status()

    table_html = get_1x_tab_html(response.text)
    rows = []
    for match in ROW_PATTERN.finditer(table_html):
        rows.append({
            "gpu_type": match.group("plan"),
            "vram_gb": parse_vram_gb(match.group("vram")),
            "price_per_gpu_hour": match.group("price").strip(),
        })

    if len(rows) == 0:
        raise RuntimeError(
            "Found the pricing table but no rows matched. The page layout "
            "may have changed; check ROW_PATTERN against the current HTML."
        )
    return rows


def write_csv(rows):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / "gpu_price.csv"
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["gpu_type", "vram_gb", "price_per_gpu_hour"])
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    print(f"Wrote {len(rows)} rows to {path}")


def main():
    rows = fetch_gpu_prices()
    write_csv(rows)


if __name__ == "__main__":
    main()
