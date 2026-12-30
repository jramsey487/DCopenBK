# DCopenBK - Ballcrew App

---

A full-stack web application for managing ball kids at the **Mubadala DC Open** tennis tournament. It handles check-in/check-out, team assignment, court scheduling, peer ratings, analytics, and more — across three user roles with distinct permissions.

---

## Table of Contents

- [Overview](#overview)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [User Roles & Permissions](#user-roles--permissions)
- [Features](#features)
  - [Authentication](#authentication)
  - [Ballkid Management](#ballkid-management)
  - [Check-In / Check-Out](#check-in--check-out)
  - [Team Assignment](#team-assignment)
  - [Schedule Management](#schedule-management)
  - [Finals Teams](#finals-teams)
  - [Ratings System](#ratings-system)
  - [Analytics & Leaderboards](#analytics--leaderboards)
  - [Tournament Settings](#tournament-settings)
  - [Tickets](#tickets)
  - [Banners](#banners)
  - [Data Export & Debug Tools](#data-export--debug-tools)
- [API Reference](#api-reference)
- [Local Development](#local-development)
  - [Prerequisites](#prerequisites)
  - [One-shot setup](#one-shot-setup)
  - [Running the app](#running-the-app)
  - [Dev users (management commands)](#dev-users-management-commands)
- [Deployment](#deployment)

---

## Overview

DCopenBK is used by tournament staff (chairpersons) and team captains to run the ball kid program at the Mubadala DC Open. During the tournament, ball kids check in daily, get assigned to court teams, and are rated by their captains. The app tracks history across years and provides leaderboards and analytics to inform future assignments and cut decisions.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Django 4.1, Django REST Framework |
| Database | PostgreSQL (psycopg2) |
| Auth | DRF Token Auth, Djoser, JWT (simplejwt) |
| Rating calibration | Vendored `rcal` review-calibration library (`api/calibration/`) |
| Frontend | React 18, Material UI (MUI v5), Chart.js |
| Drag & Drop | react-dnd |
| Routing | react-router-dom v6 |
| Server | Gunicorn, WhiteNoise (static files) |
| Deployment | Docker, Fly.io |
| CI | GitHub Actions |

---

## Project Structure

```
DCopenBK/
├── citiopen/           # Django project settings, root URLs, WSGI/ASGI
├── api/
│   ├── models/
│   │   ├── ballkid.py  # Ballkid + all history/analytics models
│   │   ├── schedule.py # Schedule + Tournament models
│   │   ├── rating.py   # Rating + CalibrationParams models
│   │   └── enums.py    # Shared enums (positions, courts, match types, etc.)
│   ├── views/
│   │   ├── ballkid.py  # Ballkid, teams, analytics, tournament, banner endpoints
│   │   ├── schedule.py # Schedule CRUD endpoints
│   │   ├── rating.py   # Ratings + calibration endpoints
│   │   └── debug.py    # Bulk data seeding endpoints
│   ├── utils/
│   │   ├── teams_generator.py  # Algorithm for distributing ballkids across teams
│   │   ├── consts.py           # Constants and court mappings
│   │   └── utils.py            # Shared helpers
│   ├── serializers.py
│   ├── permissions.py  # IsChairperson, IsChairpersonOrCaptain, etc.
│   └── urls.py         # All API route definitions
├── accounts/           # Auth: registration, token login, role management
├── frontend/           # React SPA
│   └── src/components/
│       ├── auth/       # Login, forgot password, reset password
│       ├── ballkid/    # Ballkid profile pages, history charts
│       ├── lists/      # Check-in list, cut pages, inactive list, tickets
│       ├── teams/      # Regular + finals team assignment pages
│       ├── schedule/   # Schedule viewer and editor
│       ├── ratings/    # Rating forms and ratings grid
│       ├── leaderboards/  # All leaderboard views
│       └── settings/   # Account settings, tournament config, debug page
├── Dockerfile
├── fly.toml            # Fly.io deployment config (app: dcopenbk)
├── deploy.sh
├── scripts/
│   ├── setup.sh        # One-shot local setup (macOS / Linux)
│   └── setup.ps1       # One-shot local setup (Windows PowerShell)
├── .env.example
└── manage.py
```

---

## User Roles & Permissions

There are three roles, assigned via Django Groups:

| Role | Permissions |
|---|---|
| **Ballkid** | View own profile, view schedule and teams (when public), view leaderboards |
| **Captain** | All ballkid permissions + submit ratings, view their own ratings |
| **Chairperson** | Full access: manage all ballkids, create/modify schedules, manage teams, access all ratings and analytics, configure tournament settings, run debug tools |

Usernames are auto-generated as `firstname.lastname` (lowercase) when a user is registered.

---

## Features

### Authentication

- Token-based login via `POST /accounts/get-token` with `username` + `password`
- Returns an auth token, user group, and associated ballkid ID
- Password reset via email (Djoser)
- User registration is chairperson-only (`POST /accounts/register`)

**Frontend pages:** `LoginPage`, `ForgotPasswordPage`, `ResetPassword`, `ResetPasswordComplete`

---

### Ballkid Management

Each **Ballkid** record stores:

- **Static info:** first/last name, age, phone, emergency contact name/phone, years of experience, preferred position (Back / Net / Back-preferred / Net-preferred), profile image
- **Roles:** `is_captain`, `is_chairperson`, `is_out_of_town`
- **Status:** `is_active` (archived vs. current year), `is_cut`, `cut_status`
- **Transient state:** `is_checked_in`, `current_team`, `finals_team`, position, `finals_position`
- **Misc:** comments, checkout comments, `num_tickets`, `last_day`

**Cut statuses:** Definitely Keep, Possibly Keep, Possibly Cut, Definitely Cut, Self-Cut

**Key endpoints:**
- `GET /api/list` — all active ballkids
- `GET /api/sorted-list` — ballkids sorted by calibrated rating
- `GET /api/inactive-list` — archived (previous year) ballkids
- `GET /api/emails-list` — email addresses
- `POST /api/create-ballkid` — create a new ballkid (chairperson)
- `GET /api/get-ballkid/<id>` — get a single ballkid's profile
- `PATCH /api/update-ballkid` — update any ballkid field (chairperson)
- `PATCH /api/checkout-all` — check out all ballkids
- `PATCH /api/cut-all` — cut all ballkids
- `PATCH /api/archive-all` — archive all ballkids (end of year)

**Frontend pages:** `BallkidPage` (public view), `BallkidPageCaptain`, `BallkidPageChairperson`, `MyProfile`

---

### Check-In / Check-Out

When a ballkid checks in or out, the system automatically:

1. Creates/closes a `CheckinHistory` row with start, end, and duration
2. Marks whether it is the first check-in of the day (`is_first_checkin`)
3. If checking out, resets the ballkid's team to 0 (unassigned) and restores position to preferred position
4. Recalculates `CheckinAnalytics` (total duration + count of check-in days per year)

**Frontend pages:** `CheckinPage` (list of all ballkids with check-in toggles)

---

### Team Assignment

Chairpersons assign ballkids to numbered teams. The `TeamsGenerator` algorithm:

- Distributes checked-in, uncut ballkids across `N` teams
- Respects position preferences (Back vs. Net)
- Ensures each team has at least one experienced ballkid per position
- Experienced = captain, chairperson, 3+ years experience ("supervet"), or out-of-town non-rookie
- Uses a predefined strength ordering for court assignments when N ≥ 10

When a ballkid's team changes:
- `TeamHistory` is updated (start, end, duration per team)
- `CaptainHistory` is updated — tracks how long each ballkid spent under each captain

Teams can be hidden or shown to ballkids via `show_teams` on the Tournament model.

**Endpoints:**
- `POST /api/calc-num-teams` — calculate optimal number of teams
- `POST /api/create-teams` — run the algorithm and assign teams
- `PATCH /api/clear-team` — unassign a ballkid from their team
- `GET /api/get-past-finals/<year>` — past finals team assignments

**Frontend pages:** `TeamsPage`, `TeamsPageChairpersonDesktop`, `TeamsPageChairpersonMobile`

---

### Schedule Management

The **Schedule** model represents one team on one court during one hourly time slot.

Fields: `start` (datetime), `end` (datetime), `team` (int), `court` (string)

Courts: Stadium, Court 4, Harris, Court 5, Grandstand

Chairpersons can:
- Create a full day's schedule given a start time, number of teams, hours, and courts
- Delete an entire day's schedule
- Add or remove an hour from a day
- Add a court
- Update the team assignment for a specific slot
- Rename or remove a court
- End a court mid-day (clears remaining shifts, sets end time on current shift)
- Shift the entire schedule up or down by one hour

Ballkids and captains can view upcoming shifts (current + future assigned shifts).

**Endpoints:**
- `GET /api/get-schedule?date=MM/DD/YYYY`
- `POST /api/create-schedule`
- `DELETE /api/delete-schedule?date=MM/DD/YYYY`
- `POST /api/add-hour`, `DELETE /api/delete-hour`
- `POST /api/add-court`
- `PATCH /api/update-court-name`
- `PATCH /api/end-court`
- `PATCH /api/update-schedule`
- `PATCH /api/shift-schedule`
- `GET /api/get-next-shifts`

**Frontend pages:** `SchedulePage`, `SchedulePageChairperson`, `ScheduleTable`

---

### Finals Teams

Ballkids can be assigned to a finals match type: Men's Singles, Women's Singles, Men's Doubles, or Women's Doubles, and a finals position (Back or Net).

- `FinalsHistory` records each ballkid's finals assignment per year
- `FinalsAnalytics` tracks total count and most recent year for each match type per ballkid
- Finals teams can be hidden/shown independently from regular teams via `show_finals_teams`
- When finals teams are revealed, `FinalsHistory` entries are created; when hidden, they are deleted

**Frontend pages:** `FinalsTeamsPage`, `FinalsTeamsPageChairpersonDesktop/Mobile`, `PastFinalsTeamsPage`

---

### Ratings System

Captains and chairpersons rate ballkids on a numeric scale with an overall rating plus five sub-ratings:

| Sub-rating | Description |
|---|---|
| `athleticism_rating` | Physical ability |
| `rolling_rating` | Ball rolling / retrieval |
| `awareness_rating` | Court awareness |
| `decision_rating` | Decision-making |
| `effort_rating` | Effort and attitude |

**Rating lifecycle:**
1. **Draft** — saved in progress, not yet submitted
2. **Complete** — submitted rating, included in calibration
3. **Excluded** — manually excluded by chairperson (toggled off)
4. **Auto-excluded** — excluded by calibration algorithm (rater's bias > threshold)
5. **Deleted** — soft-deleted by chairperson

**Rating Calibration:**

The system uses its vendored `rcal` review-calibration library (`api/calibration/`) to correct for rater bias. The original library was authored by Joseph T. Iosue; attribution, source revision, and the Apache 2.0 license are retained in that directory. The calibration pipeline:

1. Collects all Complete + Auto-excluded ratings since a configurable year threshold
2. Groups ratings into date buckets (configurable bucket size in days)
3. Builds a reviewer overlap graph; removes non-overlapping reviewers
4. Runs `calibrate_parameters` to compute per-rater scale and offset
5. Rescales parameters against the current year's ratings
6. Saves `CalibrationParams` for each rater (scale, offset, distance-to-ideal) and ratee (calibrated avg/stdev, improvement rate)
7. Auto-excludes raters whose `distance_to_ideal` exceeds the configured threshold
8. Recomputes ratee params using only non-excluded ratings

Calibration is triggered on `GET /api/calibrated-ratings/<year>`.

**Endpoints:**
- `POST /api/create-rating`
- `PATCH /api/save-draft-rating`
- `GET /api/get-draft-rating/<me>/<ballkid>`
- `GET /api/ratings/<year>` (chairperson)
- `GET /api/calibrated-ratings/<year>` (chairperson — triggers calibration)
- `GET /api/my-ratings/<id>` (captain/chairperson)
- `PATCH /api/exclude-rating/<id>`
- `PATCH /api/delete-rating/<id>`
- `GET /api/calibration-parameters/<id>` — per-ballkid calibration params
- `GET /api/calibration-parameters` — all rater params (captains + chairpersons)
- `GET /api/average-calibration-parameters`

**Frontend pages:** `RatingsPage`, `RatingsGrid`, `RatingDialog`, `MyRatingsPage`, `RateByCurrentTeamsPage`, `RateByNamePage`, `RateByPastTeamPage`

---

### Analytics & Leaderboards

**Check-in analytics:**
- `CheckinAnalytics` — total check-in duration and count of days per ballkid per year
- Average first-check-in time per ballkid
- Court time breakdown per ballkid (`CourtAnalytics`)

**Captain analytics:**
- `CaptainHistory` — time each ballkid spent under each captain
- `CaptainAnalytics` — total count and duration per (ballkid, captain, year) tuple

**Cut analytics:**
- `CutHistory` — furthest day survived before cut, per ballkid per year
- `FinalsHistory` / `FinalsAnalytics` — finals assignments per year and aggregate counts

**Leaderboard endpoints:**
- `GET /api/get-checkin-leaderboard` — most days checked in
- `GET /api/get-average-checkin-leaderboard` — earliest avg first check-in
- `GET /api/get-average-checkin-time/<id>`
- `GET /api/get-court-leaderboard` — most time on court
- `GET /api/get-average-court-leaderboard`
- `GET /api/get-ballkid-leaderboard` — ratings leaderboard by ballkid
- `GET /api/get-captain-leaderboard` — ratings leaderboard by captain
- `GET /api/get-checkins/<id>` — full check-in history for a ballkid
- `GET /api/get-checkin-court-analytics/<id>`
- `GET /api/get-captains/<id>` — captain breakdown for a ballkid
- `GET /api/get-cut-history/<id>`
- `GET /api/get-finals-history/<id>`
- `GET /api/get-finals-analytics/<id>`
- `GET /api/get-past-teams/<id>`

**Frontend pages:** `Leaderboards`, `BallkidLeaderboard`, `CaptainLeaderboard`, `CheckinLeaderboard`, `CourtLeaderboard`, `MatchLeaderboard`

**Per-ballkid charts:** `CheckinHistoryChart`, `CaptainHistoryChart`, `CourtHistoryChart`, `BallkidParamsChart`, `RaterParamsChart`

---

### Tournament Settings

The **Tournament** model (one row per year) stores:

- `start_date`, `end_date`
- `show_teams` — whether regular team assignments are visible to ballkids
- `show_finals_teams` — whether finals assignments are visible
- `on_rain_delay` — rain delay flag (displayed as a banner)
- Calibration parameters: `rcal_calibration_threshold`, `rcal_ignore_outliers`, `rcal_year_threshold`, `rcal_bucket_size`

**Endpoints:**
- `GET/POST/PATCH /api/get-tournament`

**Frontend page:** `TournamentSettings` (chairperson only)

---

### Tickets

Ticket requests and a lottery, managed on the **Tickets** page (`/tickets`).

A **round** (`TicketSession`) is one form: one close time and decline deadline, plus one or more **session options**. Staff save rounds as drafts, then **Make live** so ballkids can request (only one live round at a time). After close, a lottery runs **per option**; winners are confirmed automatically and can decline until the deadline. Each decline immediately reallocates those tickets to a random waitlisted ballkid for that session who has not already declined that day. Leftover unclaimed tickets are auto-allocated to the waitlist when the decline window ends. Tournament cap is 2 tickets per ballkid (`num_tickets` = tickets used).

**Roles:** chairperson and **ticketing** can create rounds, make one live, edit pool size and deadlines, allocate leftover tickets, and delete rounds. Captains and ballkids can submit their own request for the live round, edit or cancel it while the window is open, and decline a confirmed win before the deadline.

- `GET/PUT/PATCH/DELETE /api/ticket-session` — PUT create/update; PATCH `{id, is_live}` to publish (chairperson + ticketing)
- `POST/PATCH/DELETE /api/request-tickets` — self, while the window is open; DELETE withdraws the request
- `POST /api/confirm-tickets` — self, decline a confirmed win before the deadline
- `POST /api/allocate-tickets` — chairperson + ticketing failsafe: confirm leftover tickets for a waitlisted or denied request
- `GET /api/ticket-list` — staff see all; others see their own

**Frontend page:** `TicketsPage`

---

### Banners

**Banner** messages can be sent to specific audiences (`all`, or a specific ballkid). Banners have a timestamp and an optional linked ballkid.

- `GET /api/banner-list`
- `PATCH /api/update-banner`

---

### Data Export & Debug Tools

**Export:**
- `GET /api/download` — download tournament data (chairperson only)

**Debug endpoints** (chairperson only — for seeding/resetting data):
- `POST /api/reset-data` — clear tournament data
- `POST /api/bulk-create-users`
- `POST /api/bulk-create-ballkids`
- `POST /api/bulk-create-signups`
- `POST /api/bulk-create-ratings`
- `POST /api/bulk-create-finals`
- `POST /api/bulk-create-cuts`
- `POST /api/bulk-create-checkins`
- `POST /api/bulk-checkin`
- History backfill: `create-checkin-history`, `create-team-history`, `create-captain-history`, `create-finals-history`, `create-cut-history`

**Frontend pages:** `DebugPage`, `FeedbackPage`

---

## API Reference

All API routes are under `/api/`. Authentication uses token headers:

```
Authorization: Token <token>
```

Obtain a token via:
```
POST /accounts/get-token
Body: { "username": "first.last", "password": "..." }
```

---

## Local Development

You need **two terminals** once setup is done: Django on `:8000` and the React app on `:3000` (it proxies API calls to `http://localhost:8000` via `frontend/package.json`).

### Prerequisites

| Tool | Notes |
|------|--------|
| **Python 3.10** | See `.python-version` |
| **Node.js 18+** | https://nodejs.org/ |
| **Git** | Required for cloning and updating the DCopenBK repository |
| **PostgreSQL** | Local DB used when `DEBUG=True` |

Create a Postgres database that matches `DATABASE_URL` in your `.env` (see [`.env.example`](.env.example)). The settings default (if unset) is:

```text
postgres://iosue:password@localhost/citiopen
```

Override that in `.env` if your local Postgres user/password differ, for example:

```bash
DATABASE_URL=postgres://postgres:password@localhost:5432/citiopen
```

On Windows, if `pip install` fails building native wheels, install [Visual C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) (C++ workload).

### One-shot setup

Prefer the setup script for your OS — it creates `.env`, the Python venv, installs backend + frontend deps, runs migrations, and bootstraps a local chairperson.

<details open>
<summary><strong>macOS / Linux</strong></summary>

```bash
# From the repo root
chmod +x scripts/setup.sh
./scripts/setup.sh
```

Manual equivalent (if you prefer typing it out):

```bash
cp .env.example .env          # sets DEBUG=True; edit DATABASE_URL if needed
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
python manage.py migrate
python manage.py bootstrap_dev
cd frontend && npm install
```

</details>

<details>
<summary><strong>Windows (PowerShell)</strong></summary>

```powershell
# From the repo root (once, if scripts are blocked)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

.\scripts\setup.ps1
```

Manual equivalent:

```powershell
Copy-Item .env.example .env   # sets DEBUG=True; edit DATABASE_URL if needed
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
pip install -r requirements.txt
python manage.py migrate
python manage.py bootstrap_dev
cd frontend; npm install
```

</details>

`bootstrap_dev` creates **`local.chair`**, **`alexis.tickets`**, **`benjamin.apelbaum`** (Captain), and **`test.ballkid`** (Ballkid), all with the default local password **`password`**. Log in and open `/debug` to seed more data, or use `create_dev_user` below.

### Running the app

<details open>
<summary><strong>macOS / Linux</strong></summary>

**Terminal 1 — API**

```bash
source .venv/bin/activate
python manage.py runserver
```

**Terminal 2 — frontend**

```bash
cd frontend
npm start
```

</details>

<details>
<summary><strong>Windows (PowerShell)</strong></summary>

**Terminal 1 — API**

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```

**Terminal 2 — frontend**

```powershell
cd frontend
npm start
```

</details>

Production-style frontend build into Django static (usually not needed for day-to-day local work):

```bash
cd frontend && npm run relocate
```

#### Windows troubleshooting (PowerShell)

- **Use Python 3.10, not 3.14.** The pinned dependencies (Django 4.1.5, numpy, etc.) don't build on 3.14. Create the venv with `py -3.10 -m venv .venv`.
- If activating the venv is blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first.
- After pulling new code, rerun `pip install -r requirements.txt`. That fixes errors like `No module named 'storages'`.
- If Django says your models have changes not reflected in a migration, run `python manage.py makemigrations`, then `migrate`. Don't commit the generated migration until you've checked whether the team already has one for that change.
- The `staticfiles.W004` warning about `frontend\build\static` is harmless; it goes away after a frontend build.
- The frontend is Create React App, so the command is `npm start` (not `npm run dev`). **Don't run `npm audit fix --force`**: it can rewrite `react-scripts` to `0.0.0`. If `node_modules\.bin\react-scripts.cmd` is missing, restore `package.json` / `package-lock.json` from git (or set `react-scripts` back to `^5.0.1`), delete `node_modules`, and run `npm install` again.


### Dev users (management commands)

Dev management commands (`bootstrap_dev`, `create_dev_user`) only run when Django **`DEBUG` is `True`**. Settings load from a **`.env` file in the project root** (`citiopen/settings.py` uses `environs`).

Ensure `.env` contains:

```bash
DEBUG=True
```

Or set it for the current shell only:

<details open>
<summary><strong>macOS / Linux</strong></summary>

```bash
export DEBUG=True
```

</details>

<details>
<summary><strong>Windows (PowerShell)</strong></summary>

```powershell
$env:DEBUG="True"
```

</details>

Then (with the venv activated):

```bash
python manage.py migrate          # if needed after pulling model changes
python manage.py bootstrap_dev    # default chairperson: local.chair / password
```

Add ballkids, captains, chairpersons, or a ticketing account:

```bash
python manage.py create_dev_user --first Jane --last Doe --role ballkid
python manage.py create_dev_user --first Pat --last Lee --role captain --yoe 4
python manage.py create_dev_user --first Sam --last Kim --role chairperson --dob 2008-06-15
python manage.py create_dev_user --first Alexis --last Tickets --role ticketing
```

`DEBUG` defaults to `False` if unset, so dev user commands will error until you turn it on.

These commands create Django auth groups, login users (`firstname.lastname`), and API tokens. Ballkid / captain / chairperson also get a ballkid profile. **Ticketing** is login-only: Tickets page access, no ballkid profile (so they do not appear on check-in, lists, teams, etc.).

On production, create Alexis from **Debug → Create User** with Permissions Group **Ticketing** (do not create a ballkid row for her). Locally, `bootstrap_dev` already makes `alexis.tickets` / `password`.

| Flag | Purpose |
|------|---------|
| `--role` | Required: `ballkid`, `captain`, `chairperson`, or `ticketing` (sets Django group; `captain` / `chairperson` also set the matching profile flags) |
| `--password` | Login password (default: `password`) |
| `--email` | Default: `first.last@example.com` |
| `--position` | `Back`, `Net`, `Back/Net`, or `Net/Back` (default: `Back`) |
| `--yoe` | Years of experience (default: `0`) |
| `--dob` | Date of birth `YYYY-MM-DD` |
| `--profile-only` | Ballkid row only, no login user |

Re-running the same name updates the profile and role; the password is only set when the user is first created.

---

## Deployment

The production app is hosted at **https://dcopenbk.fly.dev**. Django requires explicit production `SECRET_KEY` and `DATABASE_URL` values and will stop with a clear configuration error rather than falling back to a known development key or SQLite. The Fly hostname is the default canonical URL, allowed host, and CSRF trusted origin. Fly secrets are not changed by this code change.


The app is deployed to **Fly.io** as [`dcopenbk`](https://fly.io/apps/dcopenbk) (region: `iad`).

### One-time CLI setup

1. Install the [Fly CLI](https://fly.io/docs/hands-on/install-flyctl/).
2. Log in:

```bash
fly auth login
```

3. Confirm you can see the app (you need access to the Fly org that owns it):

```bash
fly apps list
fly status -a dcopenbk
```

Secrets (Django `SECRET_KEY`, `DATABASE_URL`, email password, R2 credentials,
`ANTHROPIC_API_KEY`, `WEB_PUSH_VAPID_*`, etc.) are already configured on the Fly
app. List them with:

```bash
fly secrets list -a dcopenbk
```

### Deploy from your machine

From the **repo root**, just run:

```bash
fly deploy -a dcopenbk
```

You do **not** need to build the frontend first: the [`Dockerfile`](Dockerfile)
has a Node stage that runs `npm ci && npm run build` and arranges the output for
Django, then a Python stage that installs the pinned requirements (including the
vendored calibration library from `api/calibration/`), runs `collectstatic`,
and serves with Gunicorn on port 8000 (2 workers).
Static files are served by WhiteNoise.

On each deploy, Fly runs `python manage.py migrate` as the release command
(`fly.toml` → `[deploy].release_command`).

`./deploy.sh` is only for building the frontend locally (e.g. to test the
production bundle with Django); it isn't part of the Fly deploy.

### Deploy from GitHub

Creating a GitHub **release** triggers `.github/workflows/fly.yml`, which runs
`flyctl deploy --remote-only` using the `FLY_API_TOKEN` repository secret.

### Processes

`fly.toml` defines two processes:

| Process | Command | Purpose |
|---|---|---|
| `app` | `gunicorn ... citiopen.wsgi` | The web app |
| `scheduler` | `python manage.py send_notifications --loop` | Sends Web Push shift reminders and team-change notifications |

The scheduler has no HTTP service, so it needs its own machine. Enable it once with:

```bash
fly scale count app=1 scheduler=1 -a dcopenbk
```

### Useful checks after deploy

```bash
fly status -a dcopenbk
fly logs -a dcopenbk
fly open -a dcopenbk
```

## Daily

The **Daily** navigation tab groups Nightly Notes and Morning Trivia. Nightly Notes is available at `/nightly-brief` (the previous `/daily-briefing` URL remains supported) for chairpeople and captains. Morning Trivia is available at `/trivia` for chairpeople. Captains can add daily contributions; chairpeople can maintain central notes, optionally generate improvement themes, edit the email, approve it, and send it. The `prepare_daily_crew_briefing` management command can run nightly to create/update the draft; it never sends email without chairperson approval. Configure a separate scheduled Fly Machine (or extend a combined daily-maintenance runner) to run `python manage.py prepare_daily_crew_briefing` at the desired tournament-local time. Do not replace the database-backup machine's command unless you are intentionally combining both jobs.

Gemini assistance is opt-in under **Tournament Settings → Nightly Notes**. Manual notes and email delivery do not require Gemini or an API key. To enable the AI draft, create a Gemini API key in Google AI Studio and configure it as a server-side environment secret:

```powershell
fly secrets set GEMINI_API_KEY="YOUR_GEMINI_API_KEY" -a dcopenbk
```

The optional `GEMINI_MODEL` setting defaults to `gemini-2.5-flash`. Do not commit the API key to the repository or place it in frontend code.

**Free-tier privacy note:** Google may use Gemini free-tier prompt and response content to improve its products. When enabled, DC Open BK sends redacted leadership-note text and written evaluation comments only; it does not send reviewer/ratee names, IDs, teams, rating values, or rating metadata. The AI is instructed to report recurring actionable improvement themes only, without praise, quotes, or individual attribution. Redaction is best-effort and cannot guarantee that every identifying detail in free text is removed. A chairperson must review and approve the final email before sending.
