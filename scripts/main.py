import pandas as pd
import os
import logging
import time
from dotenv import load_dotenv
from pathlib import Path

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# Create MySQL connection
connection_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT")),
    database=os.getenv("DB_NAME")
)

engine = create_engine(connection_url)
logging.basicConfig(
    filename="logs/ingestion_db.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode="a"
)


# Function to ingest data into MySQL
def ingest_db(df, table_name, engine):
    df.to_sql(
        table_name,
        con=engine,
        if_exists="replace",
        index=False,
        chunksize=10000
    )


# Read every CSV file and upload it
def load_raw_data():
    start = time.time()
    for file in os.listdir("data"):
        if ".csv" in file:
            print(f"\nReading {file}...")
            df = pd.read_csv("data/" + file)
            print(f"Shape: {df.shape}")
            logging.info(f"Ingesting {file} into MySQL")
            ingest_db(df, file[:-4], engine)
            print(f"{file[:-4]} uploaded successfully!")
    end = time.time()
    total_time = (end - start) / 60
    logging.info("---------------- Ingestion Complete ----------------")
    logging.info(f"Total Time Taken: {total_time:.2f} minutes")
    print(f"\nTotal Time Taken: {total_time:.2f} minutes")

if __name__ == "__main__":
    load_raw_data()