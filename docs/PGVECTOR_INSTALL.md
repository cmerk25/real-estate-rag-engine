# pgvector Installation Guide for Windows

## TL;DR - Easiest Method

**Option A: Pre-built Binaries** (Recommended - 5 minutes)
1. Download: https://github.com/pgvector/pgvector/releases
2. Extract and copy 3 files to PostgreSQL
3. Restart PostgreSQL service
4. Run: `python migrations/004_add_pgvector_embedding.py`

**Option B: Skip pgvector** (Works now)
- System already works with keyword fallback
- SQL queries unaffected
- Can add pgvector later

---

## Detailed Installation Steps

### Prerequisites Check

1. **Find your PostgreSQL installation:**
   ```powershell
   # Check if PostgreSQL is installed
   Get-Service | Where-Object {$_.Name -like "*postgres*"}

   # Common locations:
   # C:\Program Files\PostgreSQL\18\
   # C:\PostgreSQL\18\
   ```

2. **Verify you have admin access:**
   ```powershell
   # Right-click PowerShell → "Run as Administrator"
   ```

### Method 1: Pre-built Binaries (Easiest)

#### Step 1: Download pgvector

Go to: **https://github.com/pgvector/pgvector/releases/latest**

Look for one of these files:
- `pgvector-vX.X.X-windows-x64.zip`
- `pgvector-vX.X.X-pg18-windows-x64.zip`

Download and extract the ZIP file.

#### Step 2: Copy Files

You'll find these files in the extracted ZIP:

```
vector.dll              → Copy to: C:\Program Files\PostgreSQL\18\lib\
vector.control          → Copy to: C:\Program Files\PostgreSQL\18\share\extension\
vector--0.x.x.sql       → Copy to: C:\Program Files\PostgreSQL\18\share\extension\
vector--0.x.x--0.y.y.sql → Copy to: C:\Program Files\PostgreSQL\18\share\extension\
```

**PowerShell commands** (as Administrator):

```powershell
# Set your PostgreSQL path
$PG_HOME = "C:\Program Files\PostgreSQL\18"

# Copy DLL
Copy-Item "path\to\extracted\vector.dll" "$PG_HOME\lib\"

# Copy extension files
Copy-Item "path\to\extracted\vector*.*" "$PG_HOME\share\extension\"
```

#### Step 3: Restart PostgreSQL

```powershell
# As Administrator
net stop postgresql-x64-18
net start postgresql-x64-18

# Or use Services GUI (services.msc)
```

#### Step 4: Verify Installation

```powershell
cd C:\Users\cmerc\Desktop\Projects\RealEstateScraper
python migrations\004_add_pgvector_embedding.py
```

**Expected output:**
```
==================================================
Migration 004: pgvector + embedding column
==================================================

1. Enabling pgvector extension...
   ✓ pgvector extension enabled

2. Checking embedding column...
   ✓ Adding embedding column (vector(384))...
   ✓ embedding column added
```

---

### Method 2: Build from Source (Advanced)

**Requirements:**
- Visual Studio 2019 or later with "Desktop development with C++" workload
- PostgreSQL development headers

**Steps:**

1. **Install Visual Studio:**
   - Download: https://visualstudio.microsoft.com/downloads/
   - Select "Desktop development with C++"

2. **Clone pgvector:**
   ```powershell
   git clone https://github.com/pgvector/pgvector.git
   cd pgvector
   ```

3. **Set PostgreSQL path:**
   ```powershell
   $env:PG_HOME = "C:\Program Files\PostgreSQL\18"
   ```

4. **Build:**
   ```powershell
   # Open Visual Studio Developer Command Prompt
   nmake /F Makefile.win
   nmake /F Makefile.win install
   ```

5. **Restart PostgreSQL** (same as Method 1, Step 3)

---

### Method 3: Use Docker (Alternative)

If installation is problematic, use PostgreSQL with pgvector in Docker:

```powershell
# Pull image with pgvector pre-installed
docker pull ankane/pgvector

# Run PostgreSQL with pgvector
docker run -d `
  --name pgvector-postgres `
  -e POSTGRES_PASSWORD=yourpassword `
  -p 5432:5432 `
  ankane/pgvector

# Update your .env to point to localhost:5432
```

---

## Troubleshooting

### Problem: "pgvector extension not available"

**Cause:** Files not copied correctly or PostgreSQL not restarted

**Fix:**
```powershell
# 1. Verify files exist
Test-Path "C:\Program Files\PostgreSQL\18\lib\vector.dll"
Test-Path "C:\Program Files\PostgreSQL\18\share\extension\vector.control"

# 2. Check PostgreSQL logs
Get-Content "C:\Program Files\PostgreSQL\18\data\log\*.log" | Select-Object -Last 50

# 3. Restart service
net stop postgresql-x64-18
net start postgresql-x64-18
```

### Problem: "Permission denied"

**Cause:** Not running as Administrator

**Fix:**
- Right-click PowerShell → "Run as Administrator"
- Or use `runas /user:Administrator powershell`

### Problem: "DLL load failed"

**Cause:** Wrong architecture (32-bit vs 64-bit) or wrong PostgreSQL version

**Fix:**
- Ensure you downloaded **x64** version
- Verify PostgreSQL version: `SELECT version();` in psql
- Download pgvector matching your PostgreSQL version (PG18)

---

## Testing pgvector

After installation, test with:

```powershell
cd C:\Users\cmerc\Desktop\Projects\RealEstateScraper

# Test 1: Enable extension
python -c "
from sqlalchemy import text
from core.database import engine
with engine.connect() as conn:
    conn.execute(text('CREATE EXTENSION IF NOT EXISTS vector'))
    conn.commit()
    print('✓ pgvector works!')
"

# Test 2: Run migration
python migrations\004_add_pgvector_embedding.py

# Test 3: Generate embeddings (100 properties)
python -m services.rag.indexer --limit 100
```

---

## Do I Really Need pgvector?

**System works without pgvector:**
- ✅ Text-to-SQL queries work perfectly
- ✅ Metadata enrichment works
- ✅ Keyword-based semantic search works
- ❌ True vector similarity search unavailable

**pgvector adds:**
- ✅ True semantic similarity (cosine distance)
- ✅ Better relevance for vibe-based queries
- ✅ Similarity scoring (0-1)

**Verdict:**
- **For production**: Install pgvector
- **For testing/development**: Keyword fallback is fine
- **If blocked**: System still delivers value

---

## After pgvector is Installed

```bash
# 1. Run migration
python migrations/004_add_pgvector_embedding.py

# 2. Generate embeddings (test first)
python -m services.rag.indexer --limit 100

# 3. Verify
python -m services.rag.indexer --verify

# 4. Index all properties
python -m services.rag.indexer

# 5. Test vector search
python -c "
from services.rag.vector_search import PGVECTOR_AVAILABLE
print(f'pgvector available: {PGVECTOR_AVAILABLE}')
"
```

---

## Quick Reference

| Task | Command |
|------|---------|
| Check if installed | `python test_rag_system.py` |
| Enable extension | `python migrations/004_add_pgvector_embedding.py` |
| Generate embeddings | `python -m services.rag.indexer --limit 100` |
| Verify embeddings | `python -m services.rag.indexer --verify` |
| Query system | `python query_rag.py` |

---

## Support

- pgvector repo: https://github.com/pgvector/pgvector
- Installation issues: https://github.com/pgvector/pgvector/issues
- Windows-specific: Search for "pgvector windows" in issues

**Still stuck?** System works without pgvector - you can install it later!
