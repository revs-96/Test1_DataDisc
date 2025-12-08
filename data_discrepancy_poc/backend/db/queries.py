"""
Database query functions for all CRUD operations.
Provides parameterized queries for security and maintainability.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.db.connection import DatabaseConnection
from backend.utils.logger import logger


class SourceStagingQueries:
    """Queries for source_staging table operations."""
    
    @staticmethod
    def insert(source_system: str, study: str, field_name: str, source_value: str) -> int:
        """Insert a new source staging record."""
        query = """
            INSERT INTO source_staging (source_system, study, field_name, source_value)
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (source_system, study, field_name, source_value))
            result = cursor.fetchone()
            return result['id']
    
    @staticmethod
    def insert_batch(records: List[Dict[str, str]]) -> int:
        """Insert multiple source staging records."""
        query = """
            INSERT INTO source_staging (source_system, study, field_name, source_value)
            VALUES (%s, %s, %s, %s)
        """
        params = [(r['source_system'], r['study'], r['field_name'], r['source_value']) for r in records]
        with DatabaseConnection.get_cursor() as cursor:
            cursor.executemany(query, params)
            return cursor.rowcount
    
    @staticmethod
    def get_unprocessed(limit: int = 50) -> List[Dict[str, Any]]:
        """Get unprocessed source staging records."""
        query = """
            SELECT id, source_system, study, field_name, source_value, ingest_ts
            FROM source_staging
            WHERE processed = FALSE
            ORDER BY ingest_ts ASC
            LIMIT %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (limit,))
            return cursor.fetchall()
    
    @staticmethod
    def mark_processed(staging_id: int, discrepancy_id: Optional[int] = None) -> None:
        """Mark a staging record as processed."""
        query = """
            UPDATE source_staging
            SET processed = TRUE, processed_ts = CURRENT_TIMESTAMP, discrepancy_id = %s
            WHERE id = %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (discrepancy_id, staging_id))
    
    @staticmethod
    def get_all(limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """Get all source staging records with pagination."""
        query = """
            SELECT id, source_system, study, field_name, source_value, ingest_ts, processed, processed_ts
            FROM source_staging
            ORDER BY ingest_ts DESC
            LIMIT %s OFFSET %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (limit, offset))
            return cursor.fetchall()


class DestinationQueries:
    """Queries for destination table operations."""
    
    @staticmethod
    def get(study: str, field_name: str) -> Optional[Dict[str, Any]]:
        """Get a destination record by study and field."""
        query = """
            SELECT id, study, field_name, dest_value, resolution, created_ts, updated_ts
            FROM destination
            WHERE study = %s AND field_name = %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (study, field_name))
            return cursor.fetchone()
    
    @staticmethod
    def get_all(limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """Get all destination records with pagination."""
        query = """
            SELECT id, study, field_name, dest_value, resolution, created_ts, updated_ts
            FROM destination
            ORDER BY study, field_name
            LIMIT %s OFFSET %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (limit, offset))
            return cursor.fetchall()
    
    @staticmethod
    def update(study: str, field_name: str, dest_value: str, resolution: str = None) -> bool:
        """Update a destination record."""
        query = """
            UPDATE destination
            SET dest_value = %s, resolution = %s
            WHERE study = %s AND field_name = %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (dest_value, resolution, study, field_name))
            return cursor.rowcount > 0
    
    @staticmethod
    def upsert(study: str, field_name: str, dest_value: str, resolution: str = None) -> int:
        """Insert or update a destination record."""
        query = """
            INSERT INTO destination (study, field_name, dest_value, resolution)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (study, field_name)
            DO UPDATE SET dest_value = EXCLUDED.dest_value, resolution = EXCLUDED.resolution
            RETURNING id
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (study, field_name, dest_value, resolution))
            result = cursor.fetchone()
            return result['id']


class DiscrepancyQueries:
    """Queries for discrepancy table operations."""
    
    @staticmethod
    def insert(
        study: str,
        field_name: str,
        source_system: str,
        source_value: str,
        dest_value: str,
        discrepancy_score: float,
        rule_flags: str,
        source_staging_id: int
    ) -> int:
        """Insert a new discrepancy record."""
        query = """
            INSERT INTO discrepancy 
            (study, field_name, source_system, source_value, dest_value, discrepancy_score, rule_flags, source_staging_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (
                study, field_name, source_system, source_value, dest_value,
                discrepancy_score, rule_flags, source_staging_id
            ))
            result = cursor.fetchone()
            logger.info(f"Created discrepancy #{result['id']} for study={study}, field={field_name}")
            return result['id']
    
    @staticmethod
    def get_open(limit: int = 100) -> List[Dict[str, Any]]:
        """Get all open discrepancies."""
        query = """
            SELECT id, study, field_name, source_system, source_value, dest_value,
                   discrepancy_score, rule_flags, status, created_ts
            FROM discrepancy
            WHERE status = 'OPEN'
            ORDER BY discrepancy_score DESC, created_ts ASC
            LIMIT %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (limit,))
            return cursor.fetchall()
    
    @staticmethod
    def get_all(status: str = None, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """Get all discrepancies with optional status filter."""
        if status:
            query = """
                SELECT id, study, field_name, source_system, source_value, dest_value,
                       discrepancy_score, rule_flags, status, created_ts, resolved_ts
                FROM discrepancy
                WHERE status = %s
                ORDER BY created_ts DESC
                LIMIT %s OFFSET %s
            """
            params = (status, limit, offset)
        else:
            query = """
                SELECT id, study, field_name, source_system, source_value, dest_value,
                       discrepancy_score, rule_flags, status, created_ts, resolved_ts
                FROM discrepancy
                ORDER BY created_ts DESC
                LIMIT %s OFFSET %s
            """
            params = (limit, offset)
        
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    
    @staticmethod
    def get_by_id(discrepancy_id: int) -> Optional[Dict[str, Any]]:
        """Get a discrepancy by ID."""
        query = """
            SELECT id, study, field_name, source_system, source_value, dest_value,
                   discrepancy_score, rule_flags, status, created_ts, resolved_ts, source_staging_id
            FROM discrepancy
            WHERE id = %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (discrepancy_id,))
            return cursor.fetchone()
    
    @staticmethod
    def resolve(discrepancy_id: int) -> bool:
        """Mark a discrepancy as resolved."""
        query = """
            UPDATE discrepancy
            SET status = 'RESOLVED', resolved_ts = CURRENT_TIMESTAMP
            WHERE id = %s
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (discrepancy_id,))
            return cursor.rowcount > 0
    
    @staticmethod
    def get_stats() -> Dict[str, int]:
        """Get discrepancy statistics."""
        query = """
            SELECT 
                COUNT(*) FILTER (WHERE status = 'OPEN') as open_count,
                COUNT(*) FILTER (WHERE status = 'RESOLVED') as resolved_count,
                COUNT(*) as total_count
            FROM discrepancy
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query)
            return cursor.fetchone()


class FeedbackQueries:
    """Queries for feedback table operations."""
    
    @staticmethod
    def insert(
        discrepancy_id: int,
        action: str,
        comment: str = None,
        new_dest_value: str = None,
        user_id: str = None
    ) -> int:
        """Insert a new feedback record."""
        query = """
            INSERT INTO feedback (discrepancy_id, action, comment, new_dest_value, user_id)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (discrepancy_id, action, comment, new_dest_value, user_id))
            result = cursor.fetchone()
            logger.info(f"Created feedback #{result['id']} for discrepancy #{discrepancy_id}, action={action}")
            return result['id']
    
    @staticmethod
    def get_by_discrepancy(discrepancy_id: int) -> List[Dict[str, Any]]:
        """Get all feedback for a discrepancy."""
        query = """
            SELECT id, discrepancy_id, action, comment, new_dest_value, user_id, created_ts
            FROM feedback
            WHERE discrepancy_id = %s
            ORDER BY created_ts DESC
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query, (discrepancy_id,))
            return cursor.fetchall()
    
    @staticmethod
    def get_all_for_training() -> List[Dict[str, Any]]:
        """Get all feedback records with discrepancy details for model training."""
        query = """
            SELECT 
                f.id, f.action, f.comment, f.new_dest_value,
                d.study, d.field_name, d.source_system, d.source_value, d.dest_value,
                d.discrepancy_score, d.rule_flags
            FROM feedback f
            JOIN discrepancy d ON f.discrepancy_id = d.id
            ORDER BY f.created_ts DESC
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query)
            return cursor.fetchall()
    
    @staticmethod
    def get_stats() -> Dict[str, int]:
        """Get feedback statistics by action type."""
        query = """
            SELECT action, COUNT(*) as count
            FROM feedback
            GROUP BY action
        """
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(query)
            results = cursor.fetchall()
            return {r['action']: r['count'] for r in results}


def resolve_discrepancy_with_feedback(
    discrepancy_id: int,
    action: str,
    comment: str = None,
    new_dest_value: str = None,
    user_id: str = None
) -> Dict[str, Any]:
    """
    Resolve a discrepancy and record feedback in a single transaction.
    If action is OVERWRITE, also updates the destination table.
    """
    discrepancy = DiscrepancyQueries.get_by_id(discrepancy_id)
    if not discrepancy:
        raise ValueError(f"Discrepancy {discrepancy_id} not found")
    
    if discrepancy['status'] == 'RESOLVED':
        raise ValueError(f"Discrepancy {discrepancy_id} is already resolved")
    
    feedback_id = FeedbackQueries.insert(
        discrepancy_id=discrepancy_id,
        action=action,
        comment=comment,
        new_dest_value=new_dest_value,
        user_id=user_id
    )
    
    DiscrepancyQueries.resolve(discrepancy_id)
    
    if action == 'OVERWRITE' and new_dest_value is not None:
        DestinationQueries.update(
            study=discrepancy['study'],
            field_name=discrepancy['field_name'],
            dest_value=new_dest_value,
            resolution='Manually Overwritten by User'
        )
    
    return {
        'discrepancy_id': discrepancy_id,
        'feedback_id': feedback_id,
        'action': action,
        'status': 'RESOLVED'
    }
