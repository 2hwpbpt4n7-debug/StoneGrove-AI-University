import pandas as pd
import os

# This list must match the names of the files in your folder exactly
files = [
    "fact_weekly_engagement_1046-47.csv", 
    "fact_weekly_engagement_1047-48.csv",
    "fact_weekly_engagement_1051-52.csv", 
    "fact_weekly_engagement_1052-53.csv",
    "dim_modules.csv", 
    "fact_progression.csv"
]

for file in files:
    if os.path.exists(file):
        print(f"Reading {file}...")
        df = pd.read_csv(file)
        # Keep only the first 5000 rows to make the file tiny
        df_tiny = df.head(5000)
        df_tiny.to_csv(file, index=False) # Overwrites the original
        print(f"Successfully shrunk {file} to 5000 rows.")
    else:
        print(f"Could not find {file}, skipping...")

print("Done! All files are now shrunk.")
