"""Desktop GUI launcher for Time-Series Anomaly Detector."""

from finforensic_core.gui import launch
from finforensic_timeseries_anomaly.timeseries import analyze

if __name__ == "__main__":
    launch("Time-Series Anomaly Detector", analyze, db_path="finforensic-timeseries-anomaly-cases.db")
