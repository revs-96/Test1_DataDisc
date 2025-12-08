"""
Data Ingestion API endpoints.
Handles incoming source data and staging.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.db.queries import SourceStagingQueries
from backend.utils.logger import logger, log_ingestion


router = APIRouter(prefix="/api", tags=["ingestion"])


class SourceRecord(BaseModel):
    """Single source data record."""
    source_system: str = Field(..., description="Source system identifier (e.g., 'source1', 'source2')")
    study: str = Field(..., description="Study identifier")
    field_name: str = Field(..., description="Field name")
    source_value: Optional[str] = Field(None, description="Value from source system")


class IngestRequest(BaseModel):
    """Request body for data ingestion."""
    records: List[SourceRecord] = Field(..., description="List of source records to ingest")


class IngestResponse(BaseModel):
    """Response for data ingestion."""
    success: bool
    message: str
    records_ingested: int
    record_ids: List[int]


class SingleIngestRequest(BaseModel):
    """Request body for single record ingestion."""
    source_system: str = Field(..., description="Source system identifier")
    study: str = Field(..., description="Study identifier")
    field_name: str = Field(..., description="Field name")
    source_value: Optional[str] = Field(None, description="Value from source system")


@router.post("/ingest", response_model=IngestResponse)
async def ingest_data(request: IngestRequest):
    """
    Ingest source data records into the staging table.
    
    The worker will automatically pick up these records and process them
    for discrepancy detection.
    """
    try:
        if not request.records:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No records provided for ingestion"
            )
        
        record_ids = []
        source_systems = set()
        
        for record in request.records:
            record_id = SourceStagingQueries.insert(
                source_system=record.source_system,
                study=record.study,
                field_name=record.field_name,
                source_value=record.source_value or ""
            )
            record_ids.append(record_id)
            source_systems.add(record.source_system)
        
        for source in source_systems:
            count = sum(1 for r in request.records if r.source_system == source)
            log_ingestion(source, count)
        
        return IngestResponse(
            success=True,
            message=f"Successfully ingested {len(record_ids)} records",
            records_ingested=len(record_ids),
            record_ids=record_ids
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ingestion error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest data: {str(e)}"
        )


@router.post("/ingest/single", response_model=dict)
async def ingest_single_record(request: SingleIngestRequest):
    """
    Ingest a single source data record.
    """
    try:
        record_id = SourceStagingQueries.insert(
            source_system=request.source_system,
            study=request.study,
            field_name=request.field_name,
            source_value=request.source_value or ""
        )
        
        log_ingestion(request.source_system, 1)
        
        return {
            "success": True,
            "message": "Record ingested successfully",
            "record_id": record_id
        }
        
    except Exception as e:
        logger.error(f"Single ingestion error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest record: {str(e)}"
        )


@router.get("/staging", response_model=dict)
async def get_staging_records(
    limit: int = 100,
    offset: int = 0,
    unprocessed_only: bool = False
):
    """
    Get source staging records.
    
    Args:
        limit: Maximum number of records to return
        offset: Offset for pagination
        unprocessed_only: If True, return only unprocessed records
    """
    try:
        if unprocessed_only:
            records = SourceStagingQueries.get_unprocessed(limit=limit)
        else:
            records = SourceStagingQueries.get_all(limit=limit, offset=offset)
        
        serialized_records = []
        for record in records:
            serialized_record = {}
            for key, value in record.items():
                if hasattr(value, 'isoformat'):
                    serialized_record[key] = value.isoformat()
                else:
                    serialized_record[key] = value
            serialized_records.append(serialized_record)
        
        return {
            "success": True,
            "records": serialized_records,
            "count": len(serialized_records)
        }
        
    except Exception as e:
        logger.error(f"Error fetching staging records: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch staging records: {str(e)}"
        )
