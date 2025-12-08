"""
Classifier Model for discrepancy prediction.
Uses LightGBM for gradient boosting classification.
"""

from typing import Optional, Union, List
import numpy as np
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.utils.config import config
from backend.utils.logger import logger


class ClassifierModel:
    """
    LightGBM-based classifier for discrepancy prediction.
    Learns from human feedback to improve over time.
    """
    
    def __init__(self, model_path: str = None):
        """
        Initialize the classifier model.
        
        Args:
            model_path: Path to saved LightGBM model file
        """
        self.model_path = model_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'model_store',
            'classifier',
            'lgb_model.txt'
        )
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load the LightGBM model from disk."""
        if not os.path.exists(self.model_path):
            logger.info(f"No classifier model found at {self.model_path}. Using heuristic fallback.")
            return
        
        try:
            import lightgbm as lgb
            self.model = lgb.Booster(model_file=self.model_path)
            logger.info(f"Loaded classifier model from {self.model_path}")
        except ImportError:
            logger.error("lightgbm not installed. Run: pip install lightgbm")
        except Exception as e:
            logger.error(f"Failed to load classifier model: {e}")
    
    def is_loaded(self) -> bool:
        """Check if the model is loaded."""
        return self.model is not None
    
    def predict_proba(self, features: Union[np.ndarray, List[float]]) -> float:
        """
        Predict the probability of a discrepancy (mismatch).
        
        Args:
            features: Feature array from FeatureEngineering
        
        Returns:
            Probability of discrepancy (0-1)
        """
        if isinstance(features, list):
            features = np.array(features)
        
        if not self.is_loaded():
            return self._heuristic_prediction(features)
        
        try:
            if features.ndim == 1:
                features = features.reshape(1, -1)
            
            proba = self.model.predict(features)
            
            if isinstance(proba, np.ndarray):
                proba = proba[0]
            
            return float(max(0.0, min(1.0, proba)))
            
        except Exception as e:
            logger.error(f"Error in classifier prediction: {e}")
            return self._heuristic_prediction(features)
    
    def _heuristic_prediction(self, features: np.ndarray) -> float:
        """
        Fallback heuristic prediction when model is not available.
        Uses a weighted combination of similarity features.
        """
        if features.ndim == 2:
            features = features[0]
        
        if len(features) >= 8:
            lev_sim = features[0]
            length_ratio = features[1]
            exact_match = features[3]
            char_overlap = features[4]
            cosine_sim = features[7] if len(features) > 7 else lev_sim
        else:
            return 0.5
        
        if exact_match > 0.5:
            return 0.0
        
        avg_similarity = (
            lev_sim * 0.3 +
            cosine_sim * 0.3 +
            char_overlap * 0.2 +
            length_ratio * 0.2
        )
        
        mismatch_prob = 1.0 - avg_similarity
        
        return float(max(0.0, min(1.0, mismatch_prob)))
    
    def batch_predict(self, features_list: List[np.ndarray]) -> List[float]:
        """
        Predict probabilities for multiple feature arrays.
        
        Args:
            features_list: List of feature arrays
        
        Returns:
            List of discrepancy probabilities
        """
        if not self.is_loaded():
            return [self._heuristic_prediction(f) for f in features_list]
        
        try:
            features_array = np.array(features_list)
            probas = self.model.predict(features_array)
            return [float(max(0.0, min(1.0, p))) for p in probas]
        except Exception as e:
            logger.error(f"Error in batch prediction: {e}")
            return [self._heuristic_prediction(f) for f in features_list]
    
    def save_model(self, model, path: str = None):
        """
        Save a trained model to disk.
        
        Args:
            model: Trained LightGBM booster
            path: Optional custom path
        """
        save_path = path or self.model_path
        
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        
        try:
            model.save_model(save_path)
            logger.info(f"Model saved to {save_path}")
        except Exception as e:
            logger.error(f"Failed to save model: {e}")
            raise


classifier_instance: Optional[ClassifierModel] = None


def get_classifier_model() -> ClassifierModel:
    """Get or create the singleton classifier model instance."""
    global classifier_instance
    if classifier_instance is None:
        classifier_instance = ClassifierModel()
    return classifier_instance
