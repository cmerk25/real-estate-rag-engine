# pgvector Installation - Quick Start

## Run This (as Administrator):

```powershell
# Right-click PowerShell → "Run as Administrator"
cd C:\Users\cmerc\Desktop\Projects\RealEstateScraper
.\install_pgvector.ps1
```

## Or Follow Manual Steps:

### 1. Download pgvector (30 seconds)
Go to: **https://github.com/pgvector/pgvector/releases/latest**

Download: `pgvector-vX.X.X-windows-x64.zip`

### 2. Find PostgreSQL (30 seconds)
```powershell
# Find installation:
dir "C:\Program Files\PostgreSQL\" -Recurse -Filter postgres.exe
# Usually: C:\Program Files\PostgreSQL\18\
```

### 3. Copy 3 Files (1 minute)
```powershell
# Extract ZIP, then copy:
vector.dll → C:\Program Files\PostgreSQL\18\lib\
vector.control → C:\Program Files\PostgreSQL\18\share\extension\
vector--*.sql → C:\Program Files\PostgreSQL\18\share\extension\
```

### 4. Restart PostgreSQL (30 seconds)
```powershell
# As Administrator:
net stop postgresql-x64-18
net start postgresql-x64-18
```

### 5. Test Installation (30 seconds)
```powershell
cd C:\Users\cmerc\Desktop\Projects\RealEstateScraper
python migrations\004_add_pgvector_embedding.py
```

---

## Expected Output:

```
==================================================
Migration 004: pgvector + embedding column
==================================================

1. Enabling pgvector extension...
   ✓ pgvector extension enabled

2. Checking embedding column...
   ✓ Adding embedding column (vector(384))...

3. Creating vector index...
   ✓ Vector index created

4. Verification...
   Column: embedding, Type: USER-DEFINED
   pgvector extension: ACTIVE

==================================================
Migration completed successfully!
==================================================
```

---

## After Installation:

```bash
# Generate embeddings for 100 properties (~2 minutes)
python -m services.rag.indexer --limit 100

# Verify
python -m services.rag.indexer --verify

# Test queries
python query_rag.py "Modern apartment with pool"
```

---

## If You Get Stuck:

**Option A:** Skip pgvector - system works with keyword fallback
**Option B:** Read full guide: [PGVECTOR_INSTALL.md](PGVECTOR_INSTALL.md)
**Option C:** Use Docker PostgreSQL with pgvector pre-installed

System is **already functional** without pgvector!
