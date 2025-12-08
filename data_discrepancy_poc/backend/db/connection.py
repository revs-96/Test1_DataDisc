"""
Database connection management for PostgreSQL.
Provides connection pooling and context managers for safe database operations.
"""

import psycopg2
from psycopg2 import pool, extras
from contextlib import contextmanager
from typing import Optional, Generator, Any
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.utils.config import config
from backend.utils.logger import logger


class DatabaseConnection:
    """Manages PostgreSQL database connections with connection pooling."""
    
    _pool: Optional[pool.ThreadedConnectionPool] = None
    
    @classmethod
    def initialize_pool(cls, min_connections: int = 1, max_connections: int = 10) -> None:
        """
        Initialize the connection pool.
        
        Args:
            min_connections: Minimum number of connections to maintain
            max_connections: Maximum number of connections allowed
        """
        if cls._pool is not None:
            return
        
        try:
            if config.db.database_url:
                cls._pool = pool.ThreadedConnectionPool(
                    min_connections,
                    max_connections,
                    dsn=config.db.connection_string
                )
            else:
                cls._pool = pool.ThreadedConnectionPool(
                    min_connections,
                    max_connections,
                    host=config.db.host,
                    port=config.db.port,
                    database=config.db.database,
                    user=config.db.user,
                    password=config.db.password
                )
            logger.info(f"Database connection pool initialized: {config.db.host}:{config.db.port}/{config.db.database}")
        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise
    
    @classmethod
    def close_pool(cls) -> None:
        """Close all connections in the pool."""
        if cls._pool is not None:
            cls._pool.closeall()
            cls._pool = None
            logger.info("Database connection pool closed")
    
    @classmethod
    @contextmanager
    def get_connection(cls) -> Generator[psycopg2.extensions.connection, None, None]:
        """
        Get a database connection from the pool.
        
        Yields:
            PostgreSQL connection object
        """
        if cls._pool is None:
            cls.initialize_pool()
        
        conn = None
        try:
            conn = cls._pool.getconn()
            yield conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            raise
        finally:
            if conn is not None:
                cls._pool.putconn(conn)
    
    @classmethod
    @contextmanager
    def get_cursor(cls, commit: bool = True, cursor_factory=None) -> Generator[psycopg2.extensions.cursor, None, None]:
        """
        Get a database cursor with automatic connection management.
        
        Args:
            commit: Whether to commit the transaction on success
            cursor_factory: Optional cursor factory (e.g., RealDictCursor)
        
        Yields:
            PostgreSQL cursor object
        """
        with cls.get_connection() as conn:
            cursor = conn.cursor(cursor_factory=cursor_factory or extras.RealDictCursor)
            try:
                yield cursor
                if commit:
                    conn.commit()
            except Exception as e:
                conn.rollback()
                logger.error(f"Database query error: {e}")
                raise
            finally:
                cursor.close()


def get_db_connection():
    """Get a database connection (for use in FastAPI dependency injection)."""
    DatabaseConnection.initialize_pool()
    return DatabaseConnection


def execute_query(query: str, params: tuple = None, fetch: bool = True) -> Optional[list]:
    """
    Execute a SQL query and optionally fetch results.
    
    Args:
        query: SQL query string
        params: Query parameters
        fetch: Whether to fetch and return results
    
    Returns:
        List of results if fetch=True, None otherwise
    """
    with DatabaseConnection.get_cursor() as cursor:
        cursor.execute(query, params)
        if fetch:
            return cursor.fetchall()
        return None


def execute_many(query: str, params_list: list) -> int:
    """
    Execute a SQL query with multiple parameter sets.
    
    Args:
        query: SQL query string
        params_list: List of parameter tuples
    
    Returns:
        Number of rows affected
    """
    with DatabaseConnection.get_cursor() as cursor:
        cursor.executemany(query, params_list)
        return cursor.rowcount


def test_connection() -> bool:
    """Test the database connection."""
    try:
        with DatabaseConnection.get_cursor() as cursor:
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            logger.info("Database connection test successful")
            return result is not None
    except Exception as e:
        logger.error(f"Database connection test failed: {e}")
        return False
