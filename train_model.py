"""Retrain the bundled offline risk model."""

from finforensic_core.ml import train

if __name__ == "__main__":
    print(f"Trained model saved to {train('models/risk_model.joblib')}")
