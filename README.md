# Article Change Ledger

Suppose a crawler saves the first article on page two and stops before saving the rest. On restart, the cursor has to point to the first page that still needs work. Advancing it too soon silently drops articles. A second problem appears when an article changes at a URL the crawler already knows.

The [SQLite ledger](core.py) writes content revisions and the next cursor in one transaction. It retains visible-text digests for each canonical URL. Styling part of a word with inline markup preserves its digest. Replaying an identical page is safe. Conflicting content under a committed cursor, a missing page or a cursor loop stops ingestion.

In the three-page [input fixture](data/dataset.json), five distinct revisions should survive an interrupted fetch. The ledger kept all five with zero duplicates. The advance-first, overwrite-by-URL control retained three. These counts describe the injected failure in this local fixture. [Decision trace](results/decisions.json) · [Counts](results/metrics.json)

The most revealing [regression test](tests/test_contracts.py#L31) is `test_partial_page_rolls_back_content_and_cursor`. It inspects the database after the failed write, before retrying the page.

## Retry the interruption

Python 3.11 and its built-in SQLite module are sufficient.

```bash
python -m unittest discover -s tests -v
python run.py --output runs/local
```

[Data card](docs/data-card.md) · [Run manifest](results/manifest.json) · [Source and contribution notes](docs/provenance.md)
