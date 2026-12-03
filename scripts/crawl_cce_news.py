"""Cào tin tức cce.udn.vn → news/cce_news.json.

Mặc định chạy tăng dần: chỉ quét danh sách tới khi gặp các trang toàn bài đã có,
chỉ vào trang chi tiết của bài mới, rồi gộp với dữ liệu cũ (không bao giờ làm mất bài cũ).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from lxml import etree
from lxml import html as lxml_html

BASE = "https://cce.udn.vn"
LIST_URL = BASE + "/Tin-Tuc/PgrID/1608/PageID/{page}"
DEFAULT_OUT_DIR = Path(__file__).resolve().parent.parent / "news"
HEADERS = {
    # Server ngắt kết nối nếu UA có chữ "crawler"/"bot" → dùng UA trình duyệt
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "vi-VN,vi;q=0.9",
}
BLOCK_TAGS = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "ul", "ol", "blockquote"}
ATTACH_RE = re.compile(r"\.(pdf|docx?|xlsx?|pptx?|rar|zip)(\?|$)", re.I)
DETAIL_KEYS = ("id", "content", "images", "attachments", "views")
# Dừng quét danh sách sau chừng này trang liên tiếp không có bài mới (chế độ tăng dần)
STOP_AFTER_KNOWN_PAGES = 2

session = requests.Session()
session.headers.update(HEADERS)


class FetchError(Exception):
    pass


def fetch(url: str, retries: int = 3) -> lxml_html.HtmlElement:
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            r.encoding = "utf-8"
            if not r.text.strip():
                raise FetchError("trang rỗng")
            return lxml_html.fromstring(r.text)
        except (requests.RequestException, etree.ParserError, FetchError) as e:
            if attempt == retries:
                raise FetchError(f"{url}: {e}") from e
            print(f"  ! lỗi {e} – thử lại ({attempt}/{retries})", file=sys.stderr)
            time.sleep(3 * attempt)
    raise FetchError(url)  # không tới được, cho type checker


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def to_iso(d: str) -> str:
    try:
        return datetime.strptime(d.strip(), "%d/%m/%Y").date().isoformat()
    except ValueError:
        return ""


def element_text(el: lxml_html.HtmlElement) -> str:
    """Lấy text giữ xuống dòng theo đoạn."""
    for br in el.iter("br"):
        br.tail = "\n" + (br.tail or "")
    for b in el.iter(*BLOCK_TAGS):
        b.tail = "\n" + (b.tail or "")
    for cell in el.iter("td", "th"):
        cell.tail = " | " + (cell.tail or "")
    lines = (clean(line) for line in el.text_content().split("\n"))
    return "\n".join(line for line in lines if line)


# ── Trang danh sách ───────────────────────────────────────────
def parse_list_page(doc) -> list[dict]:
    items = []
    for row in doc.xpath('//div[contains(@class,"edn_1608_article_list_wrapper")]'
                         '//div[contains(concat(" ", normalize-space(@class), " "), " udn-news ")]'):
        a = row.xpath('.//div[contains(@class,"udn-news-content")]//a[1]')
        if not a:
            continue
        date = clean("".join(row.xpath('.//p[contains(@class,"f-clock")]//text()')))
        img = row.xpath('.//img[contains(@class,"img-df")]/@src')
        items.append({
            "title": clean(a[0].text_content()),
            "url": urljoin(BASE, a[0].get("href")),
            "date": to_iso(date),
            "date_raw": date,
            "category": clean("".join(row.xpath('.//p[contains(@class,"categories_title")]//text()'))),
            "summary": clean("".join(row.xpath('.//div[contains(@class,"udn-news-content")]/div//text()'))),
            "thumbnail": urljoin(BASE, img[0]) if img else "",
        })
    return items


def last_page(doc) -> int:
    nums = [int(m) for href in doc.xpath('//div[contains(@class,"article_pager")]//a/@href')
            for m in re.findall(r"/(?:trang|PageID)/(\d+)", href)]
    return max(nums, default=1)


# ── Trang chi tiết ────────────────────────────────────────────
def parse_detail(doc) -> dict:
    art = doc.xpath('//article[contains(@class,"edn_articleDetails")]')
    if not art:
        return {}
    art = art[0]

    meta = {}
    try:
        meta = json.loads(art.get("data-article-meta") or "{}")
    except json.JSONDecodeError:
        pass
    views = clean("".join(art.xpath('.//span[contains(@class,"edn_numberOfVievs")]//text()')))

    # Bỏ phần không phải nội dung: tiêu đề, khối chia sẻ/đánh giá trở về sau, style/script.
    # drop_tree() giữ lại phần chữ nằm ngay sau thẻ bị xoá (getparent().remove() thì làm mất).
    for el in art.xpath('.//div[contains(@class,"udn-news-title")]'):
        el.drop_tree()
    for share in art.xpath('.//div[contains(@class,"edn_socialPrintWrapper")]'):
        parent = share.getparent()
        for sib in list(share.itersiblings()):
            parent.remove(sib)
        parent.remove(share)
    for el in art.xpath('.//style | .//script | .//noscript | .//input | .//iframe'):
        el.drop_tree()

    images = [urljoin(BASE, s) for s in art.xpath(".//img/@src") if not s.startswith("data:")]
    attachments = [{"text": clean(a.text_content()), "url": urljoin(BASE, a.get("href"))}
                   for a in art.xpath(".//a[@href]") if ATTACH_RE.search(a.get("href", ""))]
    return {
        "id": meta.get("id"),
        "content": element_text(art),
        "images": images,
        "attachments": attachments,
        "views": int(views) if views.isdigit() else None,
    }


# ── Gộp & lưu ────────────────────────────────────────────────
def sort_key(a: dict):
    return (a.get("date") or "", a.get("id") or 0, a["url"])


def merge(crawled: list[dict], old: dict[str, dict]) -> list[dict]:
    """Bài mới cào đè lên bài cũ cùng URL; bài cũ không thấy lần này vẫn được giữ."""
    by_url = dict(old)
    for a in crawled:
        prev = by_url.get(a["url"], {})
        by_url[a["url"]] = {**prev, **{k: v for k, v in a.items() if v is not None or k not in prev}}
    return sorted(by_url.values(), key=sort_key, reverse=True)


def save(articles: list[dict], out_dir: Path, with_csv: bool) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "cce_news.json.tmp"
    tmp.write_text(json.dumps(articles, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    tmp.replace(out_dir / "cce_news.json")  # ghi nguyên tử, không để lại file dở dang
    if not with_csv:
        return
    cols = ["id", "date", "category", "title", "url", "summary", "content", "views",
            "thumbnail", "images", "attachments"]
    with open(out_dir / "cce_news.csv", "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig để Excel đọc đúng dấu
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for a in articles:
            row = dict(a)
            row["images"] = "\n".join(a.get("images") or [])
            row["attachments"] = "\n".join(x["url"] for x in a.get("attachments") or [])
            w.writerow(row)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows mặc định cp1252 → lỗi khi in tiếng Việt
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap =argparse.ArgumentParser(description="Cào tin tức cce.udn.vn")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="Thư mục ghi cce_news.json")
    ap.add_argument("--max-pages", type=int, default=0, help="Giới hạn số trang danh sách (0 = không giới hạn)")
    ap.add_argument("--full", action="store_true", help="Quét hết mọi trang danh sách (không dừng sớm)")
    ap.add_argument("--no-detail", action="store_true", help="Không vào trang chi tiết bài mới")
    ap.add_argument("--refresh", action="store_true", help="Bỏ dữ liệu cũ, cào lại toàn bộ")
    ap.add_argument("--csv", action="store_true", help="Ghi thêm cce_news.csv")
    ap.add_argument("--delay", type=float, default=0.7, help="Giây nghỉ giữa các request")
    args = ap.parse_args()

    old: dict[str, dict] = {}
    old_file = args.out / "cce_news.json"
    if old_file.exists() and not args.refresh:
        old = {a["url"]: a for a in json.loads(old_file.read_text(encoding="utf-8"))}
    incremental = bool(old) and not args.full

    # 1) Danh sách
    first = fetch(LIST_URL.format(page=1))
    total = last_page(first)
    if args.max_pages:
        total = min(total, args.max_pages)
    print(f"Tổng {total} trang danh sách" + (" (tăng dần)" if incremental else ""))

    crawled, seen, known_streak = [], set(), 0
    for page in range(1, total + 1):
        if page > 1:
            time.sleep(args.delay)
        doc = first if page == 1 else fetch(LIST_URL.format(page=page))
        items = [it for it in parse_list_page(doc) if it["url"] not in seen]
        seen.update(it["url"] for it in items)
        crawled.extend(items)
        n_new = sum(1 for it in items if it["url"] not in old)
        print(f"  trang {page}/{total}: {len(items)} bài, {n_new} mới")
        known_streak = known_streak + 1 if n_new == 0 else 0
        if incremental and known_streak >= STOP_AFTER_KNOWN_PAGES:
            print("  → đã gặp toàn bài cũ, dừng quét danh sách")
            break

    if not crawled:
        # Thường là site đổi giao diện hoặc chặn IP: báo lỗi, KHÔNG ghi đè dữ liệu
        print("Không lấy được bài nào từ trang danh sách – dừng, giữ nguyên dữ liệu cũ.", file=sys.stderr)
        return 1

    # 2) Chi tiết (chỉ bài chưa có nội dung)
    failed = 0
    if not args.no_detail:
        # Bài cũ chưa có nội dung (lần trước lỗi) nhưng lần này không quét tới → thử lại luôn
        crawled.extend(dict(a) for url, a in old.items() if url not in seen and not a.get("content"))
        todo = [a for a in crawled if not (old.get(a["url"]) or {}).get("content")]
        print(f"Cần cào chi tiết {len(todo)} bài")
        for i, a in enumerate(todo, 1):
            try:
                detail = parse_detail(fetch(a["url"]))
            except FetchError as e:
                failed += 1
                print(f"  ! bỏ qua {e}", file=sys.stderr)
                continue
            # Bài cũ vẫn không có nội dung chữ (chỉ ảnh/file) → giữ nguyên, tránh commit vô ích mỗi đêm
            if detail.get("content") or a["url"] not in old:
                a.update(detail)
            print(f"  [{i}/{len(todo)}] {a['date']} {a['title'][:70]}")
            if i % 20 == 0:
                save(merge(crawled, old), args.out, args.csv)  # lưu dần, lỡ dừng giữa chừng vẫn còn dữ liệu
            time.sleep(args.delay)

    articles = merge(crawled, old)
    save(articles, args.out, args.csv)
    n_content = sum(1 for a in articles if a.get("content"))
    n_added = sum(1 for a in crawled if a["url"] not in old)
    print(f"\nXong: {len(articles)} bài ({n_content} có nội dung, {n_added} bài mới, "
          f"{failed} lỗi) → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
