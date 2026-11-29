# Your first company research and outreach run

Open the [live dashboard](https://leadgen-project-spxn-six.vercel.app/dashboard/),
sign in with Google, and select **Outreach**.

![Company research and reviewed email workflow](diagrams/prospect-outreach-workflow.svg)

*Figure 1. The workflow diagram shows where you review facts and approve sending.
It is an illustration of the application flow, not a screenshot.*

## What you need to provide

| Item | What to enter | Why it matters |
| --- | --- | --- |
| Contact spreadsheet | Excel `.xlsx` or UTF-8 `.csv` | Imports the people you want to research |
| LinkedIn profile URL | A real `https://www.linkedin.com/in/...` URL per row | Required contact identifier; does not grant LinkedIn access |
| Company website | The prospect's actual business website | Enables built-in research and public email discovery |
| Recipient country | Two-letter code such as `US` or `GB`, based on the actual recipient | Used by existing regional sending checks |
| Sender identity | Your name and business | Gives the draft an accurate sender |
| Your offer | What you do, who it helps, and what reply you want | Guides the personalized email |

You do not need a Similarweb account or your LinkedIn password. Apollo is an
optional enrichment source. The deployed app already has AI drafting configured.
Public research may find a shared business inbox; it cannot guarantee a private
personal email from a LinkedIn URL.

## 1. Try research before importing

1. In **Company website to analyze**, enter a public company URL.
2. Select **Analyze company website** and review the report and source links.
3. Enter a category under **Competitor category or service**, then select **Find
   potential competitors**. Confirm that each candidate is relevant yourself.

Standalone reports are for exploration in the current panel. To attach research
to a prospect and use it in a draft, use **Research company** on an imported row.

## 2. Prepare and import contacts

Download the [CSV template](examples/prospect-import-template.csv), open it in
Excel, and replace the entire sample row with real contact details. The profile
and `company.example` domain are placeholders. Leave unknown emails blank rather
than guessing an address; leave the country blank until you know it.

Keep the headers unchanged. Optional columns are `name`, `title`, `company`,
`website`, `email`, and `country`. Save as `.xlsx` or UTF-8 CSV.

Upload a small first batch, review the preview and skipped-row messages, then
select **Confirm import**. Limits are 500 rows, 5 MB per upload and 30 MB expanded
workbook size. Existing profiles are skipped, rather than updated by reimport.

## 3. Research and draft

1. Check the company website beside the imported contact; correct it if needed.
2. Select **Research company** and inspect the sourced details and public emails.
3. Enter **Your name and business** and **Your offer and call to action**.
4. Select **Generate draft**. Check the wording, choose a recipient email and edit
   the subject and body. Do not assume a shared inbox belongs to the named person.
5. Select **Save reviewed draft**. This saves a draft in **Messages**; it does not
   approve the message or send it.

An offer can be as simple as: "I design websites for independent dental clinics.
Offer a brief call to discuss appointment booking. Ask whether they want an
example. Do not claim I have already audited their site."

## 4. Before you approve sending

- [ ] The contact, company, website and recipient country are accurate.
- [ ] The selected address is appropriate for your offer.
- [ ] Every claim in the email is supported by the sources or facts you supplied.
- [ ] Your sender identity, postal address and opt-out details are accurate.
- [ ] **Sending status** shows the intended mailbox and sending mode.
- [ ] You have resolved any recipient, suppression or regional-check warnings.

Select **Approve** only when ready. The existing queue sends within its configured
limits and send window. A dry-run result is a simulation; inspect Sending status
before expecting delivery. This documentation update does not change the existing
sending mode, schedules or provider accounts.

## If something is missing

| What you see | What to do |
| --- | --- |
| No public email found | Check the company's public contact page and use an address it publishes. You can supply an email in your initial spreadsheet; optional Apollo may find additional contacts. Do not invent addresses. |
| Website cannot be read | Check the URL. A bot-blocked, login-only, oversized or JavaScript-only site may provide no usable report. |
| No competitor candidates | Try a more specific service/category or retry later. Public search can be rate limited. |
| AI drafting unavailable | Retry once; the operator can check the Gemini key/model and service availability. Research reports remain independent of AI. |
| Save blocked by email checks | Correct the original contact information or select a valid discovered address. MX checks validate the domain, not the individual inbox. |
| Approval blocked | Read the reported reason. Unknown country, suppressed recipient or missing sender configuration must be resolved before sending. |
| Already saved | Review the existing message in Messages; repeated save requests are blocked. |

For the feature/API reference, see [prospect-outreach.md](prospect-outreach.md).
For deployment and browser-access issues, see [operations.md](operations.md).
