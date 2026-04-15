import time
import requests
import psycopg2
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler

DB_CONFIG = {
    'host': 'localhost',
    'dbname': 'pricedb',
    'user': 'postgres',
    'password': 'StrongPassword123'
}

COINS = {
    'Bitcoin': 'bitcoin',
    'Ethereum': 'ethereum'
}

def fetch_prices() -> dict:
    """Fetch current USD prices from CoinGecko. Returns {name: price}."""
    ids = ','.join(COINS.values())
    response = requests.get(
        'https://api.coingecko.com/api/v3/simple/price',
        params={'ids': ids, 'vs_currencies': 'usd'},
        timeout=10
    )
    response.raise_for_status()
    data = response.json()
    return {name: data[cg_id]['usd'] for name, cg_id in COINS.items()}

def store_prices(prices: dict):
    """Insert a batch of prices into PostgreSQL."""
    with psycopg2.connect(**DB_CONFIG) as conn:
        with conn.cursor() as cursor:
            rows = [(name, price) for name, price in prices.items()]
            cursor.executemany(
                'INSERT INTO prices (asset, price, captured_at) VALUES (%s, %s, NOW())',
                rows
            )
        conn.commit()

def run_pipeline():
    """Main job: fetch prices and store them. Called by the scheduler."""
    try:
        prices = fetch_prices()
        store_prices(prices)
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        print(f"[{ts}] Stored {len(prices)} prices: " +
              ", ".join(f"{k}=${v:,.2f}" for k, v in prices.items()))
    except requests.RequestException as e:
        print(f"[API ERROR] {e}")
    except psycopg2.Error as e:
        print(f"[DB ERROR] {e}")
    except Exception as e:
        print(f"[ERROR] {e}")

def main():
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        run_pipeline,
        'interval',
        hours=1,
        next_run_time=datetime.now()   # Run immediately on start
    )
    scheduler.start()
    print("Scheduler running. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        scheduler.shutdown()
        print("Scheduler stopped cleanly.")

if __name__ == '__main__':
    main()