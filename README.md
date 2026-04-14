# DTR Calculator

This project contains:

- `backend/`: Django API with SQLite storage for DTR records
- `frontend/`: React app for encoding daily records and viewing totals

## Rules currently implemented

- Actual worked hours are computed from `time_out - time_in`
- A `1 hour` lunch break is automatically deducted when the rendered time reaches `5 hours` or more
- Accredited hours are configurable per day, defaulting to `2`
- Daily credited hours are capped at `10`
- Daily target is fixed at `10 hours`
- Weekly totals are grouped by ISO week so you can compare against a `40 hour` target for a 4-day week
- File import supports `.xlsx`, `.csv`, and `.txt` with column headers

## Backend run

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Frontend run

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` and calls the Django API at `http://127.0.0.1:8000/api`.

## Import format

Accepted headers:

- `date` or `work_date`
- `time_in`
- `time_out`
- `accredited_hours` optional
- `notes` optional

Example:

```text
date,time_in,time_out,accredited_hours,notes
2026-04-14,08:00,18:00,2,Normal day
2026-04-15,08:15,17:30,0,Late arrival
```
