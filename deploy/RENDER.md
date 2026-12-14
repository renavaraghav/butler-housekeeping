# Render Free deployment

Run one Free Render web service for the React build and FastAPI, with a new Free Render Postgres database in the same region. Use the internal database connection URL. Render's application filesystem is ephemeral, and its Free Postgres database expires after 30 days. Set up the database close enough to the review window that it lasts for the full two weeks. See [Render Free limits](https://render.com/docs/free).

Create a **Web Service** from the public GitHub repository. Select **Docker** and **Free**. The Dockerfile builds the React app and packages FastAPI and its Python dependencies. Keep local databases, model weights, environment files and API tokens out of the repository and image. See [Render's public repository deployment options](https://render.com/docs/web-services).

Set the following in the Render service's environment.

| Variable | Value |
| --- | --- |
| `BUTLER_POSTGRES_URL` | Render's internal Postgres connection URL |
| `BUTLER_CLOUDFLARE_ACCOUNT_ID` | ID of a Cloudflare account on Workers Free |
| `BUTLER_CLOUDFLARE_API_TOKEN` | Account-scoped token for Workers AI |
| `BUTLER_DEMO_PASSWORD` | A new random password for the fictional manager account |

The startup command uses PostgreSQL, secure cookies and Cloudflare Workers AI. It listens on Render's assigned port. Use `/api/health` for the health check. The public homepage opens `/demo`, the shareable address for the fictional hotel. Staff can sign in at `/login`. Workers AI must be on the [free plan](https://developers.cloudflare.com/workers-ai/platform/pricing/) to enforce the free quota. Provider errors and exhausted quota go to manual review and preserve the guest's original message.

Deploy with a fresh demo database. Before sharing the link, run `python scripts/check-render.py https://your-service.onrender.com` with only fictional test data. It verifies demo access, AI processing in all eight languages, the assignment example and manual review. Check the room and booking flows in the phone layout and verify that a service restart preserves the data. The first visit after idle can take around one minute.

Local startup keeps using SQLite and the two local Qwen models.
