# AI Janitor - Parallel Processing Quick Start

## Current Status
- **Total Properties:** 22,282
- **Already Processed:** 18,356 (82.4%)
- **Remaining to Process:** 3,925 (17.6%)
- **Current Rate:** ~270 props/hour (single process)
- **Estimated Time (single):** ~14.5 hours

## Parallel Processing (Recommended)

### 🚀 Launch Parallel Janitor

**Option A: Windows Batch Script**
```bash
cd RealEstateScraper
run_janitor_parallel.bat
```

**Option B: PowerShell Script**
```powershell
cd RealEstateScraper
.\run_janitor_parallel.ps1
```

This will:
- Launch 3 parallel janitor processes
- Each handles ~1,400 properties at 5 RPM
- Total: ~14 RPM (within free tier)
- **Expected completion: ~4-5 hours**

### 📊 Monitor Progress

**Live Dashboard (Auto-refresh every 30s)**
```bash
python monitor_janitor_live.py
```

**One-Time Status Check**
```bash
python check_janitor_status.py
```

### 🎯 What Gets Fixed

The AI Janitor validates and corrects:
- ✅ Missing bedrooms/bathrooms (5,369 / 9,235 properties)
- ✅ Missing construction size (4,347 properties)
- ✅ Incorrect prices and currency
- ✅ Property type classification
- ✅ Listing type (rent/sale)
- ✅ Clean descriptions
- ✅ Extract features
- ✅ Filter bad images

### ⚠️ Important Notes

1. **Database must be running** (PostgreSQL)
2. **GEMINI_API_KEY must be set** in `.env`
3. **Free tier limit:** 14 RPM, 1M tokens/day
4. **Don't exceed 14 RPM total** across all processes
5. **Cost:** $0.00 (free tier) or ~$0.42 for all properties (paid)

### 🛑 Stop All Processes

- Close all 3 janitor windows
- Or: Press Ctrl+C in each window

### 📈 After Completion

Once all 3,925 properties are processed:
1. Check final status: `python check_janitor_status.py`
2. Review errors: Check properties with `data_status='error'`
3. Re-run failed: `UPDATE properties SET data_status='raw' WHERE data_status='error'`
4. Verify data quality improved in the frontend

### 🔧 Troubleshooting

| Issue | Solution |
|-------|----------|
| "Database deadlock" | Stop scrapers, retry |
| "429 Rate Limit" | Lower `--rpm` to 3-4 per process |
| Process stuck | Kill and restart |
| GEMINI_API_KEY error | Check `.env` file |

### 📊 Expected Results

After processing completes:
- ~22,000+ properties with complete data
- All critical fields validated
- Clean descriptions
- Bad images filtered
- Ready for production use

---

**Ready to start?** Run: `run_janitor_parallel.bat`
