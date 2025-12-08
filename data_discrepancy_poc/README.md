# Data Discrepancy Detection POC

An AI/ML-powered data discrepancy detection system with human-in-the-loop feedback for identifying and resolving conflicts between source and destination data tables.

## Features

- **Rule-Based Detection**: Exact match, null checks, date difference, and Levenshtein fuzzy matching
- **ML-Based Classification**: Sentence-transformers embeddings + LightGBM classifier
- **Human-in-the-Loop**: Review interface for discrepancy resolution with feedback collection
- **Continuous Learning**: Model retraining from accumulated feedback data
- **Modern UI**: Colorful, responsive dashboard with floating cards and animations
- **RESTful API**: Complete API endpoints for all operations

## Architecture

```
Source Data → Ingest API → Staging Table → Worker (Poll & Detect)
                                              ↓
                              Preprocessor → Rule Engine → Feature Engineering
                                              ↓
                              ML Classifier → Discrepancy Detection
                                              ↓
                              Create Ticket → Human Review UI → Feedback
                                              ↓
                              Update Destination → Retrain Model (Periodic)
```

## Prerequisites

- Python 3.9 or higher
- PostgreSQL 12 or higher
- pip (Python package manager)

## Installation

### 1. Clone/Download the Project

Download the entire `data_discrepancy_poc` folder to your local machine.

### 2. Create Virtual Environment (Recommended)

```bash
cd data_discrepancy_poc
python -m venv venv

# On Windows
venv\Scripts\activate

# On macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Setup PostgreSQL Database

#### Create the database:

```sql
-- Connect to PostgreSQL as superuser
psql -U postgres

-- Create the database
CREATE DATABASE data_discrepancy_poc;

-- Connect to the new database
\c data_discrepancy_poc
```

#### Run the schema script:

```bash
psql -U postgres -d data_discrepancy_poc -f backend/db/init_schema.sql
```

#### Load sample data:

```bash
psql -U postgres -d data_discrepancy_poc -f backend/db/seed_data.sql
```

### 5. Configure Database Connection

Edit `backend/utils/config.py` or set environment variables:

```python
# In config.py, update DatabaseConfig:
host: str = "localhost"
port: int = 5432
database: str = "data_discrepancy_poc"
user: str = "postgres"
password: str = "your_password"
```

Or use environment variables:
```bash
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=data_discrepancy_poc
export DB_USER=postgres
export DB_PASSWORD=your_password
```

## Running the Application

### Start the Server

```bash
cd data_discrepancy_poc
python -m backend.main
```

Or using uvicorn directly:
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 5000 --reload
```

The application will be available at:
- **Frontend UI**: http://localhost:5000
- **API Docs**: http://localhost:5000/docs
- **Health Check**: http://localhost:5000/health

## API Endpoints

### Data Ingestion
- `POST /api/ingest` - Ingest multiple source records
- `POST /api/ingest/single` - Ingest a single source record
- `GET /api/staging` - View staging records

### Discrepancy Management
- `GET /api/discrepancies/open` - Get open discrepancies
- `GET /api/discrepancies` - Get all discrepancies with filters
- `GET /api/discrepancies/{id}` - Get specific discrepancy
- `POST /api/discrepancies/resolve` - Resolve a discrepancy
- `GET /api/discrepancies/stats` - Get statistics

### Destination Data
- `GET /api/destination` - Get all canonical records
- `GET /api/destination/{study}/{field}` - Get specific record
- `POST /api/destination` - Create/update record
- `PUT /api/destination` - Update record
- `DELETE /api/destination/{study}/{field}` - Delete record

## Usage Examples

### Ingest Source Data

```bash
curl -X POST "http://localhost:5000/api/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "records": [
      {
        "source_system": "source1",
        "study": "1001",
        "field_name": "Rand Date",
        "source_value": "20/05/2024"
      }
    ]
  }'
```

### Get Open Discrepancies

```bash
curl "http://localhost:5000/api/discrepancies/open"
```

### Resolve a Discrepancy

```bash
curl -X POST "http://localhost:5000/api/discrepancies/resolve" \
  -H "Content-Type: application/json" \
  -d '{
    "discrepancy_id": 1,
    "action": "ACCEPT",
    "comment": "Destination value is correct",
    "user_id": "admin"
  }'
```

## Training the ML Model

To train the LightGBM classifier with the training data:

```bash
python -m backend.ml.train_classifier
```

This will:
1. Load training data from `backend/ml/training_data.csv`
2. Generate features for each sample
3. Train a LightGBM model
4. Save the model to `backend/ml/model_store/classifier/lgb_model.txt`

### Retrain with Feedback Data

After accumulating feedback, you can export and retrain:

```python
from backend.ml.train_classifier import export_feedback_to_csv, main

# Export feedback to CSV
export_feedback_to_csv()

# Retrain the model (update training_data.csv first)
main()
```

## Project Structure

```
data_discrepancy_poc/
├── README.md
├── requirements.txt
├── backend/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application entry point
│   ├── api/
│   │   ├── __init__.py
│   │   ├── ingestion_api.py       # Data ingestion endpoints
│   │   ├── discrepancy_api.py     # Discrepancy management endpoints
│   │   └── destination_api.py     # Destination data endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── preprocessor.py        # Data normalization
│   │   ├── rule_engine.py         # Rule-based detection
│   │   ├── feature_engineering.py # ML feature generation
│   │   └── discrepancy_detector.py # Main detection orchestrator
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── embeddings_model.py    # Sentence transformers
│   │   ├── classifier_model.py    # LightGBM classifier
│   │   ├── train_classifier.py    # Training script
│   │   ├── training_data.csv      # Initial training data
│   │   └── model_store/           # Saved models
│   ├── db/
│   │   ├── __init__.py
│   │   ├── connection.py          # Database connection pool
│   │   ├── queries.py             # SQL query functions
│   │   ├── init_schema.sql        # Database schema
│   │   └── seed_data.sql          # Sample data
│   ├── worker/
│   │   ├── __init__.py
│   │   └── discrepancy_worker.py  # Background processing worker
│   └── utils/
│       ├── config.py              # Configuration settings
│       └── logger.py              # Logging utilities
└── frontend/
    └── index.html                 # Web UI
```

## Configuration Options

Edit `backend/utils/config.py`:

```python
# ML Settings
discrepancy_threshold: float = 0.5    # Score threshold for creating tickets
fuzzy_high_threshold: float = 0.95    # High similarity threshold
fuzzy_medium_threshold: float = 0.75  # Medium similarity threshold

# Worker Settings
poll_interval_seconds: int = 10       # Polling frequency
batch_size: int = 50                  # Records per batch

# API Settings
host: str = "0.0.0.0"
port: int = 5000
debug: bool = True
```

## Troubleshooting

### Database Connection Issues

1. Verify PostgreSQL is running:
   ```bash
   psql -U postgres -c "SELECT 1"
   ```

2. Check database exists:
   ```bash
   psql -U postgres -c "\l" | grep data_discrepancy_poc
   ```

3. Verify credentials in config.py

### Model Loading Issues

If embeddings model fails to load:
```bash
pip install --upgrade sentence-transformers torch
```

### Permission Issues

Ensure your PostgreSQL user has proper permissions:
```sql
GRANT ALL PRIVILEGES ON DATABASE data_discrepancy_poc TO your_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO your_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO your_user;
```

## License

MIT License - Free for personal and commercial use.

## Support

For issues or questions, refer to the API documentation at `/docs` endpoint.
