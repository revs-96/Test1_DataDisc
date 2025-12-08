# Data Discrepancy Detection POC

## Project Overview
An AI/ML-powered data discrepancy detection system with human-in-the-loop feedback for identifying and resolving conflicts between source and destination data tables. This is a complete application designed to be downloaded and run locally with PostgreSQL.

## Project Structure
```
data_discrepancy_poc/
├── README.md              # Complete setup and usage instructions
├── requirements.txt       # Python dependencies
├── backend/
│   ├── main.py           # FastAPI application entry
│   ├── api/              # REST API endpoints
│   ├── core/             # Detection logic (rules, features, detector)
│   ├── ml/               # Machine learning models
│   ├── db/               # Database schema and queries
│   ├── worker/           # Background processing
│   └── utils/            # Configuration and logging
└── frontend/
    └── index.html        # Modern UI with floating cards
```

## Key Features
- Rule-based detection: exact match, null checks, date parsing, Levenshtein fuzzy matching
- ML-based detection: sentence-transformers embeddings + LightGBM classifier
- Human-in-the-loop: Review UI with Accept/Overwrite/False Positive actions
- Continuous learning: Model retraining from feedback data
- Modern UI: Colorful dashboard with animations and responsive design

## Technology Stack
- **Backend**: Python 3.9+, FastAPI, uvicorn
- **Database**: PostgreSQL with psycopg2
- **ML**: sentence-transformers, LightGBM, scikit-learn
- **Frontend**: HTML/CSS/JavaScript with Tailwind CSS
- **Background Processing**: APScheduler

## Local Setup Instructions
1. Create PostgreSQL database: `data_discrepancy_poc`
2. Run schema: `psql -d data_discrepancy_poc -f backend/db/init_schema.sql`
3. Load seed data: `psql -d data_discrepancy_poc -f backend/db/seed_data.sql`
4. Install dependencies: `pip install -r requirements.txt`
5. Configure database in `backend/utils/config.py`
6. Run: `python -m backend.main`

## API Endpoints
- `POST /api/ingest` - Ingest source data
- `GET /api/discrepancies/open` - Get open discrepancies
- `POST /api/discrepancies/resolve` - Resolve with feedback
- `GET /api/destination` - View canonical data
