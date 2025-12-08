"""
Embeddings Model for semantic text similarity.
Uses sentence-transformers for generating text embeddings.
"""

from typing import List, Optional, Tuple, Union
import numpy as np
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.utils.config import config
from backend.utils.logger import logger


class EmbeddingsModel:
    """
    Manages sentence embeddings for semantic similarity computation.
    Uses the all-MiniLM-L6-v2 model by default (efficient for CPU).
    """
    
    def __init__(self, model_name: str = None):
        """
        Initialize the embeddings model.
        
        Args:
            model_name: Name of the sentence-transformer model
        """
        self.model_name = model_name or config.ml.embedding_model_name
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """Load the sentence-transformer model."""
        try:
            from sentence_transformers import SentenceTransformer
            
            cache_dir = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                'model_store',
                'embeddings'
            )
            os.makedirs(cache_dir, exist_ok=True)
            
            self.model = SentenceTransformer(self.model_name, cache_folder=cache_dir)
            logger.info(f"Loaded embeddings model: {self.model_name}")
            
        except ImportError:
            logger.error("sentence-transformers not installed. Run: pip install sentence-transformers")
            self.model = None
        except Exception as e:
            logger.error(f"Failed to load embeddings model: {e}")
            self.model = None
    
    def is_loaded(self) -> bool:
        """Check if the model is loaded."""
        return self.model is not None
    
    def encode(self, texts: Union[str, List[str]]) -> Optional[np.ndarray]:
        """
        Generate embeddings for one or more texts.
        
        Args:
            texts: Single text or list of texts
        
        Returns:
            Numpy array of embeddings or None if model not loaded
        """
        if not self.is_loaded():
            logger.warning("Embeddings model not loaded")
            return None
        
        if isinstance(texts, str):
            texts = [texts]
        
        try:
            embeddings = self.model.encode(texts, convert_to_numpy=True)
            return embeddings
        except Exception as e:
            logger.error(f"Error encoding texts: {e}")
            return None
    
    def compute_similarity(self, text1: str, text2: str) -> float:
        """
        Compute cosine similarity between two texts.
        
        Args:
            text1: First text
            text2: Second text
        
        Returns:
            Cosine similarity score (0-1), or estimated similarity if model not loaded
        """
        if not text1 or not text2:
            return 0.0 if (text1 or text2) else 1.0
        
        text1 = str(text1).strip()
        text2 = str(text2).strip()
        
        if text1.lower() == text2.lower():
            return 1.0
        
        if not self.is_loaded():
            return self._fallback_similarity(text1, text2)
        
        try:
            embeddings = self.encode([text1, text2])
            if embeddings is None:
                return self._fallback_similarity(text1, text2)
            
            emb1, emb2 = embeddings[0], embeddings[1]
            
            similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
            
            return float(max(0.0, min(1.0, similarity)))
            
        except Exception as e:
            logger.error(f"Error computing similarity: {e}")
            return self._fallback_similarity(text1, text2)
    
    def _fallback_similarity(self, text1: str, text2: str) -> float:
        """
        Fallback similarity computation without embeddings model.
        Uses character-level Jaccard similarity.
        """
        set1 = set(text1.lower())
        set2 = set(text2.lower())
        
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        
        if union == 0:
            return 1.0
        
        return intersection / union
    
    def batch_similarity(
        self, 
        texts1: List[str], 
        texts2: List[str]
    ) -> List[float]:
        """
        Compute pairwise similarities for lists of texts.
        
        Args:
            texts1: First list of texts
            texts2: Second list of texts (same length)
        
        Returns:
            List of similarity scores
        """
        if len(texts1) != len(texts2):
            raise ValueError("Text lists must have the same length")
        
        if not self.is_loaded():
            return [
                self._fallback_similarity(t1, t2) 
                for t1, t2 in zip(texts1, texts2)
            ]
        
        try:
            all_texts = texts1 + texts2
            embeddings = self.encode(all_texts)
            
            if embeddings is None:
                return [
                    self._fallback_similarity(t1, t2) 
                    for t1, t2 in zip(texts1, texts2)
                ]
            
            n = len(texts1)
            emb1 = embeddings[:n]
            emb2 = embeddings[n:]
            
            similarities = []
            for i in range(n):
                sim = np.dot(emb1[i], emb2[i]) / (
                    np.linalg.norm(emb1[i]) * np.linalg.norm(emb2[i])
                )
                similarities.append(float(max(0.0, min(1.0, sim))))
            
            return similarities
            
        except Exception as e:
            logger.error(f"Error in batch similarity: {e}")
            return [
                self._fallback_similarity(t1, t2) 
                for t1, t2 in zip(texts1, texts2)
            ]


embeddings_instance: Optional[EmbeddingsModel] = None


def get_embeddings_model() -> EmbeddingsModel:
    """Get or create the singleton embeddings model instance."""
    global embeddings_instance
    if embeddings_instance is None:
        embeddings_instance = EmbeddingsModel()
    return embeddings_instance
