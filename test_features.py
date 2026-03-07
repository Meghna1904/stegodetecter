import joblib
import pandas as pd
rf = joblib.load("pdf/rf_model.pkl")
try:
    print("Expected features:", rf.feature_names_in_)
except Exception as e:
    print("No feature_names_in_", e)
