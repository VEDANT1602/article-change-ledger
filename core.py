"""Transactional article revision ingestion over original local page fixtures."""
import hashlib
from html.parser import HTMLParser
import json
import sqlite3
from urllib.parse import urlsplit, urlunsplit


def canonical_url(value):
    if not isinstance(value, str):
        raise ValueError("URL must be text")
    u = urlsplit(value)
    if u.scheme not in {"http", "https"} or not u.hostname or u.username or u.password:
        raise ValueError("absolute HTTP URL without credentials required")
    return urlunsplit((u.scheme, u.netloc.lower(), u.path or "/", u.query, ""))


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def article_record(article):
    if not isinstance(article, dict) or not isinstance(article.get("html"), str):
        raise ValueError("article HTML is required")
    url = canonical_url(article["url"])
    published = article["published_at"]
    if isinstance(published, bool) or not isinstance(published, int) or published < 0:
        raise ValueError("published_at must be nonnegative integer fixture time")
    parser = TextParser()
    parser.feed(article["html"])
    content = " ".join(" ".join(parser.parts).split())
    if not content:
        raise ValueError("article has no visible text")
    return url, hashlib.sha256(content.encode()).hexdigest(), content, published


class Ledger:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(str(path), isolation_level=None)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY, cursor TEXT);
        INSERT OR IGNORE INTO state VALUES(1,'start');
        CREATE TABLE IF NOT EXISTS pages(cursor TEXT PRIMARY KEY, digest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS revisions(url TEXT, digest TEXT, content TEXT, published INTEGER,
          observed INTEGER, PRIMARY KEY(url,digest));
        """)

    def close(self):
        self.db.close()

    @property
    def cursor(self):
        return self.db.execute("SELECT cursor FROM state WHERE id=1").fetchone()[0]

    def ingest(self, page, fail_after=None):
        if not isinstance(page, dict) or page.get("status") != 200:
            raise ValueError("successful complete page required")
        cursor = page["cursor"]
        after = page["next_cursor"]
        if not isinstance(cursor, str) or not cursor or (after is not None and (not isinstance(after, str) or not after)):
            raise ValueError("invalid page cursor")
        if not isinstance(page["observed_at"], int) or isinstance(page["observed_at"], bool) or page["observed_at"] < 0:
            raise ValueError("invalid observation time")
        if not isinstance(page["articles"], list):
            raise ValueError("article list required")
        digest = hashlib.sha256(json.dumps(page, sort_keys=True, allow_nan=False).encode()).hexdigest()
        records = [article_record(a) for a in page["articles"]]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            seen = self.db.execute("SELECT digest FROM pages WHERE cursor=?", (cursor,)).fetchone()
            if seen:
                if seen[0] != digest:
                    raise ValueError("committed cursor reused with different page bytes")
                self.db.execute("COMMIT")
                return False
            if cursor != self.cursor:
                raise ValueError("page does not match committed continuation cursor")
            if after == cursor or (after is not None and self.db.execute("SELECT 1 FROM pages WHERE cursor=?", (after,)).fetchone()):
                raise ValueError("pagination cycle")
            for i, (url, content_hash, content, published) in enumerate(records, 1):
                self.db.execute("INSERT OR IGNORE INTO revisions VALUES(?,?,?,?,?)",
                                (url, content_hash, content, published, page["observed_at"]))
                if fail_after == i:
                    raise RuntimeError("injected page write failure")
            self.db.execute("INSERT INTO pages VALUES(?,?)", (cursor, digest))
            self.db.execute("UPDATE state SET cursor=? WHERE id=1", (after,))
            self.db.execute("COMMIT")
            return True
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def revisions(self):
        return [dict(zip(["url", "digest", "content", "published_at", "observed_at"], row))
                for row in self.db.execute("SELECT * FROM revisions ORDER BY url,observed,digest")]


def generate():
    def article(name, body):
        return {"url": f"https://fictional.example/articles/{name}#intro", "published_at": 10,
                "html": f"<h1>{name}</h1><p>{body}</p><script>tracking noise</script>"}
    return {"pages": [
        {"cursor": "start", "next_cursor": "p2", "observed_at": 100, "status": 200,
         "articles": [article("a", "Initial capacity plan."), article("b", "Queue snapshot.")]},
        {"cursor": "p2", "next_cursor": "p3", "observed_at": 200, "status": 200,
         "articles": [article("a", "Revised capacity plan."), article("c", "New store constraint.")]},
        {"cursor": "p3", "next_cursor": None, "observed_at": 300, "status": 200,
         "articles": [article("d", "Final planning note.")]}
    ], "fault": {"page_index": 1, "after_article": 1}}


def experiment(data):
    pages = data["pages"]
    expected = {(r[0], r[1]) for p in pages for r in map(article_record, p["articles"])}
    # Baseline advances first and retains only the latest article per URL.
    naive = {}
    trace = []
    for index, page in enumerate(pages):
        for i, article in enumerate(page["articles"], 1):
            record = article_record(article)
            naive[record[0]] = record[1]
            if index == data["fault"]["page_index"] and i == data["fault"]["after_article"]:
                trace.append({"baseline": "advance-first", "skipped_after_failure": page["next_cursor"]})
                break
    ledger = Ledger()
    try:
        for index, page in enumerate(pages):
            if index == data["fault"]["page_index"]:
                before = ledger.cursor
                try:
                    ledger.ingest(page, fail_after=data["fault"]["after_article"])
                except RuntimeError:
                    trace.append({"guarded": "rolled_back", "cursor_before": before, "cursor_after": ledger.cursor})
            ledger.ingest(page)
        ledger.ingest(pages[0])  # A repeated already committed response is idempotent.
        rows = ledger.revisions()
        metrics = {"original_pages": len(pages), "expected_distinct_revisions": len(expected),
                   "baseline_retained_revisions": len(set(naive.items()) & expected),
                   "guarded_retained_revisions": len(rows), "guarded_duplicate_revisions": len(rows) - len({(r['url'], r['digest']) for r in rows}),
                   "guarded_final_cursor": ledger.cursor, "calls_external_network": 0}
    finally:
        ledger.close()
    report = f"""# Article ingestion decision

Topic: content ingestion. Decision: preserve every observed content revision across a failed page and a retry.

The advance-first baseline moves its continuation before all article writes finish and overwrites older content. My implementation validates a page, commits its revisions and continuation in one SQLite transaction, then accepts retries only when the committed page digest agrees.

The original three-page fixture contains {len(expected)} distinct URL/content revisions. The baseline retains {metrics['baseline_retained_revisions']}; the transactional ledger retains {metrics['guarded_retained_revisions']} with {metrics['guarded_duplicate_revisions']} duplicates. The injected partial page leaves the continuation unchanged and can be replayed. Raw revisions and rollback trace are in decisions.json.

This is an orderly local transaction-failure simulation, not a network crawler or killed-process durability benchmark. HTML extraction is intentionally small; script/style text is ignored, but boilerplate discovery and dynamic pages remain unsolved. Next, I would test a real API's cursor and rate-limit semantics against recorded authorized responses.
"""
    return metrics, {"revisions": rows, "trace": trace, "baseline_current": naive}, None, report
