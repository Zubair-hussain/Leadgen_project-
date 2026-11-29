# Spreadsheet prospect outreach

Open Dashboard → Outreach → LinkedIn spreadsheet outreach.

1. Upload `.xlsx` or UTF-8 `.csv` with `linkedin_url`. Optional columns: `name`,
   `title`, `company`, `website`, `email`, `country` (two-letter country code).
   Preview validates profiles and removes duplicates; confirm saves contacts.
   Limits: 500 rows, 5 MB compressed / 30 MB expanded workbook.
2. Enrich each contact through Apollo. This can consume credits. Names, roles,
   company, industry, employee count, email and provider email status are stored
   separately from uploaded data. No match does not invent contact information.
3. Research traffic through Similarweb for a company website. Results are
   worldwide monthly visit estimates, dated and attributed, with a two-month
   reporting lag. Missing coverage is shown without fabricated values.
4. Enter your sender identity and offer; generate a draft. Gemini uses only the
   supplied and provider facts. Edit the subject and message before saving.
   Generation itself does not persist a message, notify anyone, or send email.
5. Saving checks email syntax, MX records and the owner's suppression list.
   Domain checks do not prove a mailbox exists. Apollo's email status is shown
   separately; uploaded emails are never labelled verified automatically.
6. Saved drafts appear in the existing Messages list. Review and explicitly
   approve them there. Imported drafts cannot pass the automatic batch approval
   policy. Existing sending limits, business hours, regional checks, unsubscribe,
   reply and bounce handling still apply. Include a country for regional checks.

## Backend setup

Install `backend/requirements.txt`, then run `python manage.py migrate`.
Set server-side `APOLLO_API_KEY`, `SIMILARWEB_API_KEY`, `GEMINI_API_KEY`, and the
existing `GEMINI_MODEL` and mailbox configuration. Never put API keys in the
spreadsheet or frontend. The panel reports configured keys, not account health.
An account with suitable API access and credits is required for each provider.
Production sending also needs the existing queue worker/cron and sender setup.

No LinkedIn password, browser cookies or direct profile scraping are used.
No provider calls or real outreach emails are made by the automated tests.

## API

All endpoints require the existing authentication and are owner scoped.
Prospecting operations have a per-user 30 requests/minute throttle.

- `GET /api/prospects/`: most recent 500 contacts and provider configuration flags.
- `POST /api/prospects/` with multipart `file`: preview only.
- `POST /api/prospects/` with JSON `rows`: validate and confirm import.
- `POST /api/prospects/{id}/enrich/`: Apollo contact enrichment.
- `POST /api/prospects/{id}/research/`: Similarweb traffic lookup.
- `POST /api/prospects/{id}/draft/` with `offer`, `sender`: editable AI preview.
- `POST /api/prospects/{id}/save-draft/` with `subject`, `body`: save once into
  the existing outreach queue as a draft. A second save returns 409.

This adds contact enrichment and monthly traffic insights, not every Apollo or
Similarweb feature. Competitor discovery and traffic-source breakdowns remain
outside this implementation.

Provider contracts: [Apollo people enrichment](https://docs.apollo.io/reference/people-enrichment)
and [Similarweb total visits](https://developers.similarweb.com/reference/visits).
