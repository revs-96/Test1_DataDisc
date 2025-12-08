"""
Feature Engineering module for ML-based discrepancy detection.
Combines text similarity, semantic embeddings, and metadata features.
"""

from typing import Dict, List, Optional, Tuple
import numpy as np
from Levenshtein import ratio as levenshtein_ratio, distance as levenshtein_distance
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.utils.logger import logger


class FeatureEngineering:
    """
    Generates features for ML-based discrepancy classification.
    Combines multiple similarity metrics and metadata.
    """
    
    FIELD_TYPE_MAPPING = {
        'date': 0,
        'rand date': 0,
        'visit date': 0,
        'sex': 1,
        'gender': 1,
        'cause': 2,
        'reason': 2,
        'med given': 3,
        'medication': 3,
        'default': 4
    }
    
    SOURCE_SYSTEM_MAPPING = {
        'source1': 0,
        'source2': 1,
        'default': 2
    }
    
    def __init__(self, embeddings_model=None):
        """
        Initialize feature engineering with optional embeddings model.
        
        Args:
            embeddings_model: Optional pre-loaded embeddings model
        """
        self.embeddings_model = embeddings_model
    
    def generate_features(
        self,
        source_value: str,
        dest_value: str,
        field_name: str,
        source_system: str,
        cosine_similarity: Optional[float] = None
    ) -> Dict[str, float]:
        """
        Generate all features for a source-destination pair.
        
        Args:
            source_value: Value from source system
            dest_value: Value from destination system
            field_name: Name of the field
            source_system: Source system identifier
            cosine_similarity: Pre-computed cosine similarity (optional)
        
        Returns:
            Dictionary of feature names to values
        """
        features = {}
        
        text_features = self._compute_text_features(source_value, dest_value)
        features.update(text_features)
        
        if cosine_similarity is not None:
            features['cosine_similarity'] = cosine_similarity
        else:
            features['cosine_similarity'] = self._estimate_semantic_similarity(source_value, dest_value)
        
        metadata_features = self._compute_metadata_features(
            source_value, dest_value, field_name, source_system
        )
        features.update(metadata_features)
        
        features['combined_score'] = self._compute_combined_score(features)
        
        return features
    
    def _compute_text_features(self, source_value: str, dest_value: str) -> Dict[str, float]:
        """Compute text-based similarity features."""
        features = {}
        
        source_str = str(source_value or '').strip()
        dest_str = str(dest_value or '').strip()
        
        features['levenshtein_similarity'] = levenshtein_ratio(
            source_str.lower(), dest_str.lower()
        )
        
        source_len = len(source_str)
        dest_len = len(dest_str)
        
        if max(source_len, dest_len) > 0:
            features['length_ratio'] = min(source_len, dest_len) / max(source_len, dest_len)
        else:
            features['length_ratio'] = 1.0
        
        features['length_diff'] = abs(source_len - dest_len)
        
        features['exact_match'] = 1.0 if source_str.lower() == dest_str.lower() else 0.0
        
        features['char_overlap'] = self._compute_char_overlap(source_str, dest_str)
        
        features['word_overlap'] = self._compute_word_overlap(source_str, dest_str)
        
        features['prefix_match'] = self._compute_prefix_match(source_str, dest_str)
        
        return features
    
    def _compute_char_overlap(self, s1: str, s2: str) -> float:
        """Compute character-level Jaccard similarity."""
        if not s1 and not s2:
            return 1.0
        if not s1 or not s2:
            return 0.0
        
        set1 = set(s1.lower())
        set2 = set(s2.lower())
        
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        
        return intersection / union if union > 0 else 0.0
    
    def _compute_word_overlap(self, s1: str, s2: str) -> float:
        """Compute word-level Jaccard similarity."""
        if not s1 and not s2:
            return 1.0
        if not s1 or not s2:
            return 0.0
        
        words1 = set(s1.lower().split())
        words2 = set(s2.lower().split())
        
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        
        return intersection / union if union > 0 else 0.0
    
    def _compute_prefix_match(self, s1: str, s2: str, max_len: int = 5) -> float:
        """Compute prefix matching score."""
        if not s1 or not s2:
            return 0.0
        
        s1_lower = s1.lower()
        s2_lower = s2.lower()
        
        common_prefix_len = 0
        for i in range(min(len(s1_lower), len(s2_lower), max_len)):
            if s1_lower[i] == s2_lower[i]:
                common_prefix_len += 1
            else:
                break
        
        return common_prefix_len / max_len
    
    def _estimate_semantic_similarity(self, source_value: str, dest_value: str) -> float:
        """
        Estimate semantic similarity without embeddings model.
        Uses a combination of other features as a proxy.
        """
        lev_sim = levenshtein_ratio(
            str(source_value or '').lower(),
            str(dest_value or '').lower()
        )
        
        word_overlap = self._compute_word_overlap(
            str(source_value or ''),
            str(dest_value or '')
        )
        
        return (lev_sim * 0.6 + word_overlap * 0.4)
    
    def _compute_metadata_features(
        self,
        source_value: str,
        dest_value: str,
        field_name: str,
        source_system: str
    ) -> Dict[str, float]:
        """Compute metadata-based features."""
        features = {}
        
        field_lower = field_name.lower() if field_name else 'default'
        features['field_type'] = self.FIELD_TYPE_MAPPING.get(
            field_lower, 
            self.FIELD_TYPE_MAPPING['default']
        )
        
        source_lower = source_system.lower() if source_system else 'default'
        features['source_system'] = self.SOURCE_SYSTEM_MAPPING.get(
            source_lower,
            self.SOURCE_SYSTEM_MAPPING['default']
        )
        
        features['is_date_field'] = 1.0 if 'date' in field_lower else 0.0
        features['is_boolean_field'] = 1.0 if any(
            kw in field_lower for kw in ['given', 'active', 'enabled', 'status']
        ) else 0.0
        
        features['source_is_empty'] = 1.0 if not source_value or str(source_value).strip() == '' else 0.0
        features['dest_is_empty'] = 1.0 if not dest_value or str(dest_value).strip() == '' else 0.0
        
        return features
    
    def _compute_combined_score(self, features: Dict[str, float]) -> float:
        """
        Compute a combined mismatch score from all features.
        Used as a fallback when no trained model is available.
        """
        weights = {
            'exact_match': -1.0,
            'levenshtein_similarity': -0.3,
            'cosine_similarity': -0.3,
            'word_overlap': -0.2,
            'length_ratio': -0.1,
            'source_is_empty': 0.3,
            'dest_is_empty': 0.3,
        }
        
        score = 0.5
        
        for feature, weight in weights.items():
            if feature in features:
                score += weight * features[feature]
        
        return max(0.0, min(1.0, score))
    
    def get_feature_names(self) -> List[str]:
        """Get list of all feature names in order."""
        return [
            'levenshtein_similarity',
            'length_ratio',
            'length_diff',
            'exact_match',
            'char_overlap',
            'word_overlap',
            'prefix_match',
            'cosine_similarity',
            'field_type',
            'source_system',
            'is_date_field',
            'is_boolean_field',
            'source_is_empty',
            'dest_is_empty',
            'combined_score'
        ]
    
    def features_to_array(self, features: Dict[str, float]) -> np.ndarray:
        """Convert feature dictionary to numpy array for model input."""
        feature_names = self.get_feature_names()
        return np.array([features.get(name, 0.0) for name in feature_names])
