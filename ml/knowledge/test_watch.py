from ml.knowledge.watch import database, ingest, reserve, run


def test_quota_survives_restart_and_rotates_sources(tmp_path):
    path = tmp_path / "watch.db"
    urls = ["https://a.test", "https://b.test"]
    db = database(path)
    assert reserve(db, urls, 1, 2, "2026-11-01") == urls[0]
    db.close()
    db = database(path)
    assert reserve(db, urls, 1, 2, "2026-11-01") is None
    assert reserve(db, urls, 1, 2, "2026-11-02") == urls[1]
    assert reserve(db, urls, 1, 2, "2026-11-03") is None
    assert reserve(db, urls, 1, 2, "2026-12-01") == urls[0]
    db.close()


def test_repeated_content_creates_no_new_signal(tmp_path):
    db = database(tmp_path / "watch.db")
    page = "Thông báo về việc mạo danh người thân để yêu cầu gửi tiền vào một tài khoản khác. " * 3
    for date in ("2026-11-01", "2026-11-02"):
        ingest(db, "https://demo.test/page", page, date)
    assert db.execute("SELECT count(*),min(at) FROM signals").fetchone() == (1, "2026-11-01")
    ingest(db, "https://demo.test/page", page + "Người nhận được yêu cầu quét mã QR để hoàn tiền.", "2026-11-03")
    assert db.execute("SELECT count(*) FROM signals").fetchone() == (2,)
    db.close()


def test_offline_runs_without_key_or_network(tmp_path, monkeypatch):
    from ml.knowledge import crawl_watercrawl
    monkeypatch.delenv("WATERCRAWL_API_KEY", raising=False)
    monkeypatch.setattr(crawl_watercrawl, "OUT", tmp_path)
    monkeypatch.setattr(crawl_watercrawl, "allowed", lambda url: 1 / 0)
    assert run(tmp_path) == 0
    assert (tmp_path / "ideas.json").exists()


def test_scheduled_cycle_writes_report_and_stops_at_quota(tmp_path, monkeypatch):
    import json
    import watercrawl
    from ml.knowledge import crawl_watercrawl

    calls = []
    class Client:
        def __init__(self, *args, **kwargs):
            pass

        def create_crawl_request(self, **kwargs):
            calls.append(kwargs)
            return {"uuid": "mock"}

        def monitor_crawl_request(self, job, download):
            yield {"type": "result", "data": {"result": {"markdown": "A dispute can follow a payment refund. " * 5}}}

    monkeypatch.setattr(watercrawl, "WaterCrawlAPIClient", Client)
    monkeypatch.setattr(crawl_watercrawl, "allowed", lambda url: True)
    monkeypatch.setattr(crawl_watercrawl, "OUT", tmp_path)
    monkeypatch.setenv("WATERCRAWL_API_KEY", "test")
    assert run(tmp_path, 1, 2) == run(tmp_path, 1, 2) == 0
    assert len(calls) == 1 and calls[0]["spider_options"]["page_limit"] == 1
    report = json.loads((tmp_path / "ideas.json").read_text(encoding="utf-8"))
    assert report["signals"][0]["source"] == calls[0]["url"]
