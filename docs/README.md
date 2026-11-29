# Project Documentation

This folder is the operating handbook for the lead generation project.

## Start with the live research workflow

- [Your first research and outreach run](prospect-quick-start.md): what to prepare,
  how drafts work, and the checks to complete before approving an email.
- [Company research and spreadsheet outreach](prospect-outreach.md): capabilities,
  data limitations, configuration and API endpoints.
- [Workflow figure](diagrams/prospect-outreach-workflow.svg): research, draft,
  review, approval and controlled sending.
- [Spreadsheet template](examples/prospect-import-template.csv): replace the sample
  row with your own contacts before uploading.

Built-in website research and public competitor discovery require no Similarweb
or Apollo key. AI drafting uses the existing Gemini configuration; Apollo contact
enrichment remains optional.

## Technical handbook

- `architecture.md`: system architecture, diagrams, tech stack, deployment topology.
- `infrastructure.md`: containers, networking, build vs run-time config, Docker commands.
- `wireframes.md`: wireframes (SVG) for every primary screen.
- `diagrams/`: source SVGs for architecture, infrastructure, and wireframes.
- `onboarding.md`: local setup and developer workflow.
- `admin-and-keys.md`: every API key/env var in one table, and how to open the admin panel.
- `security.md`: security model, secrets, JWT auth flow, CORS, deployment guardrails.
- `testing.md`: how tests, linting, coverage, and CI checks are expected to run.
- `operations.md`: runtime services, Celery, Docker, and incident notes.
- `nextjs-migration-plan.md`: record of the Vite → Next.js migration.

Evidence notes live in [records/evidences](../records/evidences/README.md).
Current research-release validation results are recorded in [testing.md](testing.md).

## For reviewers

Start with `architecture.md` for the big picture, `wireframes.md` for the UX,
and `security.md` for the authentication model. `testing.md` shows the quality
gates and current coverage baseline.
