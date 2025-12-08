"""
Destination Data API endpoints.
Handles viewing and managing canonical/master data.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.db.queries import DestinationQueries
from backend.utils.logger import logger


router = APIRouter(prefix="/api", tags=["destination"])


class DestinationRecord(BaseModel):
    """Response model for a destination record."""
    id: int
    study: str
    field_name: str
    dest_value: Optional[str]
    resolution: Optional[str]
    created_ts: str
    updated_ts: str


class UpdateDestinationRequest(BaseModel):
    """Request body for updating a destination record."""
    study: str = Field(..., description="Study identifier")
    field_name: str = Field(..., description="Field name")
    dest_value: str = Field(..., description="New destination value")
    resolution: Optional[str] = Field(None, description="Resolution note")


class CreateDestinationRequest(BaseModel):
    """Request body for creating a destination record."""
    study: str = Field(..., description="Study identifier")
    field_name: str = Field(..., description="Field name")
    dest_value: Optional[str] = Field(None, description="Destination value")
    resolution: Optional[str] = Field(None, description="Resolution note")


@router.get("/destination", response_model=dict)
async def get_all_destinations(limit: int = 100, offset: int = 0):
    """
    Get all destination (canonical) records.
    
    Args:
        limit: Maximum number of records to return
        offset: Offset for pagination
    """
    try:
        destinations = DestinationQueries.get_all(limit=limit, offset=offset)
        
        result = []
        for d in destinations:
            result.append({
                "id": d['id'],
                "study": d['study'],
                "field_name": d['field_name'],
                "dest_value": d['dest_value'],
                "resolution": d['resolution'],
                "created_ts": d['created_ts'].isoformat() if d['created_ts'] else None,
                "updated_ts": d['updated_ts'].isoformat() if d['updated_ts'] else None
            })
        
        return {
            "success": True,
            "destinations": result,
            "count": len(result)
        }
        
    except Exception as e:
        logger.error(f"Error fetching destinations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch destinations: {str(e)}"
        )


@router.get("/destination/{study}/{field_name}", response_model=dict)
async def get_destination(study: str, field_name: str):
    """
    Get a specific destination record by study and field name.
    """
    try:
        d = DestinationQueries.get(study, field_name)
        
        if not d:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Destination record not found for study={study}, field={field_name}"
            )
        
        return {
            "success": True,
            "destination": {
                "id": d['id'],
                "study": d['study'],
                "field_name": d['field_name'],
                "dest_value": d['dest_value'],
                "resolution": d['resolution'],
                "created_ts": d['created_ts'].isoformat() if d['created_ts'] else None,
                "updated_ts": d['updated_ts'].isoformat() if d['updated_ts'] else None
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching destination: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch destination: {str(e)}"
        )


@router.put("/destination", response_model=dict)
async def update_destination(request: UpdateDestinationRequest):
    """
    Update a destination record's value.
    """
    try:
        existing = DestinationQueries.get(request.study, request.field_name)
        
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Destination record not found for study={request.study}, field={request.field_name}"
            )
        
        success = DestinationQueries.update(
            study=request.study,
            field_name=request.field_name,
            dest_value=request.dest_value,
            resolution=request.resolution
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update destination record"
            )
        
        return {
            "success": True,
            "message": f"Destination updated for study={request.study}, field={request.field_name}",
            "study": request.study,
            "field_name": request.field_name,
            "new_value": request.dest_value
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating destination: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update destination: {str(e)}"
        )


@router.post("/destination", response_model=dict)
async def create_destination(request: CreateDestinationRequest):
    """
    Create or update a destination record (upsert).
    """
    try:
        record_id = DestinationQueries.upsert(
            study=request.study,
            field_name=request.field_name,
            dest_value=request.dest_value,
            resolution=request.resolution
        )
        
        return {
            "success": True,
            "message": f"Destination created/updated for study={request.study}, field={request.field_name}",
            "id": record_id,
            "study": request.study,
            "field_name": request.field_name
        }
        
    except Exception as e:
        logger.error(f"Error creating destination: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create destination: {str(e)}"
        )


@router.delete("/destination/{study}/{field_name}", response_model=dict)
async def delete_destination(study: str, field_name: str):
    """
    Delete a destination record.
    """
    try:
        from backend.db.connection import DatabaseConnection
        
        existing = DestinationQueries.get(study, field_name)
        
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Destination record not found for study={study}, field={field_name}"
            )
        
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(
                "DELETE FROM destination WHERE study = %s AND field_name = %s",
                (study, field_name)
            )
        
        return {
            "success": True,
            "message": f"Destination deleted for study={study}, field={field_name}"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting destination: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete destination: {str(e)}"
        )
