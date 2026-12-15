# insthriffy

A quiet feed of new drops from my favourite Instagram thrift stores. Add it to the iPhone Home Screen from Safari (Share → Add to Home Screen).

- **Stores:** edit `stores.txt` (one handle or profile link per line).
- **How often / how many posts:** `config.json` and the `cron` lines in `.github/workflows/feed.yml`.
- **Tagging rules:** `scripts/tagger.py` (keywords for size, category, price, sold/hold).
- **Run now:** Actions → Update feed → Run workflow.

Posts are fetched twice a day by an Apify scraper using the free monthly credit, tagged from captions, and published to GitHub Pages. Feed data lives on the `data` branch with no history, so the repo stays small.
