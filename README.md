# Smart Room Management System — Starter

## Stack
- Frontend: React + Vite
- Backend: FastAPI + SQLAlchemy
- Database: PostgreSQL

## 1. Create the PostgreSQL database
In pgAdmin, connect to your local PostgreSQL server and create a database named `smart_room_db`.
Use the same password you chose during PostgreSQL installation.

## 2. Backend setup (PowerShell)
Open PowerShell in the `backend` folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and replace `YOUR_POSTGRES_PASSWORD` with your PostgreSQL password.
If PowerShell blocks activation, run:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
Then activate again.

Start the API:
```powershell
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs to test the API.

### AI voice assistant
To enable the dashboard's AI voice assistant, add these settings to `backend/.env`:

```env
ASSISTANT_API_KEY=your-openai-compatible-api-key
ASSISTANT_BASE_URL=https://api.openai.com/v1
ASSISTANT_MODEL=gpt-4o-mini
```

Keep the API key in the backend environment file; do not put it in frontend code. Restart the backend after configuring it. The assistant sends the user's message and the selected room's latest sensor readings/device states to the configured AI provider. Voice input is recorded in the browser, converted to a mono 16 kHz WAV clip (up to 20 seconds), and sent to the backend/provider; spoken replies use browser speech synthesis. Microphone access requires browser permission and a secure context (HTTPS or localhost).

The AI provider account must have API credits and available rate limits. The assistant reports provider quota errors in the dashboard.

## 3. Frontend setup (new PowerShell window)
Open PowerShell in the `frontend` folder:

```powershell
npm install
Copy-Item .env.example .env
npm run dev
```
Open the URL printed by Vite (normally http://localhost:5173).

## 4. Run both
Keep the backend and frontend terminals open. The website calls the backend, and the backend reads/writes PostgreSQL.

## Initial API endpoints
- `GET /api/health`
- `GET /api/readings/latest`
- `GET /api/readings`
- `POST /api/readings`
- `GET /api/devices`
- `PATCH /api/devices/{device_id}`

The backend creates the initial tables automatically on first start. This is a development starter; before deployment, add authentication, migrations, role-based permissions, HTTPS, and secure secrets management.
