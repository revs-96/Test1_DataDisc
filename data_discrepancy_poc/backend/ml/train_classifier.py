"""
Training script for the LightGBM discrepancy classifier.
Trains on historical feedback data to improve detection accuracy.
"""

import os
import sys
import pandas as pd
import numpy as np
from typing import Tuple, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.core.feature_engineering import FeatureEngineering
from backend.ml.embeddings_model import get_embeddings_model
from backend.utils.config import config
from backend.utils.logger import logger


def load_training_data(csv_path: str = None) -> pd.DataFrame:
    """
    Load training data from CSV file.
    
    Args:
        csv_path: Path to training data CSV
    
    Returns:
        Pandas DataFrame with training data
    """
    if csv_path is None:
        csv_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'training_data.csv'
        )
    
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Training data not found at {csv_path}")
    
    df = pd.read_csv(csv_path)
    logger.info(f"Loaded {len(df)} training samples from {csv_path}")
    
    return df


def prepare_features(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    """
    Prepare feature matrix and labels from training data.
    
    Args:
        df: DataFrame with source_value, dest_value, field_name, source_system, is_discrepancy
    
    Returns:
        Tuple of (features array, labels array)
    """
    feature_eng = FeatureEngineering()
    
    try:
        embeddings_model = get_embeddings_model()
    except Exception as e:
        logger.warning(f"Could not load embeddings model: {e}")
        embeddings_model = None
    
    feature_list = []
    labels = []
    
    for _, row in df.iterrows():
        source_value = str(row.get('source_value', ''))
        dest_value = str(row.get('dest_value', ''))
        field_name = str(row.get('field_name', ''))
        source_system = str(row.get('source_system', 'unknown'))
        label = int(row.get('is_discrepancy', 0))
        
        cosine_sim = None
        if embeddings_model and embeddings_model.is_loaded():
            try:
                cosine_sim = embeddings_model.compute_similarity(source_value, dest_value)
            except Exception:
                pass
        
        features = feature_eng.generate_features(
            source_value=source_value,
            dest_value=dest_value,
            field_name=field_name,
            source_system=source_system,
            cosine_similarity=cosine_sim
        )
        
        feature_array = feature_eng.features_to_array(features)
        feature_list.append(feature_array)
        labels.append(label)
    
    X = np.array(feature_list)
    y = np.array(labels)
    
    logger.info(f"Prepared {X.shape[0]} samples with {X.shape[1]} features")
    logger.info(f"Label distribution: {np.sum(y)} discrepancies, {len(y) - np.sum(y)} matches")
    
    return X, y


def train_model(X: np.ndarray, y: np.ndarray, params: dict = None) -> 'lightgbm.Booster':
    """
    Train a LightGBM classifier.
    
    Args:
        X: Feature matrix
        y: Labels
        params: Optional LightGBM parameters
    
    Returns:
        Trained LightGBM Booster
    """
    import lightgbm as lgb
    from sklearn.model_selection import train_test_split
    
    if params is None:
        params = {
            'objective': 'binary',
            'metric': 'binary_logloss',
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.9,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': -1,
            'min_data_in_leaf': 5,
            'max_depth': 6,
        }
    
    if len(X) > 10:
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        train_data = lgb.Dataset(X_train, label=y_train)
        val_data = lgb.Dataset(X_val, label=y_val, reference=train_data)
        
        model = lgb.train(
            params,
            train_data,
            num_boost_round=100,
            valid_sets=[train_data, val_data],
            callbacks=[
                lgb.early_stopping(stopping_rounds=10),
                lgb.log_evaluation(period=10)
            ]
        )
        
        val_preds = model.predict(X_val)
        val_preds_binary = (val_preds > 0.5).astype(int)
        accuracy = np.mean(val_preds_binary == y_val)
        logger.info(f"Validation accuracy: {accuracy:.4f}")
        
    else:
        train_data = lgb.Dataset(X, label=y)
        model = lgb.train(params, train_data, num_boost_round=50)
        logger.info("Trained on full dataset (too small for validation split)")
    
    return model


def save_model(model: 'lightgbm.Booster', model_path: str = None):
    """
    Save the trained model to disk.
    
    Args:
        model: Trained LightGBM Booster
        model_path: Path to save the model
    """
    if model_path is None:
        model_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'model_store',
            'classifier',
            'lgb_model.txt'
        )
    
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    
    model.save_model(model_path)
    logger.info(f"Model saved to {model_path}")


def export_feedback_to_csv(output_path: str = None):
    """
    Export feedback data from database to CSV for training.
    
    Args:
        output_path: Path to save the CSV
    """
    from backend.db.queries import FeedbackQueries
    from backend.db.connection import DatabaseConnection
    
    DatabaseConnection.initialize_pool()
    
    feedback_data = FeedbackQueries.get_all_for_training()
    
    if not feedback_data:
        logger.warning("No feedback data found in database")
        return
    
    records = []
    for fb in feedback_data:
        is_discrepancy = 1 if fb['action'] in ('OVERWRITE', 'FALSE_POSITIVE') else 0
        
        if fb['action'] == 'ACCEPT':
            is_discrepancy = 0
        
        records.append({
            'source_value': fb['source_value'],
            'dest_value': fb['dest_value'],
            'field_name': fb['field_name'],
            'source_system': fb['source_system'],
            'is_discrepancy': is_discrepancy
        })
    
    df = pd.DataFrame(records)
    
    if output_path is None:
        output_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'feedback_training_data.csv'
        )
    
    df.to_csv(output_path, index=False)
    logger.info(f"Exported {len(df)} feedback records to {output_path}")


def main():
    """Main training pipeline."""
    logger.info("Starting classifier training...")
    
    df = load_training_data()
    
    X, y = prepare_features(df)
    
    model = train_model(X, y)
    
    save_model(model)
    
    logger.info("Training complete!")


if __name__ == "__main__":
    main()
