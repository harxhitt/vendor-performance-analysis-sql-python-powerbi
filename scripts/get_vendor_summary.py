import pandas as pd
import numpy as np
import logging
import os
from dotenv import load_dotenv
from pathlib import Path

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

load_dotenv()
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


# logging
logging.basicConfig(
    filename="logs/vendor_summary.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode="a"
)

connection_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT")),
    database=os.getenv("DB_NAME")
)

engine = create_engine(connection_url)

def create_vendor_summary(engine):
    """
    Creates the vendor sales summary dataframe.
    """

    query = """

    WITH FreightSummary AS (

        SELECT
            VendorNumber,
            SUM(Freight) AS FreightCost
        FROM vendor_invoice
        GROUP BY VendorNumber

    ),

    PurchaseSummary AS (

        SELECT
            p.VendorNumber,
            p.VendorName,
            p.Brand,
            p.Description,
            p.PurchasePrice,
            pp.Price AS ActualPrice,
            pp.Volume,
            SUM(p.Quantity) AS TotalPurchaseQuantity,
            SUM(p.Dollars) AS TotalPurchaseDollars

        FROM purchases p

        JOIN purchase_prices pp
            ON p.Brand = pp.Brand

        WHERE p.PurchasePrice > 0

        GROUP BY
            p.VendorNumber,
            p.VendorName,
            p.Brand,
            p.Description,
            p.PurchasePrice,
            pp.Price,
            pp.Volume

    ),

    SalesSummary AS (

        SELECT
            VendorNo,
            Brand,
            SUM(SalesQuantity) AS TotalSalesQuantity,
            SUM(SalesDollars) AS TotalSalesDollars,
            SUM(SalesPrice) AS TotalSalesPrice,
            SUM(ExciseTax) AS TotalExciseTax

        FROM sales

        GROUP BY
            VendorNo,
            Brand

    )

    SELECT

        ps.VendorNumber,
        ps.VendorName,
        ps.Brand,
        ps.Description,
        ps.PurchasePrice,
        ps.ActualPrice,
        ps.Volume,

        ps.TotalPurchaseQuantity,
        ps.TotalPurchaseDollars,

        ss.TotalSalesQuantity,
        ss.TotalSalesDollars,
        ss.TotalSalesPrice,
        ss.TotalExciseTax,

        fs.FreightCost

    FROM PurchaseSummary ps

    LEFT JOIN SalesSummary ss
        ON ps.VendorNumber = ss.VendorNo
        AND ps.Brand = ss.Brand

    LEFT JOIN FreightSummary fs
        ON ps.VendorNumber = fs.VendorNumber

    ORDER BY
        ps.TotalPurchaseDollars DESC;

    """
    logging.info("Executing vendor summary query...")
    vendor_sales_summary = pd.read_sql_query(query, engine)
    logging.info("Vendor summary query executed successfully.")
    return vendor_sales_summary
    
def clean_data(df):
    """
    Cleans the dataframe and creates business KPIs.
    """

    logging.info("Cleaning vendor summary data...")

    # Data Cleaning
    df["Volume"] = df["Volume"].astype(float)

    df.fillna(0, inplace=True)

    df["VendorName"] = df["VendorName"].str.strip()

    df["Description"] = df["Description"].str.strip()

    # ---------------- Feature Engineering ---------------- #

    # Gross Profit
    df["GrossProfit"] = (
        df["TotalSalesDollars"]
        - df["TotalPurchaseDollars"]
    )

    # Profit Margin
    df["ProfitMargin"] = np.where(
        df["TotalSalesDollars"] == 0,
        0,
        (df["GrossProfit"] / df["TotalSalesDollars"]) * 100
    )

    # Stock Turnover
    df["StockTurnover"] = np.where(
        df["TotalPurchaseQuantity"] == 0,
        0,
        df["TotalSalesQuantity"] /
        df["TotalPurchaseQuantity"]
    )

    # Sales to Purchase Ratio
    df["SalesToPurchaseRatio"] = np.where(
        df["TotalPurchaseDollars"] == 0,
        0,
        df["TotalSalesDollars"] /
        df["TotalPurchaseDollars"]
    )

    # Remove inf values
    df.replace([np.inf, -np.inf], 0, inplace=True)

    df.fillna(0, inplace=True)

    logging.info("Feature engineering completed successfully.")

    return df

def ingest_db(df, table_name, engine):
    """
    Upload dataframe into MySQL.
    """

    logging.info(f"Uploading {table_name} to MySQL...")

    df.to_sql(
        table_name,
        con=engine,
        if_exists="replace",
        index=False,
        chunksize=10000
    )

    logging.info(f"{table_name} uploaded successfully.")
    
if __name__ == "__main__":
    import time
    start=time.time()

    logging.info("Vendor Summary Pipeline Started")
    vendor_sales_summary = create_vendor_summary(engine)
    vendor_sales_summary = clean_data(vendor_sales_summary)
    ingest_db(
        vendor_sales_summary,
        "vendor_sales_summary",
        engine
    )
    logging.info("Vendor Summary Pipeline Completed")
    print("Vendor Summary Table Created Successfully!")
    end = time.time()
    print(f"Time Taken: {(end-start)/60:.2f} minutes")
    logging.info(f"Time Taken: {(end-start)/60:.2f} minutes")