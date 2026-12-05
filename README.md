# SkinSense

A mobile app that gives **non-diagnostic** feedback on facial skin from one photo. It is built as an **Expo (React Native) mobile app** and a **FastAPI backend**, and follows the **MVC** pattern. The user chooses a face photo. The backend checks it and sends it to an AI vision model (Claude). The AI rates four concerns (acne, hyperpigmentation, dark circles and texture) and gives a 0–100 skin health score. The app then shows ingredient suggestions, or recommends a dermatologist if anything is severe. Every result is saved to an **SQLite** database and shown on the History screen.

> SkinSense is for general information only. It is **not** a medical diagnosis.

---

## Directory Layout

```
skinsense/
├── run.py                          entry point (starts backend + frontend together)
├── README.md                       this file
├── .gitignore                      keeps .env, .venv, *.db and caches out of git
│
├── backend/                        FastAPI server (Python)
│   ├── main.py                     creates the app, adds the routes, creates the tables
│   ├── database.py                 SQLite connection + CREATE TABLE
│   ├── requirements.txt            Python packages (pip install -r)
│   ├── .env                        ANTHROPIC_API_KEY (NOT in git, you create it)
│   ├── skinsense.db                SQLite database (NOT in git, created automatically)
│   ├── controllers/
│   │   └── analysis_controller.py  Controller: HTTP routes (/health, /analyse, /analyses)
│   ├── services/                   Model: business logic
│   │   ├── photo_service.py        checks and prepares the photo
│   │   ├── ai_service.py           calls Claude and validates its JSON reply
│   │   ├── advice_service.py       dermatologist rule + ingredient suggestions
│   │   └── rate_limit_service.py   max 5 analyses per minute per IP
│   ├── entities/
│   │   └── analysis.py             Model: Analysis class (one saved result)
│   └── repositories/
│       └── analysis_repo.py        Model: saves and reads analyses in SQLite
│
└── frontend/                       Expo app (React Native, JavaScript)
    ├── index.js                    starts the app
    ├── App.js                      Controller: state + handlers, picks which screen to show
    ├── package.json                JavaScript packages (npm install)
    ├── services/
    │   └── api.js                  Model: talks to the backend (fetch)
    ├── screens/                    Views: what the user sees
    │   ├── WelcomeScreen.js        disclaimer + consent
    │   ├── HomeScreen.js           take/choose photo, send it
    │   ├── ResultsScreen.js        score, concerns, ingredients, referral
    │   ├── HistoryScreen.js        past analyses from the database
    │   └── AboutScreen.js          what the app does and its limits
    └── styles/
        └── theme.js                colours + shared styles
```

---

## Quick Start

### 1. Setup (first time only)

Backend:
```bash
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
Then create `backend/.env` containing:
```
ANTHROPIC_API_KEY=your-key-here
```

Frontend:
```bash
cd frontend
npm install
```

### 2. Connect the phone
1. Connect the laptop and the phone to the **same network**. A phone hotspot set to **Private** works best, because public Wi-Fi blocks the phone.
2. Run `ipconfig` and copy the laptop's **IPv4 address**.
3. Put it in `frontend/services/api.js`:
   ```js
   const Backend_Url = 'http://YOUR-IP:8000';
   ```

### 3. Run
From the `skinsense` folder:
```bash
python run.py
```
This starts the **backend on port 8000** and the **Expo dev server**. Scan the QR code with the **Expo Go** app, and press **Ctrl+C** to stop both.

Tested on Windows (`run.py` uses `.venv\Scripts\python.exe`).

---

## Architecture

```
Phone (Expo Go)
└── View: screens/*.js
    └── Controller: App.js (state + handlers)
        └── Model: services/api.js  ── HTTP ──┐
                                              │
Laptop (FastAPI, port 8000)                   │
└── Controller: controllers/analysis_controller.py  <──┘
    ├── rate_limit_service   → max 5 requests / 60 s per IP
    ├── photo_service        → check photo → prepare photo (base64 JPEG)
    ├── ai_service           → Claude API → validate JSON reply
    ├── advice_service       → dermatologist rule + ingredients
    └── analysis_repo        → Analysis entity → skinsense.db (SQLite)
```

**Why MVC?** Each layer has one job. The screens only display data, App.js only decides what happens when the user taps something, and services/api.js is the only place that talks to the backend. On the backend, the controller only handles HTTP, the services do the logic, and the repository is the only code that touches the database. This makes the code easier to test, change and explain.

**Flow of one analysis:** HomeScreen → `sendPhoto` in App.js → `analysePhoto` in api.js → `POST /analyse` → rate limit → photo checks → AI → advice → save to SQLite → JSON back to the app → ResultsScreen.

---

## Analysis Object

What `POST /analyse` returns (and what is saved, without `ingredients` and `face_found`):

```json
{
  "id": 1,
  "face_found": true,
  "acne": "mild",
  "hyperpigmentation": "none",
  "dark_circles": "moderate",
  "texture": "mild",
  "skin_health_score": 72,
  "summary": "The photo shows signs consistent with mild acne ...",
  "needs_dermatologist": false,
  "ingredients": [
    { "concern": "Acne", "ingredients": ["Salicylic acid", "Benzoyl peroxide (low strength)", "Niacinamide"] }
  ],
  "model": "claude-haiku-5-5",
  "prompt_version": 1
}
```

Each concern is always one of: `none`, `mild`, `moderate`, `severe`.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Check the server is running. Returns `{"status": "ok"}` |
| POST | `/analyse` | Upload one face photo (form field `photo`). Returns the analysis and saves it |
| GET | `/analyses` | List all saved analyses, newest first (used by the History screen) |

Interactive API docs (made automatically by FastAPI): `http://localhost:8000/docs`

---

## Database (SQLite)

File: `backend/skinsense.db`, created automatically on first start by `create_tables()` (`CREATE TABLE IF NOT EXISTS`). Every new user starts with an empty database.

Table `analyses`:

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PK AUTOINCREMENT | Unique id |
| `created_at` | TEXT | Date and time, e.g. `2026-11-24T21:32:45` |
| `acne` | TEXT | none / mild / moderate / severe |
| `hyperpigmentation` | TEXT | none / mild / moderate / severe |
| `dark_circles` | TEXT | none / mild / moderate / severe |
| `texture` | TEXT | none / mild / moderate / severe |
| `skin_health_score` | INTEGER | 0–100 |
| `summary` | TEXT | Short AI summary |
| `needs_dermatologist` | INTEGER | 1 = yes, 0 = no |
| `model` | TEXT | AI model used |
| `prompt_version` | INTEGER | Version of the AI prompt |

All queries use `?` placeholders to prevent SQL injection. **Photos are never stored**, only the results.

---

## Security and Validation

| Check | Where | Error |
|-------|-------|-------|
| Max 5 analyses per minute per IP | `rate_limit_service.py` | 429 |
| Photo size unknown | `photo_service.py` | 400 |
| Photo over 10 MB | `photo_service.py` | 400 |
| File is not an image | `photo_service.py` | 400 |
| Format not JPEG / PNG / WebP | `photo_service.py` | 400 |
| Over 50,000,000 pixels (decompression bomb) | `photo_service.py` | 400 |
| Smaller than 512 × 512 | `photo_service.py` | 400 |
| No clear face in photo | `ai_service.py` | 400 |
| AI reply forced to a fixed JSON schema | `ai_service.py` | n/a |
| AI reply not valid JSON | `ai_service.py` | 502 |
| AI reply missing a required field | `ai_service.py` | 502 |
| Score outside 0–100 | `ai_service.py` | 502 |
| AI key wrong or missing | `ai_service.py` | 500 |
| Cannot reach the AI service | `ai_service.py` | 503 |
| API key kept in `.env`, never in git | `.gitignore` | n/a |

**Error codes:** 4xx means the user's request was the problem (bad photo, too many requests). 5xx means a problem on the server or AI side.

---

## Advice Rules

- **Dermatologist referral:** if **any** concern is `severe`, `needs_dermatologist` is `true` and no ingredients are suggested.
- **Ingredients:** for each concern that is `mild` or `moderate`, suggestions come from a **fixed list** (not from the AI):

| Concern | Ingredients |
|---------|-------------|
| Acne | Salicylic acid, Benzoyl peroxide (low strength), Niacinamide |
| Hyperpigmentation | Vitamin C, Azelaic acid, Niacinamide, Sunscreen (SPF 30 or higher) |
| Dark circles | Caffeine, Vitamin C, Hyaluronic acid |
| Skin texture | Lactic acid or glycolic acid (gentle exfoliants), Retinol, Hyaluronic acid |

---

## Severity Colours

- 🟢 **NONE**: no visible signs
- 🟡 **MILD**: slight signs
- 🟠 **MODERATE**: clear signs
- 🔴 **SEVERE**: strong signs, so a dermatologist is recommended

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | none (required) | Claude API key, stored in `backend/.env` |

## Settings in the code

| Setting | Value | File |
|---------|-------|------|
| `MODEL` | `claude-haiku-5-5` | `services/ai_service.py` |
| `PROMPT_VERSION` | `1` | `services/ai_service.py` |
| `MAX_REQUESTS` / `WINDOW_SECONDS` | `5` / `60` | `services/rate_limit_service.py` |
| `DATABASE_FILE` | `skinsense.db` | `database.py` |
| `Backend_Url` | your laptop IP, port `8000` | `frontend/services/api.js` |

---

## Tech Stack

| Part | Technology |
|------|-----------|
| Mobile app | Expo SDK 58, React Native 0.88, expo-image-picker, expo-file-system |
| Backend | Python, FastAPI 0.162, Uvicorn 0.54 |
| Image checks | Pillow 13 |
| AI | Anthropic Claude (`claude-haiku-5-5`) with structured JSON output |
| Database | SQLite (Python built-in `sqlite3`) |

---

## Evaluation scripts

The scripts in `backend/evaluation/` were used for the model comparison in the dissertation (Chapter 5).
The ACNE04 images are not included because of their licence. Place the dataset in a folder called
`skinsense dataset` next to the `skinsense` folder, then run from `backend/`:

1. `python evaluation/make_sample.py`: picks 25 photos per acne level and makes the no-face controls
2. `python evaluation/compare_models.py`: sends each photo to Claude and NVIDIA and saves results.csv
3. `python evaluation/analyse_results.py`: calculates the metrics and draws the charts

Install the extra package first: `pip install -r evaluation/requirements.txt`
