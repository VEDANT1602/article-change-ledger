# Development and conceptual reference

Developed for Vedant Thaker with AI implementation assistance. The problem framing follows Vedant's decision-first approach: define the narrower question, expose the usual failure, implement a boundary, measure it, and state the next decision.

The conceptual starting point is **Article Scraper**, entry 02 in [AI Project Gallery](https://github.com/KalyanM45/AI-Project-Gallery/blob/04a210263e266c68f8c44546c1007fd8bd85ade1/README.md). The inspected [source README](https://github.com/KalyanM45/Article-Web-Scraping/blob/11b0faba69f22d9c740861e9bb284b890a0ebaad/README.md) is pinned to `11b0faba69f22d9c740861e9bb284b890a0ebaad`. Upstream repository license metadata: `GPL-3.0`. The gallery root has no license file.

Only the topic informed this project. Source code, README wording, data, weights, assets and reported results were not copied or executed. The implementation, fixtures and experiment are original and MIT licensed here. This is not a fork, replacement, endorsement or relicensing of the upstream repository.

Independent redesign: Use original local HTTP-shaped response fixtures and HTML snapshots. Preserve canonical URL, fetch time, published time, content hash and checkpoint. Append revisions transactionally; deduplicate retries and refuse to advance a cursor over failed pages.

The new public work demonstrates present methods. It does not verify career dates, client engagements, historical resume figures or adoption.
