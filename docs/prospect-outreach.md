# Company research and spreadsheet outreach

Open Dashboard > Outreach > Company research and spreadsheet outreach.

Start with the [user checklist and first-run guide](prospect-quick-start.md),
or download the [spreadsheet template](examples/prospect-import-template.csv).
Replace its placeholder row before importing any contacts.

![Research, draft review and approval workflow](diagrams/prospect-outreach-workflow.svg)

*Figure 1. Website research can be used directly; imported contact drafts move
through review and explicit approval before the existing queue can send them.*

## Functionality at a glance

| Function | Input | Result | Dependency |
| --- | --- | --- | --- |
| Direct company research | Public website URL | Sourced website observations | Built-in crawler |
| Contact import | LinkedIn URLs in CSV/XLSX | Validated, owner-scoped contacts | No LinkedIn login |
| Contact research | Company website beside an imported contact | Saved report and published emails | Built-in crawler |
| Competitor discovery | Website plus category/service query | Sourced candidates to review | Public search; availability varies |
| Personalized draft | Sender, offer and recipient facts | Editable subject and body | Existing Gemini configuration |
| Recipient selection | Imported, enriched or discovered email | Address for the reviewed draft | Syntax, MX and suppression checks |
| Draft approval and queue | Saved draft and explicit approval | Controlled sending through existing transport | Configured sender and scheduler |
| Additional contact enrichment | LinkedIn profile URL | Provider-matched person/company details | Optional Apollo key and access |

Public research does not provide reliable visitor counts, audience demographics,
traffic channels, private personal emails or verified revenue. Uploaded facts,
published observations, inferred signals and search candidates have different
levels of certainty and must be reviewed accordingly.

## Built-in research

Enter a company website and select **Analyze company website**. No Similarweb,
Apollo, or search API key is required. The app reads the public homepage and up
to two contact, about or services pages. Reports include:

- Page titles, descriptions, service headings and inferred industry signals.
- Published business email addresses, each linked to its source page.
- Company social profiles and observable technology signals.
- Basic SEO observations and HTTPS / security-header checks.
- Source URLs, excerpts, timestamps and incomplete-page warnings.

Enter a service or product category to find potential competitors using public
search. Results are sourced candidates requiring review, not verified market
competitors. Public search may restrict automated access; a blocked or empty
response shows an availability message, never invented competitors.

Visitor counts, traffic channels, audience demographics, revenue and private
personal emails cannot be established from a public company page. Those values
remain unavailable. A page-fetch duration is not an audience or speed score.
JavaScript-only, login-protected or bot-blocked sites may provide little data.
The crawler respects readable robots exclusions and never bypasses access gates.

## Spreadsheet outreach

1. Upload `.xlsx` or UTF-8 `.csv` with a `linkedin_url` column. Optional columns:
   `name`, `title`, `company`, `website`, `email`, `country` (two-letter code).
   Limits: 500 rows, 5 MB file / 30 MB expanded workbook. Preview validates the
   profiles, then confirmation saves contacts without emailing anyone.
2. Enter or correct a company website beside each contact and select **Research
   company**. The report is saved with that prospect and is used in its drafts.
   A LinkedIn profile URL alone does not establish the person's company website.
3. Optional: connect Apollo to enrich names, roles, companies and contact emails.
   This integration can consume credits; it is not required for website research.
4. Enter your sender name/business and offer; generate an individual AI draft.
   Review the facts, edit subject and message, and choose a recipient address.
   A published company email may be a shared inbox rather than the named person.
5. Save the reviewed draft. The backend accepts only imported, enriched or
   publicly discovered email addresses, checks syntax/MX and suppressions, and
   prevents duplicate saves. Domain checks do not prove the mailbox exists.
6. Review and explicitly approve in Messages below. Imported drafts cannot be
   automatically approved by the batch policy. Existing sender limits, business
   hours, regional checks, unsubscribe, reply and bounce handling still apply.

## Configuration and API

Install `backend/requirements.txt` and run `python manage.py migrate`.
Website research needs no new API credentials. AI drafting uses the existing
server-side `GEMINI_API_KEY` / `GEMINI_MODEL`; Apollo is optional (`APOLLO_API_KEY`).
Live sending uses the existing mailbox and queue/cron setup. Never put credentials
in spreadsheets or browser code. API operations are authenticated, owner scoped
and limited to 30 requests/minute per user.

- `POST /api/prospects/research/` with `website`: standalone company report.
  Add `query` to run competitor discovery instead.
- `GET /api/prospects/`: latest 500 contacts and capability flags.
- `POST /api/prospects/` with multipart `file`: preview only; JSON `rows`: import.
- `POST /api/prospects/{id}/research/` with optional `website`: saved company report.
- `POST /api/prospects/{id}/competitors/` with `query`: saved competitor candidates.
- `POST /api/prospects/{id}/enrich/`: optional Apollo enrichment.
- `POST /api/prospects/{id}/draft/` with `offer`, `sender`: editable AI preview.
- `POST /api/prospects/{id}/save-draft/` with `subject`, `body`, optional `to_email`:
  save as draft, without approving or sending it.

Outbound requests reject private/reserved addresses and unsafe URLs, pin
connections to validated public IPs while retaining TLS hostname verification,
revalidate redirects, and bound response sizes, page counts and timeouts.

The existing `traffic` JSON field now stores built-in website reports; no
additional migration is needed for this revision. Old Similarweb reports are not
shown as built-in research. Automated tests use mocked sites and providers;
live smoke checks must never send outreach emails.
