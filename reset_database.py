"""
Reset Database - Drop and Recreate All Tables
"""
import sys

# Windows Unicode fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

from sqlalchemy import text
from core.database import DATABASE_URL, init_db, db_session

print("")
print("=" * 60)
print("DATABASE RESET")
print("=" * 60)
print("")
print(f"Database: {DATABASE_URL}")
print("")

# Drop and recreate all tables
init_db(drop_existing=True)

# Verify
with db_session() as session:
    result = session.execute(text("SELECT COUNT(*) FROM properties"))
    count = result.scalar()
    print(f"\n✓ Database reset complete!")
    print(f"  Properties table: {count} rows (empty)")

print("")
print("Ready for fresh scrape with AI validation!")
print("")
