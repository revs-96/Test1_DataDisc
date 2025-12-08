"""
Background Worker for automatic discrepancy detection.
Polls source_staging table and processes unprocessed records.
"""

import time
import threading
from typing import Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.db.queries import SourceStagingQueries
from backend.core.discrepancy_detector import get_detector
from backend.utils.config import config
from backend.utils.logger import logger, log_worker_poll


class DiscrepancyWorker:
    """
    Background worker that continuously polls for unprocessed source data
    and runs discrepancy detection.
    """
    
    def __init__(
        self,
        poll_interval: int = None,
        batch_size: int = None
    ):
        """
        Initialize the worker.
        
        Args:
            poll_interval: Seconds between polling cycles
            batch_size: Number of records to process per cycle
        """
        self.poll_interval = poll_interval or config.worker.poll_interval_seconds
        self.batch_size = batch_size or config.worker.batch_size
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._detector = None
    
    def start(self):
        """Start the background worker in a separate thread."""
        if self._running:
            logger.warning("Worker is already running")
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"Worker started (poll_interval={self.poll_interval}s, batch_size={self.batch_size})")
    
    def stop(self):
        """Stop the background worker."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Worker stopped")
    
    def _run_loop(self):
        """Main worker loop."""
        while self._running:
            try:
                self._process_batch()
            except Exception as e:
                logger.error(f"Worker error: {e}")
            
            time.sleep(self.poll_interval)
    
    def _process_batch(self):
        """Process a batch of unprocessed records."""
        try:
            records = SourceStagingQueries.get_unprocessed(limit=self.batch_size)
        except Exception as e:
            logger.error(f"Failed to fetch unprocessed records: {e}")
            return
        
        if not records:
            log_worker_poll(0, 0)
            return
        
        if self._detector is None:
            self._detector = get_detector()
        
        processed_count = 0
        discrepancy_count = 0
        
        for record in records:
            try:
                result = self._detector.detect_and_create(dict(record))
                processed_count += 1
                
                if result and result.get('status') == 'OPEN':
                    discrepancy_count += 1
                    
            except Exception as e:
                logger.error(
                    f"Error processing record {record.get('id')}: {e}"
                )
        
        log_worker_poll(processed_count, len(records) - processed_count)
        
        if discrepancy_count > 0:
            logger.info(f"Created {discrepancy_count} new discrepancies from {processed_count} records")
    
    def process_single(self, staging_id: int) -> Optional[dict]:
        """
        Process a single staging record immediately.
        
        Args:
            staging_id: ID of the staging record
        
        Returns:
            Discrepancy result or None
        """
        from backend.db.connection import DatabaseConnection
        
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute(
                """
                SELECT id, source_system, study, field_name, source_value, ingest_ts
                FROM source_staging
                WHERE id = %s
                """,
                (staging_id,)
            )
            record = cursor.fetchone()
        
        if not record:
            logger.warning(f"Staging record {staging_id} not found")
            return None
        
        if self._detector is None:
            self._detector = get_detector()
        
        return self._detector.detect_and_create(dict(record))


worker_instance: Optional[DiscrepancyWorker] = None


def get_worker() -> DiscrepancyWorker:
    """Get or create the singleton worker instance."""
    global worker_instance
    if worker_instance is None:
        worker_instance = DiscrepancyWorker()
    return worker_instance


def start_worker():
    """Start the background worker."""
    worker = get_worker()
    worker.start()


def stop_worker():
    """Stop the background worker."""
    global worker_instance
    if worker_instance:
        worker_instance.stop()
        worker_instance = None
