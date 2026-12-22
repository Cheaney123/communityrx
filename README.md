# CommunityRx

Patient-facing community resources page for the Sutter Sync Heart Health Program.
Patients choose their county (San Mateo, Santa Clara or Sacramento) to see local help
with food, rides, energy bills, older adult services and emotional health.

- Single static page: `index.html`
- Deep links open a county directly: `#san-mateo`, `#santa-clara`, `#sacramento`
- Hosted on Cloudflare Pages

Phone numbers were checked in December 2026. Recheck them before each newsletter.

## County resources (23 counties)

County and statewide lists come from the staff SDOH resources app
(github.com/Cheaney123/SDOHresources). Only patient-facing fields are shown:
the plain-language summary, phone numbers and links. Staff fields (referral
steps, notes, Z-codes, verification flags) are never published here.

To refresh after the SDOH app's data changes:

1. Copy `data/resources.json` from SDOHresources to `data/sdoh_resources.json` here.
2. Run `python3 scripts/build_counties.py`.
3. Commit and push. Cloudflare redeploys automatically.

Each county has its own link for QR codes, for example `/#yolo` or `/#santa-barbara`.

## Checking the information (every 2 days)

1. **Data check:** `python3 scripts/check_data.py` (offline: phone buttons match the text, links are https, no staff wording).
2. **Link check:** GitHub Actions runs `scripts/linkcheck.py` every 2 days and saves the report to the `reports` branch (`link-report.md`).
3. **Source check:** a scheduled Claude task re-confirms each phone number and program against the agency's own website.

Nothing changes on the live site until Catherine confirms the proposed updates.
