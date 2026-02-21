
Finalizing the integration of the Plusval.com.do scraper using a static approach (Requests + BeautifulSoup) to bypass Playwright instability.

## User Review Required

> [!IMPORTANT]
> I have switched from Playwright (browser automation) to `requests` + `BeautifulSoup` (static HTML parsing) for the Plusval scraper.
> **Reason:** The Playwright environment was unstable and crashing. Plusval's property pages appear to be statically renderable, which makes this approach faster and more robust.

- [x] **Switch to Static Scraper**: Rewrote `scrapers/sites/plusval.py` to use `requests`.
- [ ] **Verify Extraction**: Confirm that property details (Price, Location, Beds, etc.) are correctly extracted from the static HTML.
- [ ] **Data Model Alignment**: Ensured field names (`source_id`, `parking_spots`, etc.) match the database `Property` model.
- [ ] **Integration Test**: Run `python main.py --update plusval` to confirm end-to-end functionality.

## Proposed Plan

1.  **Test Static Scraper**: Execute the newly written `plusval.py` via `main.py`.
2.  **Debug & Refine**: Analyze logs. If selectors fail (e.g., getting "0" for beds), adjust CSS selectors for `BeautifulSoup`.
3.  **Final Verification**: Ensure data is saving to the SQLite database correctly.
4.  **Clarification on "Mudate"**: Address the user's question (likely regarding the `update all` process or import context).

## Verification Plan

### Automated Tests
- Run: `python main.py --update plusval --pages 1 --headless`
- Check logs for "Successfully scraped" and database stats.

### Manual Verification
- User can check `data/real_estate.db` or use the CLI `--stats` command to see the Plusval count increase.
