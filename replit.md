# Data Discrepancy Detection POC

## Project Overview
An AI/ML-powered data discrepancy detection system with human-in-the-loop feedback for identifying and resolving conflicts between source and destination data tables. This is a complete application that can be downloaded and run locally with PostgreSQL.

## Project Structure
```
data_discrepancy_poc/
├── README.md              # Complete setup and usage instructions
├── requirements.txt       # Python dependencies
├── backend/
│   ├── main.py           # FastAPI application entry
│   ├── api/              # REST API endpoints
│   │   ├── ingestion_api.py     # Data ingestion endpoints
│   │   ├── discrepancy_api.py   # Discrepancy management endpoints
│   │   └── destination_api.py   # Destination data endpoints
│   ├── core/             # Detection logic
│   │   ├── preprocessor.py      # Data normalization
│   │   ├── rule_engine.py       # Rule-based detection
│   │   ├── feature_engineering.py # ML feature generation
│   │   └── discrepancy_detector.py # Main detection orchestrator
│   ├── ml/               # Machine learning models
│   │   ├── embeddings_model.py  # Sentence transformers (optional)
│   │   ├── classifier_model.py  # LightGBM classifier
│   │   ├── train_classifier.py  # Training script
│   │   └── training_data.csv    # Initial training data
│   ├── db/               # Database schema and queries
│   │   ├── connection.py        # Database connection pool
│   │   ├── queries.py           # SQL query functions
│   │   ├── init_schema.sql      # Database schema
│   │   └── seed_data.sql        # Sample data
│   ├── worker/           # Background processing
│   │   └── discrepancy_worker.py # Background polling worker
│   └── utils/            # Configuration and logging
│       ├── config.py            # Configuration settings
│       └── logger.py            # Logging utilities
└── frontend/
    └── index.html        # Modern UI with floating cards
```

## Key Features
- **Rule-based detection**: Exact match, null checks, date parsing, Levenshtein fuzzy matching
- **ML-based detection**: LightGBM classifier with optional sentence-transformers embeddings
- **Human-in-the-loop**: Review UI with Accept/Overwrite/False Positive actions
- **Continuous learning**: Model retraining from feedback data
- **Modern UI**: Colorful dashboard with animations and responsive design

## Technology Stack
- **Backend**: Python 3.11, FastAPI, uvicorn
- **Database**: PostgreSQL with psycopg2
- **ML**: LightGBM, scikit-learn (sentence-transformers optional)
- **Frontend**: HTML/CSS/JavaScript with Tailwind CSS
- **Background Processing**: APScheduler

## API Endpoints
- `POST /api/ingest` - Ingest source data
- `GET /api/discrepancies/open` - Get open discrepancies
- `GET /api/discrepancies/stats` - Get statistics
- `POST /api/discrepancies/resolve` - Resolve with feedback
- `GET /api/destination` - View canonical data

## Local Setup Instructions (for downloaded project)
1. Create PostgreSQL database: `data_discrepancy_poc`
2. Run schema: `psql -d data_discrepancy_poc -f backend/db/init_schema.sql`
3. Load seed data: `psql -d data_discrepancy_poc -f backend/db/seed_data.sql`
4. Install dependencies: `pip install -r requirements.txt`
5. Configure database in `backend/utils/config.py` or set environment variables
6. Run: `python -m backend.main`

## Environment Variables
- `DATABASE_URL` or `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` - Database connection
- `API_PORT` - Server port (default: 5000)
- `DEBUG` - Enable debug mode (default: True)

## Recent Changes
- 2025-12-08: Fixed router prefix configuration - all routers now correctly use /api prefix
- 2025-12-08: Fixed route ordering for /discrepancies/stats endpoint
- 2025-12-08: Updated config to support both DATABASE_URL and individual PG* environment variables
- 2025-12-08: Application runs on port 5000 for Replit compatibility
