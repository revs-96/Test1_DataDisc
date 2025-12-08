"""
Data Preprocessor for normalizing and cleaning source/destination values.
Handles date parsing, boolean canonicalization, and text cleaning.
"""

import re
from datetime import datetime
from typing import Optional, Tuple, Union
from dateutil import parser as date_parser
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.utils.logger import logger


class Preprocessor:
    """Preprocesses data values for comparison and analysis."""
    
    BOOLEAN_TRUE_VALUES = {'yes', 'true', '1', 'y', 't', 'on', 'active', 'enabled'}
    BOOLEAN_FALSE_VALUES = {'no', 'false', '0', 'n', 'f', 'off', 'inactive', 'disabled'}
    
    DATE_FORMATS = [
        "%d/%m/%Y",
        "%m/%d/%Y", 
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%Y%m%d",
        "%d %b %Y",
        "%d %B %Y",
        "%b %d, %Y",
        "%B %d, %Y",
    ]
    
    @classmethod
    def normalize_value(cls, value: str, field_name: str = None) -> str:
        """
        Normalize a value based on its type and content.
        
        Args:
            value: The value to normalize
            field_name: Optional field name for context-aware normalization
        
        Returns:
            Normalized string value
        """
        if value is None:
            return ""
        
        value = str(value).strip()
        
        if not value or value.lower() in ('null', 'none', 'na', 'n/a', ''):
            return ""
        
        if field_name:
            field_lower = field_name.lower()
            if 'date' in field_lower:
                parsed = cls.parse_date(value)
                if parsed:
                    return parsed.strftime("%Y-%m-%d")
        
        if cls.is_boolean(value):
            return cls.canonicalize_boolean(value)
        
        return cls.clean_text(value)
    
    @classmethod
    def clean_text(cls, value: str) -> str:
        """
        Clean and standardize text value.
        
        Args:
            value: Text to clean
        
        Returns:
            Cleaned text
        """
        if not value:
            return ""
        
        value = ' '.join(value.split())
        value = value.strip()
        
        return value
    
    @classmethod
    def is_boolean(cls, value: str) -> bool:
        """Check if a value represents a boolean."""
        if not value:
            return False
        return value.lower().strip() in cls.BOOLEAN_TRUE_VALUES | cls.BOOLEAN_FALSE_VALUES
    
    @classmethod
    def canonicalize_boolean(cls, value: str) -> str:
        """
        Convert a boolean-like value to canonical form (Yes/No).
        
        Args:
            value: Boolean-like string
        
        Returns:
            'Yes' or 'No'
        """
        if not value:
            return ""
        
        value_lower = value.lower().strip()
        
        if value_lower in cls.BOOLEAN_TRUE_VALUES:
            return "Yes"
        elif value_lower in cls.BOOLEAN_FALSE_VALUES:
            return "No"
        else:
            return value
    
    @classmethod
    def parse_date(cls, value: str) -> Optional[datetime]:
        """
        Parse a date string into a datetime object.
        
        Args:
            value: Date string in various formats
        
        Returns:
            datetime object or None if parsing fails
        """
        if not value:
            return None
        
        value = str(value).strip()
        
        for fmt in cls.DATE_FORMATS:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue
        
        try:
            return date_parser.parse(value, dayfirst=True)
        except (ValueError, TypeError):
            pass
        
        try:
            return date_parser.parse(value, dayfirst=False)
        except (ValueError, TypeError):
            pass
        
        return None
    
    @classmethod
    def calculate_date_difference(cls, date1: str, date2: str) -> Optional[int]:
        """
        Calculate the difference in days between two date strings.
        
        Args:
            date1: First date string
            date2: Second date string
        
        Returns:
            Number of days difference, or None if dates can't be parsed
        """
        parsed1 = cls.parse_date(date1)
        parsed2 = cls.parse_date(date2)
        
        if parsed1 is None or parsed2 is None:
            return None
        
        delta = abs((parsed1 - parsed2).days)
        return delta
    
    @classmethod
    def is_date_field(cls, field_name: str) -> bool:
        """Check if a field name suggests it contains a date."""
        if not field_name:
            return False
        
        date_keywords = ['date', 'dt', 'time', 'timestamp', 'dob', 'birth', 'created', 'updated', 'start', 'end']
        field_lower = field_name.lower()
        
        return any(kw in field_lower for kw in date_keywords)
    
    @classmethod
    def extract_numeric(cls, value: str) -> Optional[float]:
        """
        Extract numeric value from a string.
        
        Args:
            value: String potentially containing a number
        
        Returns:
            Float value or None
        """
        if not value:
            return None
        
        cleaned = re.sub(r'[^\d.\-]', '', str(value))
        
        try:
            return float(cleaned)
        except ValueError:
            return None
    
    @classmethod
    def compare_values(cls, source_value: str, dest_value: str, field_name: str = None) -> Tuple[str, str, str]:
        """
        Compare and normalize two values for comparison.
        
        Args:
            source_value: Source system value
            dest_value: Destination/canonical value
            field_name: Field name for context
        
        Returns:
            Tuple of (normalized_source, normalized_dest, value_type)
        """
        norm_source = cls.normalize_value(source_value, field_name)
        norm_dest = cls.normalize_value(dest_value, field_name)
        
        value_type = "text"
        
        if cls.is_date_field(field_name):
            value_type = "date"
        elif cls.is_boolean(source_value) or cls.is_boolean(dest_value):
            value_type = "boolean"
        elif cls.extract_numeric(source_value) is not None and cls.extract_numeric(dest_value) is not None:
            value_type = "numeric"
        
        return norm_source, norm_dest, value_type
