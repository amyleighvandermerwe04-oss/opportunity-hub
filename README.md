# Opportunity Hub

A mobile-friendly South African opportunity directory MVP for individuals and businesses.

## Included
- User registration and sign-in (individual or business accounts)
- Opportunity directory with search, category and location filters
- Opportunity detail pages and saved opportunities
- Business/user submissions held for administrator review
- Administrator approval queue
- SQLite database and responsive layout
- Clearly labelled demonstration listings

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Create and activate a virtual environment (optional but recommended).
4. Run `pip install -r requirements.txt`.
5. Set a strong `SECRET_KEY` environment variable.
6. Set `ADMIN_EMAIL` to the email address that should administer submissions.
7. Run `python app.py` and open `http://127.0.0.1:5000`.

For deployment, use the included Procfile and set `SECRET_KEY`, `ADMIN_EMAIL`, and a persistent `DATABASE_PATH` where supported.

## Important before public launch
This is an MVP foundation, not a production-audited service. Add CSRF protection, email verification, password reset, rate limiting, backups, privacy notice, terms, moderation/reporting workflows and security testing before collecting real user data. Use HTTPS. Do not use the development secret key in production.

The included opportunities are samples only, not verified vacancies, funding offers or application deadlines. The app does not yet connect to government, employer, training-provider or funder databases. Verify every listing before publishing it.
