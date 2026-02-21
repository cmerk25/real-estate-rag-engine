
from core.database import db_session
from core.models import Property
from sqlalchemy import text

def clean():
    with db_session() as session:
        # Check corrupt records
        count = session.query(Property).filter(Property.source_url.like('%javascript%')).count()
        print(f"Found {count} corrupt 'javascript' records.")
        
        if count > 0:
            # Delete them
            session.query(Property).filter(Property.source_url.like('%javascript%')).delete(synchronize_session=False)
            session.commit()
            print("✅ Deleted corrupt records.")
        else:
            print("No corrupt records found.")

if __name__ == "__main__":
    clean()
