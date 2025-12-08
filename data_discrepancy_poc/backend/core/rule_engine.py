"""
Rule Engine for deterministic discrepancy detection.
Provides fast, explainable rule-based checks before ML scoring.
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple
from Levenshtein import ratio as levenshtein_ratio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.core.preprocessor import Preprocessor
from backend.utils.config import config
from backend.utils.logger import logger


@dataclass
class RuleResult:
    """Result from rule engine evaluation."""
    is_match: bool
    is_confident: bool
    score: float
    flags: List[str]
    explanation: str


class RuleEngine:
    """
    Rule-based discrepancy detection engine.
    Provides deterministic checks with explanations.
    """
    
    FUZZY_HIGH_THRESHOLD = config.ml.fuzzy_high_threshold
    FUZZY_MEDIUM_THRESHOLD = config.ml.fuzzy_medium_threshold
    DATE_TOLERANCE_DAYS = config.ml.date_tolerance_days
    
    @classmethod
    def run_rules(
        cls,
        source_value: str,
        dest_value: str,
        field_name: str = None
    ) -> RuleResult:
        """
        Run all rules against source and destination values.
        
        Args:
            source_value: Value from source system
            dest_value: Value from destination/canonical system
            field_name: Optional field name for context
        
        Returns:
            RuleResult with match status, confidence, score, and flags
        """
        flags = []
        explanations = []
        
        source_empty = cls._is_empty(source_value)
        dest_empty = cls._is_empty(dest_value)
        
        if source_empty and dest_empty:
            return RuleResult(
                is_match=True,
                is_confident=True,
                score=0.0,
                flags=["BOTH_NULL"],
                explanation="Both source and destination are null/empty"
            )
        
        if source_empty and not dest_empty:
            flags.append("SOURCE_NULL")
            return RuleResult(
                is_match=False,
                is_confident=True,
                score=0.9,
                flags=flags,
                explanation=f"Source is null but destination has value: {dest_value}"
            )
        
        if not source_empty and dest_empty:
            flags.append("DEST_NULL")
            return RuleResult(
                is_match=False,
                is_confident=True,
                score=0.85,
                flags=flags,
                explanation=f"Destination is null but source has value: {source_value}"
            )
        
        norm_source, norm_dest, value_type = Preprocessor.compare_values(
            source_value, dest_value, field_name
        )
        
        if norm_source.lower() == norm_dest.lower():
            return RuleResult(
                is_match=True,
                is_confident=True,
                score=0.0,
                flags=["EXACT_MATCH"],
                explanation="Values are exactly equal after normalization"
            )
        
        if value_type == "date":
            date_result = cls._check_date_rule(source_value, dest_value, field_name)
            if date_result:
                return date_result
        
        if value_type == "boolean":
            bool_result = cls._check_boolean_rule(source_value, dest_value)
            if bool_result:
                return bool_result
        
        fuzzy_result = cls._check_fuzzy_match(norm_source, norm_dest)
        
        return fuzzy_result
    
    @classmethod
    def _is_empty(cls, value: str) -> bool:
        """Check if a value is effectively empty."""
        if value is None:
            return True
        value = str(value).strip().lower()
        return value in ('', 'null', 'none', 'na', 'n/a')
    
    @classmethod
    def _check_date_rule(
        cls,
        source_value: str,
        dest_value: str,
        field_name: str
    ) -> Optional[RuleResult]:
        """Check date-specific rules."""
        day_diff = Preprocessor.calculate_date_difference(source_value, dest_value)
        
        if day_diff is None:
            return None
        
        if day_diff == 0:
            return RuleResult(
                is_match=True,
                is_confident=True,
                score=0.0,
                flags=["DATE_MATCH"],
                explanation="Dates are exactly equal"
            )
        
        if day_diff <= cls.DATE_TOLERANCE_DAYS:
            return RuleResult(
                is_match=True,
                is_confident=True,
                score=0.1,
                flags=[f"DATE_DIFF_{day_diff}_DAYS_TOLERATED"],
                explanation=f"Dates differ by {day_diff} days (within tolerance)"
            )
        
        score = min(0.95, 0.5 + (day_diff / 365) * 0.4)
        
        return RuleResult(
            is_match=False,
            is_confident=day_diff > 30,
            score=score,
            flags=[f"DATE_DIFF_{day_diff}_DAYS"],
            explanation=f"Dates differ by {day_diff} days"
        )
    
    @classmethod
    def _check_boolean_rule(cls, source_value: str, dest_value: str) -> Optional[RuleResult]:
        """Check boolean-specific rules."""
        source_bool = Preprocessor.canonicalize_boolean(source_value)
        dest_bool = Preprocessor.canonicalize_boolean(dest_value)
        
        if source_bool == dest_bool:
            return RuleResult(
                is_match=True,
                is_confident=True,
                score=0.0,
                flags=["BOOLEAN_MATCH"],
                explanation="Boolean values are equal"
            )
        
        return RuleResult(
            is_match=False,
            is_confident=True,
            score=0.9,
            flags=["BOOLEAN_MISMATCH"],
            explanation=f"Boolean mismatch: source={source_bool}, dest={dest_bool}"
        )
    
    @classmethod
    def _check_fuzzy_match(cls, source_value: str, dest_value: str) -> RuleResult:
        """Check fuzzy string similarity."""
        similarity = levenshtein_ratio(source_value.lower(), dest_value.lower())
        
        if similarity >= cls.FUZZY_HIGH_THRESHOLD:
            return RuleResult(
                is_match=True,
                is_confident=True,
                score=1.0 - similarity,
                flags=["FUZZY_HIGH_SIM"],
                explanation=f"High fuzzy similarity: {similarity:.2%}"
            )
        
        if similarity >= cls.FUZZY_MEDIUM_THRESHOLD:
            return RuleResult(
                is_match=False,
                is_confident=False,
                score=1.0 - similarity,
                flags=["FUZZY_MED_SIM"],
                explanation=f"Medium fuzzy similarity: {similarity:.2%} (needs ML review)"
            )
        
        return RuleResult(
            is_match=False,
            is_confident=False,
            score=max(0.7, 1.0 - similarity),
            flags=["FUZZY_LOW_SIM"],
            explanation=f"Low fuzzy similarity: {similarity:.2%} (needs ML review)"
        )
    
    @classmethod
    def get_severity(cls, score: float) -> str:
        """
        Get severity level based on discrepancy score.
        
        Args:
            score: Discrepancy score (0-1)
        
        Returns:
            Severity level string
        """
        if score >= 0.9:
            return "CRITICAL"
        elif score >= 0.7:
            return "HIGH"
        elif score >= 0.5:
            return "MEDIUM"
        elif score >= 0.3:
            return "LOW"
        else:
            return "INFO"
