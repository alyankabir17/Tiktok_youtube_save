# VideoSave

Save videos and audio from TikTok, YouTube, Instagram and Vimeo, and mix songs together in the Remix studio.

- Paste a link, choose video (MP4) or audio (MP3) and a quality, and follow the progress of the download
- Optional account with a download history. Each browser tab has its own sign-in, which ends when the tab is closed
- **Remix**: bring in songs from YouTube or from files on your computer, cut and order them on a timeline, and
  export one mix. Only the accounts you list can use it
- Media is never stored in the database. Downloads are deleted after 1 hour, songs and remixes after 24 hours.
  With a Cloudflare R2 bucket, finished remixes and the downloads of signed-in people are kept there for 10 days

Videos with copy protection (DRM) can't be downloaded.

## What it's built with

| Part | Tools |
|---|---|
| Frontend | React 19, Vite 7, TypeScript, Tailwind CSS 4, TanStack Query, three.js |
| Backend | Python, FastAPI, SQLAlchemy, Alembic, yt-dlp, FFmpeg |
| Database | PostgreSQL |

## Set up

You need Python 3.11 or newer, Node.js 22 or newer, FFmpeg and a PostgreSQL database.

```bash
# Backend
cd backend
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env        # then set SECRET_KEY and DATABASE_URL
venv/bin/alembic upgrade head
cd ..

# Frontend
npm install
cp frontend/.env.local.example frontend/.env.local
```

Make your own `SECRET_KEY`; the backend won't start with the example one:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Run

From the project folder, in two terminals:

```bash
npm run dev:backend     # http://localhost:8000, API docs at /docs
npm run dev:frontend    # http://localhost:3001
```

Or run both in one terminal with `./RUN_PROJECT.sh`.

## Settings

Every backend setting is explained in [backend/.env.example](backend/.env.example). The ones you'll need most:

| Setting | What it does |
|---|---|
| `DATABASE_URL` | The PostgreSQL connection |
| `ALLOWED_ORIGINS` | The websites that may use the API |
| `MAX_VIDEO_SIZE_MB` | The largest file that can be downloaded from a link (2048, which is 2 GB) |
| `REMIX_OWNER_EMAILS` | The accounts that may use Remix. Create the account first, then list its email |
| `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` | Optional private Cloudflare R2 bucket for finished remixes and signed-in people's downloads. Files are deleted after `R2_KEEP_DAYS` (10). Nothing is added beyond `R2_MAX_GB` (9), because Cloudflare charges above 10 GB |
| `YOUTUBE_COOKIE_FILE` | A `cookies.txt` for when YouTube asks to sign in |

## Check your changes

```bash
npm run typecheck
npm run build
cd backend && venv/bin/pip install -r requirements-dev.txt && venv/bin/python -m pytest
```

The Remix tests need FFmpeg and a throwaway local PostgreSQL database, given in `TEST_DATABASE_URL`. Its name must
start with `remix_test`, because the tests empty it.

## Folders

```
backend/
  app/routers/      API addresses: auth, download, history, remix, health
  app/services/     the sites, songs and remix rendering
  app/tasks/        background work: remixes and deleting old files
  app/models/       database tables, and what the API accepts and returns
  alembic/          database changes
  tests/
frontend/
  src/pages/        one file per screen
  src/components/
  src/lib/
  packages/api-client-react/   calls to the backend
DESIGN.md           the design rules
```

## Put it online

`backend/docker-compose.yml` runs the API and HTTPS (Caddy). Fill in `backend/.env`, then run the commands below.
The database can be Supabase, or PostgreSQL on the same server: add `--profile local-db` for that.
Turn Remix on (`REMIX_OWNER_EMAILS`) in only one place per database.

```bash
cd backend
docker compose up -d --build   # also updates the database tables
```

### Automatic updates

Every push to `main` runs the backend tests on GitHub. When they pass, the server installs that commit by itself
within a few minutes, and goes back to the previous version if the new one doesn't start.
`/api/health` shows the commit that is live. On the server, `journalctl -u videosave-update` shows what happened.

### Moving to the bigger Oracle server

`backend/deploy/move-up.sh` runs on the small server and asks Oracle for the bigger free ARM server every five minutes.
When there is room, it creates the server, installs VideoSave there and passes visitors on to it. The API address stays
the same, and the small server takes over again if the bigger one stops answering.
`/api/health` shows `"server": "big"` once it has moved, and `journalctl -u videosave-move` on the small server shows what happened.

The frontend is a static site: `npm run build` writes it to `frontend/dist`. Set `VITE_API_URL` to the address of
the API when building, and add the address of the site to `ALLOWED_ORIGINS`.

## Keep it safe

- `cookies.txt` and `.env` work like passwords. Git ignores them; don't send them to anyone
- The dev servers only answer on your own computer. Don't start them with `--host 0.0.0.0` on a shared network
- Update `yt-dlp` often: sites change, and it carries security fixes

## License

MIT License - feel free to use this project for learning or commercial purposes.

## Legal

This tool is for educational purposes only. Users are responsible for complying with the terms of service of TikTok, YouTube, and other platforms. Downloading copyrighted content without permission may be illegal in your jurisdiction.
