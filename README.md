# Content Autopilot

AI-powered content generation and multi-platform publishing. Takes a topic or prompt, generates a complete video (script → voiceover → stock footage → subtitles → assembled video), formats it for each platform, and publishes/schedules directly to **YouTube**, **TikTok**, and **X (Twitter)** via their official APIs.

## Architecture

```
[ Topic / Prompt ] → AI Content Engine → Formatter → Scheduler → Publisher
                         │                   │            │
                    Script (Gemini)     YouTube 16:9   Celery + Redis
                    TTS (ElevenLabs)    TikTok 9:16    Optimal Times
                    Stock (Pexels)      X/Twitter      Batch Queue
                    FFmpeg Assembly     Subtitles
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12 · FastAPI · SQLAlchemy (async) · Pydantic v2 |
| Task Queue | Celery · Redis |
| Video | FFmpeg via ffmpeg-python |
| AI | Gemini API (scripting) · ElevenLabs (TTS) · Pexels (stock media) |
| Frontend | React 18 · TypeScript · Vite · TailwindCSS |
| Database | PostgreSQL (production) or SQLite (development) |
| Deployment | Docker Compose |

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- FFmpeg (`brew install ffmpeg` on macOS)
- Redis (for Celery task queue)
- API keys (see [Configuration](#configuration))

### 1. Clone & Configure

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Start the API server
uvicorn app.main:app --reload --port 8000
```

### 3. Start Celery Workers (separate terminal)

```bash
cd backend
source .venv/bin/activate

# Start worker
celery -A app.tasks.celery_app worker --loglevel=info

# Start beat scheduler (separate terminal)
celery -A app.tasks.celery_app beat --loglevel=info
```

### 4. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The dashboard will be available at **http://localhost:5173** and the API at **http://localhost:8000**.

### Docker Alternative

```bash
docker compose up
```

This starts PostgreSQL, Redis, the FastAPI backend, Celery worker, and Celery beat.

## Configuration

All configuration is via environment variables (or `.env` file). See [`.env.example`](.env.example) for the full list.

### Required API Keys

| Key | Service | Get It From |
|-----|---------|-------------|
| `GEMINI_API_KEY` | Script generation | [Google AI Studio](https://aistudio.google.com/apikey) |
| `ELEVENLABS_API_KEY` | Text-to-speech | [ElevenLabs](https://elevenlabs.io) |
| `PEXELS_API_KEY` | Stock video footage | [Pexels API](https://www.pexels.com/api/) |

### Platform OAuth (for publishing)

| Platform | Keys Needed | Developer Portal |
|----------|------------|-----------------|
| YouTube | `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | [Google Cloud Console](https://console.cloud.google.com/apis/credentials) |
| TikTok | `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET` | [TikTok for Developers](https://developers.tiktok.com) |
| X / Twitter | `TWITTER_CLIENT_ID`, `TWITTER_CLIENT_SECRET` | [X Developer Portal](https://developer.twitter.com) |

## API Endpoints

### Projects
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/projects` | Create new content project |
| `GET` | `/api/projects` | List all projects |
| `GET` | `/api/projects/{id}` | Get project details |
| `PATCH` | `/api/projects/{id}` | Update project |
| `DELETE` | `/api/projects/{id}` | Delete project |

### Content Generation
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/generate/script` | Generate script from prompt |
| `POST` | `/api/generate/audio` | Generate TTS audio |
| `POST` | `/api/generate/video` | Assemble video |
| `POST` | `/api/generate/full-pipeline` | Run full pipeline (async) |
| `GET` | `/api/generate/status/{task_id}` | Check generation progress |
| `GET` | `/api/generate/voices` | List available TTS voices |

### Scheduling
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/schedule` | Schedule a post |
| `POST` | `/api/schedule/batch` | Batch schedule across platforms |
| `GET` | `/api/schedule` | List scheduled posts |
| `GET` | `/api/schedule/calendar` | Calendar view data |
| `PATCH` | `/api/schedule/{id}` | Reschedule a post |
| `DELETE` | `/api/schedule/{id}` | Cancel a scheduled post |
| `POST` | `/api/schedule/suggest-times` | Get optimal time suggestions |

### Publishing
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/publish/{project_id}/{platform}` | Publish immediately |
| `GET` | `/api/publish/status/{post_id}` | Check publish status |
| `POST` | `/api/publish/retry/{post_id}` | Retry failed publish |

### Platform Accounts
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/platforms` | List connected accounts |
| `GET` | `/api/platforms/{platform}/auth` | Start OAuth flow |
| `GET` | `/api/platforms/{platform}/callback` | OAuth callback |
| `DELETE` | `/api/platforms/{platform}/{id}` | Disconnect account |

### Analytics
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/analytics/overview` | Dashboard overview stats |
| `GET` | `/api/analytics/projects/{id}/stats` | Per-project stats |
| `GET` | `/api/analytics/publishing-history` | Publishing history |

## Project Structure

```
content-autopilot/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── config.py            # Pydantic settings
│   │   ├── database.py          # SQLAlchemy async engine
│   │   ├── models/              # ORM models (Project, ScheduledPost, PlatformAccount)
│   │   ├── api/                 # Route handlers (6 modules)
│   │   ├── engine/              # Content generation (script, TTS, media, video, subtitles)
│   │   ├── formatter/           # Platform formatters (YouTube, TikTok, X)
│   │   ├── publishers/          # OAuth publishers (YouTube, TikTok, X)
│   │   ├── scheduler/           # Queue manager, optimal time detection
│   │   └── tasks/               # Celery tasks (generation, publishing)
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/          # ProjectWizard, ContentCalendar, VideoPreview, ...
│   │   ├── pages/               # Dashboard, Projects, Schedule, Settings
│   │   ├── api/client.ts        # Typed API client
│   │   └── types/index.ts       # TypeScript interfaces
│   ├── package.json
│   └── vite.config.ts
├── docker-compose.yml           # Full stack deployment
├── .env.example                 # Environment template
└── README.md
```

## Content Generation Pipeline

```
1. SCRIPTING     → Gemini API generates platform-optimized script with timed segments
2. TTS           → ElevenLabs converts script to speech with word-level timestamps
3. MEDIA FETCH   → Pexels API finds matching stock clips for each segment's keywords
4. SUBTITLES     → Generates SRT/ASS with karaoke-style word highlighting
5. ASSEMBLY      → FFmpeg composites: clips + audio + subtitles → final video
6. FORMATTING    → Renders platform-specific versions (aspect ratio, metadata, codec)
7. PUBLISHING    → OAuth-authenticated upload to YouTube/TikTok/X
```

## License

MIT
