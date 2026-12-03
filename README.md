# cce-data

Dữ liệu tin tức công khai của [cce.udn.vn](https://cce.udn.vn), tự động cập nhật lúc 00:00 (giờ Việt Nam) mỗi ngày.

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

## Tự động hằng đêm

cce.udn.vn chặn IP máy chủ GitHub (request treo tới timeout), nên việc cào chạy bằng
**Windows Task Scheduler** trên máy có IP Việt Nam, không chạy trên GitHub Actions.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_task.ps1   # đăng ký task (chạy lại để cập nhật)
Start-ScheduledTask "CCE - Cao tin tuc"                              # chạy thử ngay
Get-Content logs\nightly.log -Tail 30 -Encoding UTF8                 # xem log
Unregister-ScheduledTask "CCE - Cao tin tuc"                         # gỡ
```

- Chạy lúc 00:00; nếu máy tắt lúc đó thì chạy bù ngay khi mở máy.
- Lỗi thì tự thử lại tối đa 3 lần, cách 10 phút.
- Không có tin mới thì không commit.

Workflow trên GitHub Actions vẫn giữ để chạy tay khi cần thử.
