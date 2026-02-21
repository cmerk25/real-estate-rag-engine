#!/usr/bin/env python3
"""
Run ALL scrapers in PARALLEL + enrichment
Much faster than sequential execution!
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import time

def main():
    print("=" * 70)
    print("PARALLEL SCRAPER EXECUTION")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Launch all scrapers in parallel
    scrapers = [
        ("run_remaxrd.py", "RemaxRD"),
        ("run_mudate.py", "Mudate"),
        ("run_mrhome.py", "MrHome"),
        ("run_tucasard.py", "TuCasa"),
        ("run_plusval_full.py", "Plusval"),
        ("run_grupal.py", "Grupal"),
        ("run_supercasas.py", "Supercasas"),
    ]

    print("\n[INFO] Launching all scrapers in parallel...")
    processes = {}

    import os
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}

    for script, name in scrapers:
        print(f"  [START] {name}")
        log_file = open(f"{name.lower()}_scraper.log", "w", encoding="utf-8")
        proc = subprocess.Popen(
            [sys.executable, "-u", script],
            cwd=Path(__file__).parent,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env,
        )
        processes[name] = (proc, log_file)

    print(f"\n[INFO] All {len(scrapers)} scrapers running in parallel!")
    print("[INFO] Monitor logs: tail -f *_scraper.log")

    # Wait for all to complete
    print("\n[INFO] Waiting for scrapers to complete...")
    results = {}

    while processes:
        for name, (proc, log_file) in list(processes.items()):
            retcode = proc.poll()
            if retcode is not None:
                log_file.close()
                results[name] = retcode == 0
                status = "[OK]" if retcode == 0 else "[FAILED]"
                print(f"  {status} {name} completed (exit code: {retcode})")
                del processes[name]

        if processes:
            time.sleep(5)  # Check every 5 seconds

    # Summary
    print("\n" + "=" * 70)
    print("SCRAPER RESULTS")
    print("=" * 70)
    for name, success in results.items():
        status = "[OK]" if success else "[FAILED]"
        print(f"  {status} {name}")

    success_count = sum(1 for s in results.values() if s)
    print(f"\n  Total: {success_count}/{len(results)} scrapers succeeded")

    # Database stats
    print("\n" + "=" * 70)
    print("DATABASE STATISTICS")
    print("=" * 70)

    try:
        from sqlalchemy import create_engine, text
        from core.database import DATABASE_URL

        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            total = conn.execute(text("SELECT COUNT(*) FROM properties")).scalar()
            enriched = conn.execute(text(
                "SELECT COUNT(*) FROM properties WHERE features_extracted IS NOT NULL"
            )).scalar()

            # By source
            result = conn.execute(text(
                "SELECT source_site, COUNT(*) as count FROM properties "
                "GROUP BY source_site ORDER BY count DESC"
            ))

            print(f"  Total properties: {total:,}")
            print(f"  Enriched: {enriched:,} ({enriched/total*100:.1f}%)")
            print(f"\n  Properties by source:")
            for row in result:
                print(f"    {row[0]:20s} {row[1]:,}")
    except Exception as e:
        print(f"  Could not fetch stats: {e}")

    print("\n" + "=" * 70)
    print("ALL SCRAPERS DONE")
    print("=" * 70)
    print("\nTo run enrichment separately: python run_full_enrichment.py")
    print("=" * 70)


if __name__ == "__main__":
    main()
