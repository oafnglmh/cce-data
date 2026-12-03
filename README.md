# cce-data

Dữ liệu tin tức công khai của [cce.udn.vn](https://cce.udn.vn), tự động cập nhật lúc 00:00 (giờ Việt Nam) mỗi ngày bằng GitHub Actions.

## Dữ liệu

| File | Link |
|---|---|
| Tin tức | `https://raw.githubusercontent.com/oafnglmh/cce-data/main/news/cce_news.json` |

Mỗi bài gồm: `id`, `title`, `url`, `date` (ISO), `date_raw`, `category`, `summary`, `thumbnail`, `content`, `images`, `attachments`, `views`.

## Cào tay

```bash
pip install -r requirements.txt
python scripts/crawl_cce_news.py          # tăng dần: chỉ lấy bài mới
python scripts/crawl_cce_news.py --full   # quét toàn bộ danh sách
python scripts/crawl_cce_news.py --csv    # ghi thêm news/cce_news.csv (không commit)
```

Trên GitHub: tab **Actions → Cào tin tức CCE → Run workflow**.
