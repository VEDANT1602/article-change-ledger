# Article Change Ledger

**A fetch is not complete until its content revisions and continuation commit together.**

I narrowed article collection to one failure that matters downstream: a page arrives, one article is written, and the process stops. An advance-first cursor skips the rest; overwriting by URL also erases earlier evidence. My approach is **validate → append revisions → commit continuation → admit identical retry**.

The independent SQLite implementation stores visible-text digests and preserves multiple revisions per canonical URL. It refuses changed content under an already committed cursor, missing pages and cursor loops. The [measured report](results/report.md) compares it with an explicit overwrite/advance-first baseline under one injected partial-page failure.


## Recorded result

Across three authored pages, the ledger preserves **5/5 content revisions** with **0 duplicates**, versus **3/5** for the overwrite/advance-first control. The injected partial write rolls back both content and continuation. These are protocol outcomes from a local fixture.

## Reproduce and inspect

Python 3.11, CPU only. No API keys, paid services, provider calls, customer records or external data download.

```bash
python -m venv .venv
# Activate the environment for your shell.
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python run.py --output runs/local
```

`core.py` contains the generator and actual comparison. `data/dataset.json` is the committed original input. `results/decisions.json` preserves the evaluated rows/traces. `results/metrics.json` and `results/report.md` state the measured outcomes. `results/manifest.json` binds core source, input, and output bytes with SHA-256. A fresh run writes to the requested directory and leaves committed results available for comparison.

This is a new independent portfolio experiment. Its results do not establish historical employer/client outcomes, production adoption, or service scale. Read the [data card](docs/data-card.md) and [provenance](docs/provenance.md) before interpreting the numbers.
