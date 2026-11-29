# Testing And Quality Gates

## Backend

```bash
cd backend
pytest
pylint leadgen leads
python manage.py check --deploy
```

Backend coverage is configured in `backend/pytest.ini` with an 80% threshold for
the Django project packages.

## Frontend

```bash
cd leadgen-frontend
npm run lint
npm test
npm run build
```

Frontend coverage thresholds are configured in `vitest.config.js` (statements 80,
branches 70, functions 80, lines 80) using the `istanbul` provider on `jsdom`.
Tests are colocated with their components as `*.test.jsx`, plus a full
integration test for the `Dashboard` view in `src/views/Dashboard.test.jsx` and
route-guard tests for `AuthGate` / `useAuthUser`.

## Historical baseline

| Stack    | Suite            | Result                                   |
| -------- | ---------------- | ---------------------------------------- |
| Backend  | `pytest`         | 25 passed · 82.5% coverage               |
| Backend  | `pylint`         | 10.00/10                                 |
| Frontend | `vitest`         | 87 passed · 84.7% stmts / 88.4% lines    |
| Frontend | `eslint`         | 0 errors                                 |
| Frontend | `next build`     | static export to `out/` succeeds         |

Run a single frontend test file with `npx vitest run <path>`; open the HTML
coverage report from `leadgen-frontend/coverage/lcov-report/index.html`.

## CI

GitHub Actions run:

- Python compile check
- Django deploy check
- Pylint
- Pytest coverage
- ESLint
- Vitest coverage
- Next.js static-export build
- repository hygiene checks

## Company research release validation

The live research/outreach release was validated on 29 November 2026. These are
recorded release results; rerun the checks after changing implementation code.

| Check | Recorded result |
| --- | --- |
| Backend tests | 235 passed, plus 5 subtests; 92.39% coverage |
| Backend Pylint | 10.00/10 |
| Frontend tests | 96 passed; 85.14% statements, 88.77% lines |
| Frontend lint | 0 errors; 3 existing Dashboard console warnings |
| Production frontend build | Next.js static export passed in CI |
| GitHub CI | Backend and frontend checks passed |
| Live authenticated workflow | Import preview/confirmation, company research, competitor search and AI draft preview passed |
| Browser access | Exact-origin CORS preflight passed for the live dashboard |
| Authentication | Unauthenticated research returned 401 |
| Cleanup and sending | Temporary test account/contacts removed; no outreach message approved or sent by the smoke check |

Research tests cover source attribution, public email extraction, robots
exclusions, public-IP pinning, TLS hostname verification, redirect checks, response
size limits and candidate labelling. Prospect tests cover owner isolation,
spreadsheet validation, duplicate imports, permitted recipient selection and
explicit human approval. UI tests cover import confirmation, editable previews,
research without provider credentials and saving without approval.

Run the focused backend checks with:

```bash
cd backend
python -m pytest leads/tests/test_company_research.py leads/tests/test_prospects.py --no-cov
```

If local frontend coverage workers time out on a resource-constrained machine,
run the full suite with fewer workers rather than treating the timeout as a pass:

```bash
cd leadgen-frontend
npm test -- --maxWorkers=2 --testTimeout=20000
```

The live checks exercised public website/search reads and one AI draft generation.
They did not verify actual email delivery. Delivery testing requires a controlled
recipient and a separate, intentional send.
