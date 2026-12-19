# frontend

React + Vite + Tailwind v4 + recharts. Talks to the backend only via REST API.
Screens: Yüklə (`/`), Sənədlər (`/documents`), Sənəd kartı (`/documents/:id`), Yoxlama növbəsi (`/review`), İdarə paneli (`/dashboard`).

```powershell
cd frontend
npm install
copy .env.example .env   # VITE_API_URL=http://localhost:8000 (optional, this is the default)
npm run dev              # http://localhost:5173
npm run build            # production build into dist/
```

Backend must be running at `VITE_API_URL` with CORS enabled.
