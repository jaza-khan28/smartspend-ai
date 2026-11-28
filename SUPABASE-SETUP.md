# Supabase (free PostgreSQL) — exact setup

Goal: **₹0 architecture** — Vercel (frontend, already live) + Render free web service (FastAPI) +
Supabase free PostgreSQL (500 MB, the database).

Everything below was executed and tested against a real PostgreSQL server for this build; the commands
are what you actually run in the dashboards.

---

## 1. Create the project (2 min)

1. Sign in at <https://supabase.com> → **New project**.
2. Organisation → your default org.
3. Fill in:
   - **Name**: `smartspend`
   - **Database Password**: click **Generate a password** and **copy it somewhere safe now** —
     it is only shown once. (If you lose it: Project → Settings → Database → *Reset database password*.)
   - **Region**: `Mumbai (ap-south-1)` — closest to your users.
   - **Plan**: **Free**.
4. **Create new project** and wait ~2 minutes for provisioning.

Free plan limits (fine for a mini-project): 500 MB database, 2 GB egress, 50 MB file storage,
**projects pause after 7 days of inactivity** — open the SQL editor once a week, or press *Restore*
in the dashboard if it ever pauses.

## 2. Copy the connection string (the only value you need)

Project → **Settings** (gear) → **Database** → **Connection string** → **URI** tab.

Pick the **pooler** host, transaction mode (port **6543**):

```
postgresql://postgres.<project-ref>:<YOUR-PASSWORD>@aws-0-<region>.pooler.supabase.com:6543/postgres
```

Why the pooler:

| Host | Port | Works from Render free? | Notes |
|---|---|---|---|
| `aws-0-<region>.pooler.supabase.com` | **6543** | **yes** (IPv4) | pgbouncer, transaction mode — use this |
| `aws-0-<region>.pooler.supabase.com` | 5432 | yes (IPv4) | session mode, also fine |
| `db.<project-ref>.supabase.co` | 5432 | often **no** — IPv6 only | direct connection, avoid on free hosts |

**URL-encode the password** if it contains `@ # $ % : / ?`:
`@` → `%40`, `#` → `%23`, `$` → `%24`, `%` → `%25`.
The app already disables server-side prepared statements (`prepare_threshold=None`) so it works behind
pgbouncer without extra configuration.

## 3. Create the schema — two options

### Option A · let the app do it (recommended)

Do nothing. On boot the API runs every file in `backend/migrations/*.sql` in order and records them in
`schema_migrations`. The first request after deploy creates the tables.

### Option B · create it now, from your laptop

```bash
cd smartspend
export DATABASE_URL="postgresql://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:6543/postgres"
pip install "psycopg[binary]" psycopg-pool fastapi uvicorn httpx

python3 scripts/migrate.py --status     # engine/target/applied migrations
python3 scripts/migrate.py              # apply everything pending
```

Expected output:

```
engine   : postgres
target   : postgresql://postgres:***@aws-0-ap-south-1.pooler.supabase.com:6543/postgres
server   : PostgreSQL 15.x
applied  : ['001_init']
tables   : ['expenses', 'schema_migrations', 'sessions', 'user_settings', 'users']
rows     : {'users': 0, 'user_settings': 0, 'expenses': 0, 'sessions': 0}
✓ schema is up to date
```

### Option C · paste the SQL into Supabase's SQL editor

```bash
python3 scripts/migrate.py --sql | pbcopy     # or just open backend/migrations/001_init.sql
```
Then Supabase → **SQL Editor** → New query → paste → **Run**.

## 4. What gets created

| Table | Purpose | Isolation guarantee |
|---|---|---|
| `users` | one row per account | unique index on `LOWER(email)`; `password_hash` is `scrypt$…`, never plain text |
| `user_settings` | income / budget / savings goal / currency / onboarded — **all default 0** | PK = `user_id`, FK → `users(id)` `ON DELETE CASCADE` |
| `sessions` | SHA-256 token fingerprints + expiry | FK → `users(id)` `ON DELETE CASCADE` |
| `expenses` | every expense | `user_id` FK + index `(user_id, date)`, `(user_id, category)` |
| `schema_migrations` | which SQL files ran | — |

Row Level Security is **enabled with no policies** on all four tables: the API connects as the
`postgres` role (bypasses RLS), while Supabase's public `anon` key can read nothing through PostgREST.
That is defence in depth — the browser never talks to the database directly in any case.

## 5. Migrating data you already have (optional)

If you have an existing local SQLite database with accounts you want to keep:

```bash
python3 scripts/import_sqlite_to_postgres.py --dry-run \
    --sqlite backend/smartspend.db --database-url "$DATABASE_URL"

python3 scripts/import_sqlite_to_postgres.py \
    --sqlite backend/smartspend.db --database-url "$DATABASE_URL"
```

It copies `users`, `user_settings`, `sessions`, `expenses` (and the legacy tables), keeps ids,
timestamps and password hashes, and skips rows that already exist. **Existing accounts keep logging in
with the same email + password** — verified in this build (test §7 of `MIGRATION-REPORT.md`).

## 6. Verify from the database side (optional but reassuring)

Supabase → **SQL Editor**:

```sql
select count(*) as users from users;
select user_id, monthly_income, monthly_budget, savings_target, onboarded
  from user_settings order by updated_at desc limit 5;
select user_id, count(*), sum(amount) from expenses group by user_id;
select version from schema_migrations;
```

Right after a fresh registration you should see **one** `users` row, one `user_settings` row with
`0 / 0 / 0` and `onboarded = false`, and **no** expense rows. That is the "new user starts clean"
requirement, proven at the database level.

## 7. Then deploy the backend

→ follow **`DEPLOY-SERVER.md` § Render (free)** and paste this `DATABASE_URL` when the blueprint asks
for it. Confirm with:

```bash
curl -s https://<service>.onrender.com/api/health
# "database": {"engine": "postgres", "durable": true, "version": "PostgreSQL 15…", "migrations": ["001_init"]}
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `psycopg.OperationalError: connection failed: ... Network is unreachable` | using the **direct** `db.<ref>.supabase.co` host (IPv6) on an IPv4-only host | use the **pooler** host, port 6543 |
| `password authentication failed` | password not URL-encoded, or copy included `[...]` | re-copy from Settings → Database, encode `@`→`%40` etc. |
| `prepared statement "s_1" already exists` | a pooler in transaction mode with prepared statements | already handled (`prepare_threshold=None`); make sure you're on this build |
| `relation "users" does not exist` | migrations never ran | deploy once (auto-migrates) or run `scripts/migrate.py` |
| App refuses to start on Render with "DATABASE_URL is not set" | guard working as intended | add the env var in Render → Environment |
| Project paused / API 500s after a week idle | Supabase free plan pauses inactive projects | dashboard → **Restore project** |
