"""
Discrepancy Management API endpoints.
Handles viewing, resolving, and managing discrepancies.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.db.queries import (
    DiscrepancyQueries, 
    FeedbackQueries, 
    resolve_discrepancy_with_feedback
)
from backend.core.rule_engine import RuleEngine
from backend.utils.logger import logger, log_discrepancy_resolved


router = APIRouter(prefix="/api", tags=["discrepancies"])


class DiscrepancyResponse(BaseModel):
    """Response model for a single discrepancy."""
    id: int
    study: str
    field_name: str
    source_system: str
    source_value: Optional[str]
    dest_value: Optional[str]
    discrepancy_score: float
    rule_flags: Optional[str]
    status: str
    severity: str
    created_ts: str
    resolved_ts: Optional[str] = None


class ResolveRequest(BaseModel):
    """Request body for resolving a discrepancy."""
    discrepancy_id: int = Field(..., description="ID of the discrepancy to resolve")
    action: str = Field(..., description="Resolution action: ACCEPT, OVERWRITE, or FALSE_POSITIVE")
    new_dest_value: Optional[str] = Field(None, description="New destination value (required for OVERWRITE)")
    comment: Optional[str] = Field(None, description="Optional comment explaining the resolution")
    user_id: Optional[str] = Field(None, description="User identifier")


class ResolveResponse(BaseModel):
    """Response for discrepancy resolution."""
    success: bool
    message: str
    discrepancy_id: int
    feedback_id: int
    action: str


@router.get("/discrepancies/open", response_model=dict)
async def get_open_discrepancies(limit: int = 100):
    """
    Get all open discrepancies pending human review.
    
    Returns discrepancies sorted by score (highest first) and creation time.
    """
    try:
        discrepancies = DiscrepancyQueries.get_open(limit=limit)
        
        result = []
        for d in discrepancies:
            severity = RuleEngine.get_severity(d['discrepancy_score'])
            
            result.append({
                "id": d['id'],
                "study": d['study'],
                "field_name": d['field_name'],
                "source_system": d['source_system'],
                "source_value": d['source_value'],
                "dest_value": d['dest_value'],
                "discrepancy_score": round(d['discrepancy_score'], 4),
                "rule_flags": d['rule_flags'],
                "status": d['status'],
                "severity": severity,
                "created_ts": d['created_ts'].isoformat() if d['created_ts'] else None
            })
        
        return {
            "success": True,
            "discrepancies": result,
            "count": len(result)
        }
        
    except Exception as e:
        logger.error(f"Error fetching open discrepancies: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch discrepancies: {str(e)}"
        )


@router.get("/discrepancies", response_model=dict)
async def get_discrepancies(
    status_filter: Optional[str] = None,
    limit: int = 100,
    offset: int = 0
):
    """
    Get all discrepancies with optional status filter.
    
    Args:
        status_filter: Filter by status (OPEN, RESOLVED)
        limit: Maximum number of records
        offset: Offset for pagination
    """
    try:
        discrepancies = DiscrepancyQueries.get_all(
            status=status_filter,
            limit=limit,
            offset=offset
        )
        
        result = []
        for d in discrepancies:
            severity = RuleEngine.get_severity(d['discrepancy_score'])
            
            result.append({
                "id": d['id'],
                "study": d['study'],
                "field_name": d['field_name'],
                "source_system": d['source_system'],
                "source_value": d['source_value'],
                "dest_value": d['dest_value'],
                "discrepancy_score": round(d['discrepancy_score'], 4),
                "rule_flags": d['rule_flags'],
                "status": d['status'],
                "severity": severity,
                "created_ts": d['created_ts'].isoformat() if d['created_ts'] else None,
                "resolved_ts": d['resolved_ts'].isoformat() if d['resolved_ts'] else None
            })
        
        return {
            "success": True,
            "discrepancies": result,
            "count": len(result)
        }
        
    except Exception as e:
        logger.error(f"Error fetching discrepancies: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch discrepancies: {str(e)}"
        )


@router.get("/discrepancies/{discrepancy_id}", response_model=dict)
async def get_discrepancy(discrepancy_id: int):
    """
    Get a specific discrepancy by ID.
    """
    try:
        d = DiscrepancyQueries.get_by_id(discrepancy_id)
        
        if not d:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Discrepancy {discrepancy_id} not found"
            )
        
        feedback = FeedbackQueries.get_by_discrepancy(discrepancy_id)
        
        severity = RuleEngine.get_severity(d['discrepancy_score'])
        
        serialized_feedback = []
        for f in feedback:
            serialized_feedback.append({
                "id": f['id'],
                "action": f['action'],
                "comment": f['comment'],
                "new_dest_value": f['new_dest_value'],
                "user_id": f['user_id'],
                "created_ts": f['created_ts'].isoformat() if f['created_ts'] else None
            })
        
        return {
            "success": True,
            "discrepancy": {
                "id": d['id'],
                "study": d['study'],
                "field_name": d['field_name'],
                "source_system": d['source_system'],
                "source_value": d['source_value'],
                "dest_value": d['dest_value'],
                "discrepancy_score": round(d['discrepancy_score'], 4),
                "rule_flags": d['rule_flags'],
                "status": d['status'],
                "severity": severity,
                "created_ts": d['created_ts'].isoformat() if d['created_ts'] else None,
                "resolved_ts": d['resolved_ts'].isoformat() if d['resolved_ts'] else None
            },
            "feedback": serialized_feedback
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching discrepancy {discrepancy_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch discrepancy: {str(e)}"
        )


@router.post("/discrepancies/resolve", response_model=ResolveResponse)
async def resolve_discrepancy(request: ResolveRequest):
    """
    Resolve a discrepancy with human feedback.
    
    Actions:
    - ACCEPT: Accept the destination value as canonical
    - OVERWRITE: Replace destination value with new value
    - FALSE_POSITIVE: Mark as false positive (not a real discrepancy)
    """
    try:
        valid_actions = ['ACCEPT', 'OVERWRITE', 'FALSE_POSITIVE']
        if request.action.upper() not in valid_actions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid action. Must be one of: {valid_actions}"
            )
        
        if request.action.upper() == 'OVERWRITE' and not request.new_dest_value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="new_dest_value is required for OVERWRITE action"
            )
        
        result = resolve_discrepancy_with_feedback(
            discrepancy_id=request.discrepancy_id,
            action=request.action.upper(),
            comment=request.comment,
            new_dest_value=request.new_dest_value,
            user_id=request.user_id or "anonymous"
        )
        
        log_discrepancy_resolved(
            request.discrepancy_id,
            request.action.upper(),
            request.user_id or "anonymous"
        )
        
        return ResolveResponse(
            success=True,
            message=f"Discrepancy {request.discrepancy_id} resolved with action {request.action.upper()}",
            discrepancy_id=result['discrepancy_id'],
            feedback_id=result['feedback_id'],
            action=result['action']
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resolving discrepancy: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to resolve discrepancy: {str(e)}"
        )


@router.get("/discrepancies/stats", response_model=dict)
async def get_discrepancy_stats():
    """
    Get discrepancy statistics.
    """
    try:
        disc_stats = DiscrepancyQueries.get_stats()
        feedback_stats = FeedbackQueries.get_stats()
        
        return {
            "success": True,
            "discrepancies": {
                "open": disc_stats.get('open_count', 0),
                "resolved": disc_stats.get('resolved_count', 0),
                "total": disc_stats.get('total_count', 0)
            },
            "feedback": feedback_stats
        }
        
    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch statistics: {str(e)}"
        )
