# Installing pgvector on Windows (PostgreSQL 18.0)

## Option 1: Pre-built Binary (Easiest)

1. Download pre-built pgvector for Windows from:
   https://github.com/pgvector/pgvector/releases

2. Look for: `pgvector-v0.X.X-windows-x64.zip`

3. Extract and copy files to PostgreSQL directory:
   ```
   vector.dll -> C:\Program Files\PostgreSQL\18\lib\
   vector.control, vector--*.sql -> C:\Program Files\PostgreSQL\18\share\extension\
   ```

4. Restart PostgreSQL service (as Administrator):
   ```powershell
   net stop postgresql-x64-18
   net start postgresql-x64-18
   ```

## Option 2: Build from Source (Advanced)

### Requirements:
- Visual Studio 2019 or later with C++ tools
- PostgreSQL 18 development files

### Build Steps:
```powershell
# Clone repository
git clone https://github.com/pgvector/pgvector.git
cd pgvector

# Build (requires Visual Studio)
nmake /F Makefile.win

# Install
nmake /F Makefile.win install
```

## Quick Test

Run this after installation:
```bash
python -c "
from sqlalchemy import text
from core.database import engine

with engine.connect() as conn:
    try:
        conn.execute(text('CREATE EXTENSION IF NOT EXISTS vector'))
        conn.commit()
        print('✓ pgvector installed successfully!')
    except Exception as e:
        print(f'✗ Failed: {e}')
"
```

