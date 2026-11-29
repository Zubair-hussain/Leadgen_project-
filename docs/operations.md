# Operations

## Runtime Services

- Django API: `backend`
- Celery worker: `celery_worker`
- Celery beat: `celery_beat`
- PostgreSQL: `db`
- Redis: `redis`
- React static frontend: `frontend`

## Lead Generation

In development, `LEADGEN_SYNC_REQUESTS=True` keeps generation synchronous for easier debugging.

In production, set `LEADGEN_SYNC_REQUESTS=False`. The API returns a Celery task id and workers process generation outside the web request.

## Logs

Runtime logs must stay outside git. Use container logs or a centralized logging platform.

## Backups

Back up PostgreSQL volumes before schema migrations or production upgrades.

## Live company research and outreach

The current hosted dashboard is
[LeadGen](https://leadgen-project-spxn-six.vercel.app/dashboard/).
The API health endpoint is
[`/api/health/`](https://leadgen-backend-nu.vercel.app/api/health/).
The user workflow and figure are in [prospect-quick-start.md](prospect-quick-start.md).

### Deployment checklist

1. Run the relevant checks in [testing.md](testing.md) and commit each changed
   file separately with a descriptive message.
2. Install the backend requirements and apply `python manage.py migrate` to the
   intended production database. The Prospect table was introduced by
   `leads.0009_prospect`; built-in website reports reuse its existing JSON storage.
3. Deploy the backend and dashboard to their existing Vercel projects. The
   dashboard has Git integration with this repository. The backend project has a
   separate Git connection: a push here alone is not proof that its API deployed.
   Verify the actual backend release and source revision.
4. Keep the backend's native Django routing. Do not restore the old catch-all
   rewrite to `/api/index`: current Vercel runtimes apply the destination as the
   application path, causing otherwise valid API routes to return 404.
5. Check production `CORS_ALLOWED_ORIGINS` includes the exact dashboard origin.
   The current public origin is `https://leadgen-project-spxn-six.vercel.app`.
   Preserve other intended origins when updating the list. Runtime environment
   changes need a new deployment before they affect the live application.
6. Verify health, browser preflight, authenticated research/import and an AI draft
   preview. Check that unauthenticated research is rejected. Use temporary test
   data, remove it afterwards, and do not approve or send messages during a smoke
   check. Existing cron jobs can batch saved drafts, so use preview-only drafting.

### Configuration and runtime limits

- Public website research and public competitor discovery need no new API key.
- Gemini powers AI drafts; optional Apollo powers additional person enrichment.
- Website requests run synchronously with bounded page counts, sizes and network
  timeouts. Prospect endpoints have a 30 requests/minute per-user throttle.
- Provider status in the UI reports configured credentials, not account health.
- Imported drafts require explicit approval even when separate autopilot features
  are enabled. Confirm the existing dry-run/live mode before approving anything.
- Keep local `.env` variants and socket/runtime files out of deployment uploads.
  If a Windows uploader cannot inspect a local `gunicorn.ctl` socket, package a
  clean copy of tracked source; do not delete a running service's socket to deploy.

### Diagnosing failures

| Symptom | Check |
| --- | --- |
| Every API route returns 404 after deploy | Native Django routing and legacy catch-all rewrites |
| API works directly but fails in the browser | CORS preflight from the exact live dashboard origin |
| API returns 401 | Google sign-in and Firebase-to-JWT exchange; do not make endpoints public |
| Import or report persistence fails | Production database connection and applied migrations |
| Website returns no research | Domain, robots exclusions, bot restrictions, page size and readable HTML |
| Competitor search returns no candidates | Public search availability and query specificity |
| Draft generation returns 503 | Gemini configuration, selected model and upstream availability |
| Approved message remains queued | Existing sender setup, dry-run mode, scheduler, send limits and send window |

Record release IDs, commit revisions and check results without recording tokens,
private contact records or provider credentials.
