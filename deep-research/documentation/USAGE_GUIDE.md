# Usage Guide

## 🚀 Quick Start

### Basic Usage
```bash
# Activate environment and run integrated workflow
source venv/bin/activate
python run_research.py
```

The system now uses an **integrated workflow** that automatically finds missing URLs and immediately starts research for each company - no separate URL discovery phase required.

## 📋 Prerequisites Checklist

### ✅ Environment Setup
- [ ] Python 3.11+ installed
- [ ] Virtual environment created and activated
- [ ] Dependencies installed via `pip install -r requirements.txt`
- [ ] Required environment variables configured

### ✅ API Keys Required
- [ ] Azure OpenAI API key and endpoint configured
- [ ] Tavily API key configured
- [ ] (Optional) Google Cloud Storage credentials for report archival

### ✅ Input Data
- [ ] Customer CSV file in `inputs/` directory
- [ ] File contains required columns (CSAV_UNIQUE_NAME, BOOKINGS_AVG_FY22_FY24_K, etc.)
- [ ] Data filtered for 400K+ bookings (or use provided filtered file)

## 🔄 Integrated Workflow Steps

### Step 1: Data Preparation
1. **Input File**: Place customer CSV in `inputs/` directory
2. **Automatic Selection**: System uses most recently modified CSV file
3. **Current Dataset**: `all_400k_plus_customers.csv` (23,519 records, 11,909 CSAVs)

### Step 2: Integrated Processing
```bash
cd /path/to/deep-research
source venv/bin/activate
python run_research.py
```

**For each company, the system automatically:**
1. ✅ **Check URL**: Verify if company website exists in database
2. 🔍 **Find URL** (if missing): Use Tavily API to discover company website
3. 💾 **Save URL**: Update database immediately with discovered URL
4. 🤖 **Start Research**: Begin AI research using the company website as primary source
5. 📄 **Generate Reports**: Create Markdown, JSON, and Word documents
6. ☁️ **Upload to Cloud**: Save reports to Google Cloud Storage
7. ✅ **Update Database**: Save research results and continue to next company

### Step 3: Monitor Progress

## 📊 Logging and Monitoring

### Log File Structure
The system creates organized log files in the `logs/` directory:

```
logs/
├── deep_research.log     # Main application log (all activities)
├── errors.log           # Error-only log for troubleshooting
├── workflow.log         # Workflow-specific operations
├── cli.log              # Command-line interface operations
├── research.log         # Research agent operations
├── url_finder.log       # URL discovery operations
└── [module_name].log    # Additional module-specific logs
```

### Log Monitoring
```bash
# Watch main log in real-time
tail -f logs/deep_research.log

# Monitor errors only
tail -f logs/errors.log

# Check workflow progress
tail -f logs/workflow.log

# View all recent activity
tail -f logs/*.log
```

### Log Levels
- **INFO**: Normal operations, progress updates, successful completions
- **WARNING**: Non-critical issues, fallback operations, user prompts
- **ERROR**: Critical failures, API errors, processing failures

### Production Monitoring
```bash
# Check system health
grep "ERROR" logs/errors.log | tail -10

# Monitor workflow progress
grep "Processing CSAV" logs/workflow.log | tail -5

# View completion statistics
grep "Research completed" logs/research.log | wc -l
```

## 🔧 Command Line Options

### Integrated Workflow (Default)
```bash
python run_research.py
```
**Integrated processing that automatically:**
- ✅ Finds missing URLs as needed (integrated into research flow)
- ✅ Processes research by CSAV (parent companies for efficiency)
- ✅ Generates comprehensive reports for each company
- ✅ Updates database with URLs and research results in real-time
- ✅ No separate phases - seamless URL discovery → research → save workflow

### CLI Interface
```bash
python cli.py
```
**Provides:**
- ✅ Environment validation
- ✅ Automated workflow execution
- ✅ Comprehensive logging
- ✅ Error handling and recovery

## 📈 Performance Monitoring

### Progress Indicators
```
🔬 Deep Research Workflow
==================================================
Found latest input file: inputs/all_400k_plus_customers.csv
Loaded database with 23,519 records
🏢 Processing research by CSAV (parent companies) with integrated URL finding

📊 Research scope:
   Total records needing research: 15,234
   Unique CSAV parents to research: 7,892
   Efficiency gain: 1.9x reduction

🔍 Processing CSAV 1/7,892: MICROSOFT CORPORATION UNITED STATES ENTERPRISE
   Will update 12 SAVM records
🔍 Finding URL for CSAV: Microsoft Corporation (if needed)
✅ Found URL for CSAV Microsoft Corporation: https://microsoft.com
💾 Updated URL in database for 12 SAVM records under CSAV: Microsoft Corporation
🌐 Researching parent company: Microsoft Corporation
✅ Research completed for CSAV: MICROSOFT CORPORATION UNITED STATES ENTERPRISE
   📄 Report length: 19,423 characters
   📊 Updated 12 SAVM records
```

### Success Metrics
- **Processing Rate**: ~4 minutes per CSAV research
- **Report Quality**: 19K+ characters average length
- **Efficiency Gain**: 2.0x reduction through CSAV deduplication
- **Total Time**: ~794 hours for complete 400K+ dataset
- **Log Coverage**: 100% of operations logged with timestamps

## 🛠️ Troubleshooting

### Common Issues

#### API Connection Problems
```bash
# Check environment configuration
python -c "from src.deep_research.utils.env_config import print_env_status; print_env_status()"

# Monitor API calls in logs
grep "API" logs/deep_research.log | tail -10
```

#### GCS Upload Failures
```bash
# Check GCS configuration and credentials
grep "GCS" logs/errors.log | tail -5

# Verify credentials parsing
grep "credentials" logs/deep_research.log | tail -3
```

#### Research Generation Issues
```bash
# Check research agent logs
tail -20 logs/research.log

# Monitor specific company research
grep "company_name" logs/workflow.log
```

#### URL Discovery Problems
```bash
# Check URL finder operations
tail -20 logs/url_finder.log

# Monitor Tavily API calls
grep "Tavily" logs/deep_research.log | tail -5
```

### Error Recovery
```bash
# Restart from last successful point
python run_research.py

# Check processed records
grep "Research completed" logs/workflow.log | wc -l

# Verify database integrity
python -c "import pandas as pd; df = pd.read_csv('outputs/[latest_file].csv'); print(f'Total: {len(df)}, Researched: {df[\"research_report\"].notna().sum()}')"
```

### Log Analysis
```bash
# Generate summary report
python -c "
import pandas as pd
from pathlib import Path
log_files = list(Path('logs').glob('*.log'))
print('📊 Log File Summary:')
for log_file in log_files:
    lines = len(log_file.read_text().splitlines())
    size = log_file.stat().st_size / 1024  # KB
    print(f'  {log_file.name}: {lines:,} lines, {size:.1f} KB')
"
```

## 🔍 Advanced Usage

### Custom Logging Configuration
```python
from deep_research.utils.logging_config import setup_deep_research_logging

# Custom logger for specific operations
logger = setup_deep_research_logging(
    module_name="custom_operation",
    log_level=logging.DEBUG,
    console_output=True,
    log_to_file=True
)
```

### Batch Processing Monitoring
```bash
# Monitor batch progress
watch -n 30 'tail -5 logs/workflow.log | grep "Processing CSAV"'

# Track completion rate
watch -n 60 'grep "Research completed" logs/workflow.log | wc -l'

# Monitor error rate
watch -n 300 'grep "ERROR" logs/errors.log | tail -3'
```

### Performance Analysis
```bash
# Research timing analysis
grep "Research completed" logs/research.log | \
awk '{print $1, $2}' | \
uniq -c | \
sort -nr

# URL discovery success rate
total_url_attempts=$(grep "Finding URL" logs/url_finder.log | wc -l)
successful_urls=$(grep "Found URL" logs/url_finder.log | wc -l)
echo "URL Discovery Success Rate: $((successful_urls * 100 / total_url_attempts))%"
```

## 📋 Data Quality Checks

### Pre-Processing Validation
- **Booking Values**: Verified numeric and >= 400K threshold
- **Company Names**: Validated and sanitized for file system
- **CSAV Grouping**: Confirmed parent-child relationships
- **Duplicate Detection**: CSAV deduplication active

### Post-Processing Verification
```bash
# Check completion status
python -c "
import pandas as pd
df = pd.read_csv('outputs/research_results_all_400k_plus_customers_latest.csv')
completed = df['research_report'].notna().sum()
total = len(df)
print(f'Completion: {completed}/{total} ({completed/total*100:.1f}%)')
"
```

## 🔄 Resume Capability

### Automatic Resume
- System checks for existing research reports
- Skips records with recent research (within 30 days)
- Continues from last unprocessed CSAV
- Preserves all previous progress

### Manual Resume Control
```python
# Force regeneration of all research
RECENT_RESEARCH_DAYS = 0  # In configuration

# Extend research freshness window
RECENT_RESEARCH_DAYS = 90  # Reuse research within 90 days
```

## 📊 Batch Processing

### Default Configuration
- **Batch Size**: 10 companies per batch
- **Retry Logic**: 3 attempts per failed research
- **Delay**: 5 seconds between research requests
- **Progress Saving**: After each successful CSAV

### Custom Batch Settings
```python
# Modify in scripts/research_workflow.py
self.batch_size = 5     # Smaller batches for stability
self.max_retries = 5    # More retry attempts
```

## 🎯 Best Practices

### Optimal Runtime
- **Business Hours**: Run during low-usage periods for API limits
- **Monitoring**: Keep terminal session active for progress visibility
- **Backup**: Ensure output directory has sufficient storage space

### Data Management
- **Archive Old Results**: Move completed databases to archive folder
- **Clean Logs**: Regularly clean up large log files
- **Backup Configuration**: Keep environment variable backups secure

### Performance Optimization
- **API Limits**: Monitor Tavily API usage and rate limits
- **Memory Usage**: Process in smaller batches if memory constrained
- **Network Stability**: Ensure stable internet for continuous processing

---

*Last Updated: July 21, 2025*
*Usage Guide Version: 2.0 (CSAV-Optimized)* 