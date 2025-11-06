import requests
import json
import pandas as pd
import time
from datetime import datetime, timedelta

# --- Configuration ---
HYPERLIQUID_API_URL = "https://api.hyperliquid.xyz/info"
COIN_SYMBOL = "BTC"
INTERVAL = "12h"
# Set to 1825 days (5 years) to fetch a long history, approximating "all data"
# Note: APIs often limit a single request to ~5000 candles, which this request should be under.
DAYS_OF_HISTORY = 1825

def fetch_hyperliquid_candles(coin: str, interval: str, days: int) -> pd.DataFrame:
    """
    Fetches historical candlestick data for a given coin and interval from Hyperliquid.

    Args:
        coin: The perpetual future symbol (e.g., "BTC", "ETH").
        interval: The candle interval (e.g., "1m", "1h", "12h", "1d").
        days: The number of days of history to fetch back from now. Note that
              most exchanges cap the results at around 5000 candles per request.

    Returns:
        A Pandas DataFrame containing the OHLCV data.
    """
    print(f"Fetching {days} days of {interval} candles for {coin}...")

    # Calculate timestamps in milliseconds
    current_ms = int(time.time() * 1000)
    start_time_ms = current_ms - int(timedelta(days=days).total_seconds() * 1000)

    # Construct the correct JSON payload for the POST request (using 'candleSnapshot')
    payload = {
        "type": "candleSnapshot",
        "req": {
            "coin": coin,
            "interval": interval,
            "startTime": start_time_ms,
            "endTime": current_ms
        }
    }

    try:
        # Hyperliquid uses POST requests for data retrieval
        response = requests.post(
            HYPERLIQUID_API_URL,
            headers={'Content-Type': 'application/json'},
            data=json.dumps(payload),
            timeout=10 # Set a timeout for the request
        )
        response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)

        data = response.json()

        if not data:
            print("No data returned. Check coin symbol or interval. This may also occur if the requested range is too far in the past or exceeds the 5000 candle limit.")
            return pd.DataFrame()

        # Data processing and conversion to DataFrame
        df = pd.DataFrame(data)

        # --- FIX: Explicitly select and rename columns to handle extraneous API fields ---
        # The Hyperliquid response includes 't', 'o', 'h', 'l', 'c', and 'n' (Number of trades/Volume)
        column_mapping = {
            't': 'Timestamp_ms',
            'o': 'Open',
            'h': 'High',
            'l': 'Low',
            'c': 'Close',
            'n': 'Volume' # Use 'n' (number of trades) as the volume proxy
        }

        # 1. Rename columns
        df = df.rename(columns=column_mapping)

        # 2. Select only the 6 required columns (Time, OHLCV) and drop any others ('T', 'i', 's', etc.)
        df = df[['Timestamp_ms', 'Open', 'High', 'Low', 'Close', 'Volume']]

        # 3. Convert timestamp to datetime and set as index
        df['time'] = pd.to_datetime(df['Timestamp_ms'], unit='ms')
        df = df.set_index('time')
        df = df.drop(columns=['Timestamp_ms']) # Remove the raw timestamp column

        # 4. Convert price and volume columns from string (as returned by API) to numeric
        numeric_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        for col in numeric_cols:
             # Set errors='coerce' to turn non-numeric values into NaN
             df[col] = pd.to_numeric(df[col], errors='coerce')

        return df

    except requests.exceptions.RequestException as e:
        print(f"An error occurred during the API request: {e}")
        return pd.DataFrame()
    except json.JSONDecodeError:
        print("Failed to decode JSON response.")
        try:
             # Print response text if available for debugging
             print(f"Response text: {response.text}")
        except NameError:
             pass
        return pd.DataFrame()
    except Exception as e:
        # Catch unexpected errors during pandas processing
        print(f"An unexpected error occurred: {e}")
        return pd.DataFrame()

# --- Main execution block ---
if __name__ == "__main__":
    btc_candles_df = fetch_hyperliquid_candles(
        coin=COIN_SYMBOL,
        interval=INTERVAL,
        days=DAYS_OF_HISTORY
    )

    if not btc_candles_df.empty:
        print("\n--- Download Successful ---")
        print(f"First 5 rows of {COIN_SYMBOL}.{INTERVAL} data:")
        print(btc_candles_df.head())

        # You can save the data to a CSV file
        filename = f"{COIN_SYMBOL}_{INTERVAL}_chart_data.csv"
        btc_candles_df.to_csv(filename)
        print(f"\nData saved to {filename}")