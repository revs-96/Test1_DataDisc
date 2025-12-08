"""
Main Discrepancy Detector module.
Orchestrates rule engine, feature engineering, and ML classification.
"""

from typing import Dict, Optional, Tuple
from dataclasses import dataclass
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.core.preprocessor import Preprocessor
from backend.core.rule_engine import RuleEngine, RuleResult
from backend.core.feature_engineering import FeatureEngineering
from backend.utils.config import config
from backend.utils.logger import logger, log_discrepancy_created, log_model_prediction


@dataclass
class DetectionResult:
    """Result from discrepancy detection."""
    is_discrepancy: bool
    score: float
    rule_flags: str
    explanation: str
    rule_confident: bool
    ml_score: Optional[float] = None


class DiscrepancyDetector:
    """
    Main discrepancy detection engine.
    Combines rule-based and ML-based detection.
    """
    
    THRESHOLD = config.ml.discrepancy_threshold
    
    def __init__(self, embeddings_model=None, classifier_model=None):
        """
        Initialize the detector with optional ML models.
        
        Args:
            embeddings_model: Pre-loaded sentence transformer model
            classifier_model: Pre-loaded LightGBM classifier
        """
        self.embeddings_model = embeddings_model
        self.classifier_model = classifier_model
        self.feature_engineering = FeatureEngineering(embeddings_model)
        
        self._models_loaded = False
        self._load_models()
    
    def _load_models(self):
        """Lazy load ML models if not provided."""
        if self._models_loaded:
            return
        
        if self.embeddings_model is None:
            try:
                from backend.ml.embeddings_model import EmbeddingsModel
                self.embeddings_model = EmbeddingsModel()
                logger.info("Embeddings model loaded")
            except Exception as e:
                logger.warning(f"Could not load embeddings model: {e}")
        
        if self.classifier_model is None:
            try:
                from backend.ml.classifier_model import ClassifierModel
                self.classifier_model = ClassifierModel()
                logger.info("Classifier model loaded")
            except Exception as e:
                logger.warning(f"Could not load classifier model: {e}")
        
        self._models_loaded = True
    
    def detect(
        self,
        source_value: str,
        dest_value: str,
        field_name: str,
        source_system: str,
        study: str
    ) -> DetectionResult:
        """
        Detect if there is a discrepancy between source and destination values.
        
        Args:
            source_value: Value from source system
            dest_value: Value from destination/canonical system
            field_name: Name of the field being compared
            source_system: Source system identifier
            study: Study identifier
        
        Returns:
            DetectionResult with detection outcome and details
        """
        rule_result = RuleEngine.run_rules(source_value, dest_value, field_name)
        
        if rule_result.is_confident:
            is_discrepancy = not rule_result.is_match and rule_result.score >= self.THRESHOLD
            
            log_model_prediction(study, field_name, rule_result.score, is_discrepancy)
            
            return DetectionResult(
                is_discrepancy=is_discrepancy,
                score=rule_result.score,
                rule_flags=','.join(rule_result.flags),
                explanation=rule_result.explanation,
                rule_confident=True,
                ml_score=None
            )
        
        ml_score = self._get_ml_score(
            source_value, dest_value, field_name, source_system
        )
        
        combined_score = self._combine_scores(rule_result.score, ml_score)
        
        is_discrepancy = combined_score >= self.THRESHOLD
        
        flags = rule_result.flags.copy()
        flags.append(f"ML_SCORE_{ml_score:.2f}")
        
        log_model_prediction(study, field_name, combined_score, is_discrepancy)
        
        return DetectionResult(
            is_discrepancy=is_discrepancy,
            score=combined_score,
            rule_flags=','.join(flags),
            explanation=f"{rule_result.explanation}. ML score: {ml_score:.2%}",
            rule_confident=False,
            ml_score=ml_score
        )
    
    def _get_ml_score(
        self,
        source_value: str,
        dest_value: str,
        field_name: str,
        source_system: str
    ) -> float:
        """
        Get ML-based mismatch probability.
        
        Returns:
            Mismatch probability (0-1)
        """
        cosine_sim = None
        if self.embeddings_model is not None:
            try:
                cosine_sim = self.embeddings_model.compute_similarity(
                    source_value, dest_value
                )
            except Exception as e:
                logger.warning(f"Error computing embeddings similarity: {e}")
        
        features = self.feature_engineering.generate_features(
            source_value=source_value,
            dest_value=dest_value,
            field_name=field_name,
            source_system=source_system,
            cosine_similarity=cosine_sim
        )
        
        if self.classifier_model is not None and self.classifier_model.is_loaded():
            try:
                feature_array = self.feature_engineering.features_to_array(features)
                ml_score = self.classifier_model.predict_proba(feature_array)
                return ml_score
            except Exception as e:
                logger.warning(f"Error in classifier prediction: {e}")
        
        return features['combined_score']
    
    def _combine_scores(self, rule_score: float, ml_score: float) -> float:
        """
        Combine rule-based and ML-based scores.
        
        Args:
            rule_score: Score from rule engine
            ml_score: Score from ML model
        
        Returns:
            Combined score (0-1)
        """
        rule_weight = 0.4
        ml_weight = 0.6
        
        combined = (rule_score * rule_weight) + (ml_score * ml_weight)
        
        return max(0.0, min(1.0, combined))
    
    def detect_and_create(
        self,
        staging_record: Dict
    ) -> Optional[Dict]:
        """
        Detect discrepancy for a staging record and create ticket if needed.
        
        Args:
            staging_record: Dictionary with source_system, study, field_name, source_value
        
        Returns:
            Created discrepancy record or None if no discrepancy
        """
        from backend.db.queries import DestinationQueries, DiscrepancyQueries, SourceStagingQueries
        
        source_system = staging_record['source_system']
        study = staging_record['study']
        field_name = staging_record['field_name']
        source_value = staging_record['source_value']
        staging_id = staging_record['id']
        
        destination = DestinationQueries.get(study, field_name)
        
        if destination is None:
            logger.info(f"No canonical value for study={study}, field={field_name}")
            
            discrepancy_id = DiscrepancyQueries.insert(
                study=study,
                field_name=field_name,
                source_system=source_system,
                source_value=source_value,
                dest_value=None,
                discrepancy_score=0.85,
                rule_flags="NO_CANONICAL",
                source_staging_id=staging_id
            )
            
            SourceStagingQueries.mark_processed(staging_id, discrepancy_id)
            
            log_discrepancy_created(study, field_name, 0.85, "NO_CANONICAL")
            
            return {'id': discrepancy_id, 'status': 'OPEN'}
        
        dest_value = destination['dest_value']
        
        result = self.detect(
            source_value=source_value,
            dest_value=dest_value,
            field_name=field_name,
            source_system=source_system,
            study=study
        )
        
        if result.is_discrepancy:
            discrepancy_id = DiscrepancyQueries.insert(
                study=study,
                field_name=field_name,
                source_system=source_system,
                source_value=source_value,
                dest_value=dest_value,
                discrepancy_score=result.score,
                rule_flags=result.rule_flags,
                source_staging_id=staging_id
            )
            
            SourceStagingQueries.mark_processed(staging_id, discrepancy_id)
            
            log_discrepancy_created(study, field_name, result.score, result.rule_flags)
            
            return {'id': discrepancy_id, 'status': 'OPEN', 'score': result.score}
        
        SourceStagingQueries.mark_processed(staging_id, None)
        
        logger.debug(f"No discrepancy for study={study}, field={field_name}")
        return None


detector_instance: Optional[DiscrepancyDetector] = None


def get_detector() -> DiscrepancyDetector:
    """Get or create the singleton detector instance."""
    global detector_instance
    if detector_instance is None:
        detector_instance = DiscrepancyDetector()
    return detector_instance
