"""
Monitor AI Janitor progress in real-time.
Shows current processing status, completion rate, and estimated time remaining.
"""
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from datetime import datetime, timedelta

load_dotenv()

DB_URL = os.getenv('DATABASE_URL', 'postgresql://scraper_user:12345@127.0.0.1:5432/real_estate_db')
engine = create_engine(DB_URL)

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

def get_error_samples():
    """Get sample of recent errors"""
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT id, title, cleaning_error
            FROM properties
            WHERE data_status = 'error'
            ORDER BY last_scraped_at DESC
            LIMIT 5
        """))
        return list(result)

def estimate_time_remaining(raw_count, rate_per_hour=840):
    """Estimate time to complete based on free tier rate"""
    if raw_count == 0:
        return "Complete!"

    hours = raw_count / rate_per_hour
    if hours < 1:
        return f"{int(hours * 60)} minutes"
    elif hours < 24:
        return f"{hours:.1f} hours"
    else:
        return f"{hours/24:.1f} days"

def main():
    print("\n" + "="*70)
    print("  AI JANITOR - PROCESSING STATUS")
    print("="*70)

    status_counts, total = get_status_distribution()

    # Calculate progress
    ready = status_counts.get('ready', 0)
    cleaning = status_counts.get('cleaning', 0)
    raw = status_counts.get('raw', 0)
    error = status_counts.get('error', 0)

    processed = ready + error
    progress_pct = (processed / total * 100) if total > 0 else 0

    print(f"\n[PROGRESS] Overall: {processed}/{total} ({progress_pct:.1f}%)")
    print("\n" + "-"*70)
    print(f"  {'Status':<15} {'Count':>8}  {'Percentage':>12}  {'Bar'}")
    print("-"*70)

    for status, count in status_counts.items():
        pct = (count / total * 100) if total > 0 else 0
        bar_len = int(pct / 2)  # 50 chars = 100%
        bar = "#" * bar_len + "." * (50 - bar_len)

        # Prefix by status
        prefix = {
            'ready': '[OK]',
            'cleaning': '[>>]',
            'raw': '[--]',
            'error': '[!!]',
            'NULL': '[??]'
        }.get(status, '[??]')

        print(f"  {prefix} {status:<12} {count:>8}  {pct:>11.1f}%  {bar[:30]}")

    print("-"*70)

    # Processing rate
    recent = get_recent_completions()
    if recent > 0:
        print(f"\n[RATE] Processing: ~{recent} properties/hour")

    # Time estimate
    if raw > 0:
        eta = estimate_time_remaining(raw, rate_per_hour=recent if recent > 0 else 840)
        print(f"[TIME] Estimated remaining: {eta}")
        print(f"       ({raw} properties left to process)")

    # Errors
    if error > 0:
        print(f"\n[ERROR] {error} properties failed")
        print("\n   Recent error samples:")
        errors = get_error_samples()
        for err in errors[:3]:
            print(f"   - [{err[0]}] {err[1][:50]}...")
            print(f"     Error: {err[2][:100]}")

    # Current activity
    if cleaning > 0:
        print(f"\n[ACTIVE] Currently processing: {cleaning} properties")

    print("\n" + "="*70)

    if raw == 0 and cleaning == 0:
        print("[SUCCESS] ALL PROPERTIES PROCESSED!")
        print(f"          Ready: {ready} | Errors: {error}")
    elif cleaning > 0:
        print("[RUNNING] Janitor is currently running...")
    else:
        print("[READY] Ready to start processing")
        print("        Run: python run_janitor.py")

    print("="*70 + "\n")

if __name__ == "__main__":
    main()
