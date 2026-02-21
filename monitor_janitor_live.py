"""
Live monitoring dashboard for AI Janitor progress.
Auto-refreshes every 30 seconds to show real-time status.
Press Ctrl+C to exit.
"""
import os
import time
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

DB_URL = os.getenv('DATABASE_URL', 'postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db')
engine = create_engine(DB_URL)

def clear_screen():
    """Clear terminal screen"""
    os.system('cls' if os.name == 'nt' else 'clear')

def get_status_distribution():
    """Get count of properties by data_status"""
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT
                COALESCE(data_status, 'NULL') as status,
                COUNT(*) as count
            FROM properties
            WHERE status = 'available'
            GROUP BY data_status
            ORDER BY
                CASE data_status
                    WHEN 'ready' THEN 1
                    WHEN 'cleaning' THEN 2
                    WHEN 'raw' THEN 3
                    WHEN 'error' THEN 4
                    ELSE 5
                END
        """))

        status_counts = {}
        total = 0
        for row in result:
            status_counts[row[0]] = row[1]
            total += row[1]

        return status_counts, total

def get_recent_completions():
    """Get count of properties completed in last hour"""
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT COUNT(*)
            FROM properties
            WHERE
                data_status = 'ready'
                AND last_cleaned_at >= NOW() - INTERVAL '1 hour'
        """))
        return result.scalar() or 0

def estimate_time_remaining(raw_count, rate_per_hour):
    """Estimate time to complete based on current rate"""
    if raw_count == 0 or rate_per_hour == 0:
        return "Complete!" if raw_count == 0 else "Calculating..."

    hours = raw_count / rate_per_hour
    if hours < 1:
        return f"{int(hours * 60)} minutes"
    elif hours < 24:
        return f"{hours:.1f} hours"
    else:
        return f"{hours/24:.1f} days"

def display_status():
    """Display current status"""
    status_counts, total = get_status_distribution()

    # Calculate progress
    ready = status_counts.get('ready', 0)
    cleaning = status_counts.get('cleaning', 0)
    raw = status_counts.get('raw', 0)
    error = status_counts.get('error', 0)

    processed = ready + error
    progress_pct = (processed / total * 100) if total > 0 else 0

    # Processing rate
    recent = get_recent_completions()

    # Time estimate
    eta = estimate_time_remaining(raw, rate_per_hour=recent if recent > 0 else 840)

    # Display
    print("=" * 70)
    print("  AI JANITOR - LIVE MONITORING DASHBOARD")
    print("  " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 70)
    print()
    print(f"[PROGRESS] {processed}/{total} ({progress_pct:.1f}%)")
    print()
    print("-" * 70)
    print(f"  {'Status':<15} {'Count':>8}  {'Percentage':>12}  {'Bar'}")
    print("-" * 70)

    for status, count in status_counts.items():
        pct = (count / total * 100) if total > 0 else 0
        bar_len = int(pct / 2)
        bar = "#" * bar_len + "." * (50 - bar_len)

        prefix = {
            'ready': '[OK]',
            'cleaning': '[>>]',
            'raw': '[--]',
            'error': '[!!]',
            'NULL': '[??]'
        }.get(status, '[??]')

        print(f"  {prefix} {status:<12} {count:>8}  {pct:>11.1f}%  {bar[:30]}")

    print("-" * 70)
    print()

    if recent > 0:
        print(f"[RATE] Processing: ~{recent} properties/hour")
    else:
        print("[RATE] Processing: Calculating...")

    if raw > 0:
        print(f"[TIME] Estimated remaining: {eta}")
        print(f"       ({raw} properties left to process)")
    else:
        print("[TIME] All properties processed!")

    if cleaning > 0:
        print()
        print(f"[ACTIVE] Currently processing: {cleaning} properties")

    print()
    print("=" * 70)

    if raw == 0 and cleaning == 0:
        print("[SUCCESS] ALL PROPERTIES PROCESSED!")
        print(f"          Ready: {ready} | Errors: {error}")
    elif cleaning > 0:
        print("[RUNNING] Janitor is currently running...")
        print("          Auto-refresh in 30 seconds... (Ctrl+C to exit)")
    else:
        print("[READY] Ready to start processing")
        print("        Run: python run_janitor_parallel.bat")

    print("=" * 70)

def main():
    """Main monitoring loop"""
    print("\nStarting live monitoring... Press Ctrl+C to exit.\n")
    time.sleep(2)

    try:
        while True:
            clear_screen()
            display_status()
            time.sleep(30)  # Refresh every 30 seconds
    except KeyboardInterrupt:
        print("\n\n[EXIT] Monitoring stopped by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n[ERROR] {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
