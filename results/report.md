# Article ingestion decision

Topic: content ingestion. Decision: preserve every observed content revision across a failed page and a retry.

The advance-first baseline moves its continuation before all article writes finish and overwrites older content. My implementation validates a page, commits its revisions and continuation in one SQLite transaction, then accepts retries only when the committed page digest agrees.

The original three-page fixture contains 5 distinct URL/content revisions. The baseline retains 3; the transactional ledger retains 5 with 0 duplicates. The injected partial page leaves the continuation unchanged and can be replayed. Raw revisions and rollback trace are in decisions.json.

This is an orderly local transaction-failure simulation, not a network crawler or killed-process durability benchmark. HTML extraction is intentionally small; script/style text is ignored, but boilerplate discovery and dynamic pages remain unsolved. Next, I would test a real API's cursor and rate-limit semantics against recorded authorized responses.
