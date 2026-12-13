# PostGate AI

**AI content with an approval gate.**

PostGate AI is an AI-powered social media content generation and publishing workflow platform designed for businesses.

It enables businesses to generate platform-specific social media content using AI, review and edit generated drafts, approve content before publishing, and manage immediate or scheduled publishing workflows through a centralized dashboard.

### Live Application

- **Frontend:** https://postgate-ai.vercel.app
- **Backend API:** https://postgate-ai.onrender.com
- **API Health:** https://postgate-ai.onrender.com/api/health

## Key Features

### 1. AI Content Generation
- Generate social media content using Google Gemini.
- Use LangGraph to structure the content generation workflow.
- Generate content based on business information, topic, objective, and target platforms.
- Validate generated claims against available business information.

### 2. Content Review and Editing
- Review AI-generated content before publishing.
- Edit existing drafts and create new content versions.
- Regenerate content when needed.
- Review claim verification warnings.

### 3. Approval Workflow
- Approve or reject generated content versions.
- Maintain version-specific approval records.
- Ensure content is approved before it enters the publishing workflow.

### 4. Publishing Automation
- Support immediate and scheduled publishing workflows.
- Process publishing jobs using Redis and RQ background workers.
- Automatically retry failed publishing attempts.
- Prevent duplicate publishing jobs.
- Maintain publishing attempt history.

### 5. Dashboard and Post Tracking
- View post counts and publishing statuses.
- Monitor recent posts from a centralized dashboard.
- Inspect content versions and approval history.
- Track publishing attempts and job status.
- Automatically refresh dashboard and post details.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Routing | React Router |
| Data Fetching | TanStack Query |
| Backend | Python, FastAPI, Pydantic |
| AI | Google Gemini, LangGraph |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Background Jobs | Redis, RQ |
| Testing | pytest, ESLint, TypeScript |
| Deployment | Vercel, Render |
| CI/CD | GitHub Actions |


## System Architecture

```text
                    Browser
                       |
                       v
             React + TypeScript Frontend
                       |
                       v
                 FastAPI Backend
                       |
          +------------+------------+
          |            |            |
          v            v            v
     Gemini +      PostgreSQL    Redis + RQ
     LangGraph         |            |
          |       Posts, Versions   |
          |       Approvals, Jobs   |
          |       Attempt History   |
          |                         |
          |                +--------+--------+
          |                |                 |
          |                v                 v
          |          RQ Worker       Publishing Dispatcher
          |                |                 |
          +----------------+-----------------+
                           |
                           v
                  Publishing Workflow
```

### Architecture Overview

1. **Frontend:** React and TypeScript provide the user interface for content creation, review, approvals, dashboard monitoring, and post details.
2. **Backend:** FastAPI exposes APIs and coordinates content generation, version management, approvals, and publishing workflows.
3. **AI Layer:** Google Gemini generates content, while LangGraph structures the generation workflow.
4. **Database:** PostgreSQL stores business information, posts, content versions, approval records, publishing jobs, and attempt history.
5. **Background Processing:** Redis and RQ support asynchronous publishing jobs.
6. **Scheduling:** The dispatcher identifies due publishing jobs and sends them for background execution.

## Project Structure

```text
postgate-ai/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── workers/
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── start.sh
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── lib/
│   │   ├── pages/
│   │   └── types/
│   ├── package.json
│   └── package-lock.json
├── docker-compose.yml
├── .env.example
└── README.md
```

### Backend

- `app/core/` — Database configuration and dependencies.
- `app/models/` — Database models.
- `app/schemas/` — API request and response schemas.
- `app/services/` — Content generation, claim verification, approvals, versioning, and publishing logic.
- `app/workers/` — Background publishing worker and scheduled-job dispatcher.
- `app/main.py` — FastAPI application and API routes.
- `alembic/` — Database migration scripts.
- `tests/` — Automated backend tests.

### Frontend

- `components/` — Reusable interface components.
- `pages/` — Login, content creation, review, dashboard, and post details pages.
- `lib/` — API client and query configuration.
- `types/` — TypeScript API types.

## Installation and Local Setup

### Prerequisites
- Python 3.11
- Node.js 22 and npm
- Docker and Docker Compose
- Google Gemini API key

### 1. Clone the Repository

git clone https://github.com/ajeetsherkar/postgate-ai.git
cd postgate-ai

### 2. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Configure your Gemini API key and model in the .env file.

For local development, use:
- DATABASE_URL: postgresql+psycopg://postgate:postgate_dev@localhost:5433/postgate
- REDIS_URL: redis://localhost:6379/0
- FRONTEND_ORIGIN: http://localhost:5173
- VITE_API_URL: http://localhost:8000

Never commit your .env file or expose API keys.

Note: Use localhost:5433 when the backend runs directly on your Mac. Use db:5432 when the backend runs inside Docker Compose.

### 3. Start PostgreSQL and Redis

```bash
docker compose up -d db redis
```


### 4. Start the Backend API

Open a terminal from the project root:

cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

Load the environment variables from the project root:

set -a
source ../.env
set +a

Run database migrations:

```bash
alembic -c alembic.ini upgrade head
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload --port 8000
```

API documentation: http://localhost:8000/docs

### 5. Start the Background Worker

Open another terminal from the project root:

cd backend
source .venv/bin/activate
set -a
source ../.env
set +a

Start the RQ publishing worker:

```bash
python -m app.workers.run
```

### 6. Start the Publishing Dispatcher

Open another terminal from the project root:

cd backend
source .venv/bin/activate
set -a
source ../.env
set +a

Start the dispatcher:

```bash
python -m app.workers.dispatcher
```

The worker processes publishing jobs, while the dispatcher checks for scheduled jobs and queues them for execution.

### 7. Start the Frontend

Open another terminal from the project root:

cd frontend
npm ci

Create the frontend environment file:

echo "VITE_API_URL=http://localhost:8000" > .env.local

Start the Vite development server:

```bash
npm run dev
```

Open the application at:

http://localhost:5173

## Testing

### Backend Tests

Run from the repository root:

cd backend
DATABASE_URL="sqlite:////tmp/postgate_tests.db" python -m pytest -q

### Frontend Linting

Run from the repository root:

cd frontend
npm run lint

### Frontend Production Build

Run from the repository root:

```bash
(cd frontend && npm run build)
```

## Continuous Integration

PostGate AI uses GitHub Actions for automated quality checks.

The CI workflow runs on pushes and pull requests targeting the main branch.

It validates:

- Backend automated tests using pytest.
- Frontend code quality using ESLint.
- TypeScript compilation.
- Frontend production build using Vite.

Workflow configuration: `.github/workflows/ci.yml`

## Deployment

PostGate AI is deployed using the following services:

- **Frontend:** Vercel
- **Backend API:** Render
- **Database:** PostgreSQL
- **Background Jobs:** Redis and RQ
- **Scheduled Processing:** Publishing dispatcher

### Deployment URLs

- Frontend: https://postgate-ai.vercel.app
- Backend: https://postgate-ai.onrender.com
- Health endpoint: https://postgate-ai.onrender.com/api/health

Production environment variables and credentials are configured through the respective deployment platforms.

## Publishing Integration Status

The current Facebook and Instagram publishing implementations use mock publishers to demonstrate and test the publishing workflow.

Real publishing to Facebook and Instagram accounts is not currently integrated.

Live social media publishing would require Meta developer application configuration, account authorization, appropriate permissions, access tokens, and integration with the official Meta APIs.

## Security and Reliability

- Environment secrets are excluded from Git.
- Generation requests use Redis-backed rate limiting.
- Content approval is required before publishing.
- Duplicate publishing jobs are protected against.
- Failed publishing attempts support retry handling.
- Publishing attempt history is maintained for tracking.
## Author

**Ajeet Sherkar**

B.Tech — Artificial Intelligence and Machine Learning

Sanjivani University, Maharashtra, India

- GitHub: https://github.com/ajeetsherkar
- Project Repository: https://github.com/ajeetsherkar/postgate-ai

---

Built as part of an AI engineering internship technical evaluation.
