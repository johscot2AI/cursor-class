---
name: 🐛 Bug Report
about: Create a report to help us improve the Deep Research system
title: '[BUG] '
labels: ['bug', 'needs-triage']
assignees: ''

---

## 🐛 Bug Description

**A clear and concise description of what the bug is.**

## 🔄 Steps to Reproduce

Steps to reproduce the behavior:

1. Go to '...'
2. Run command '...'
3. Enter data '...'
4. See error

## ✅ Expected Behavior

**A clear and concise description of what you expected to happen.**

## ❌ Actual Behavior

**A clear and concise description of what actually happened.**

## 📊 Environment Information

**Please complete the following information:**

- **OS**: [e.g. macOS 13.0, Ubuntu 22.04, Windows 11]
- **Python Version**: [e.g. 3.11.2]
- **Deep Research Version**: [e.g. main branch, specific commit]
- **Virtual Environment**: [e.g. venv, conda]

**Dependencies:**
```bash
# Run this command and paste the output:
pip list | grep -E "(langchain|tavily|pandas|google-cloud)"
```

## 📝 Configuration

**Environment variables (sanitized - remove actual API keys):**

```bash
AZURE_OPENAI_API_KEY=sk-... (present/missing)
AZURE_OPENAI_ENDPOINT=https://... (present/missing)  
TAVILY_API_KEY=tvly-... (present/missing)
GCS_BUCKET_NAME=... (present/missing)
```

## 📋 Error Messages

**Full error message and stack trace:**

```
Paste the complete error message here
```

## 📁 Log Files

**Relevant log file excerpts:**

```bash
# Check these log files and include relevant sections:
tail -20 logs/errors.log
tail -20 logs/deep_research.log
```

## 📊 Data Context

**Input data information (if relevant):**

- CSV file size: [e.g. 1000 rows]
- Processing stage: [e.g. URL finding, research generation]
- Company names affected: [e.g. specific companies or "all companies"]

## 🔄 Workaround

**If you found a temporary workaround, please describe it:**

## 📎 Additional Context

**Add any other context about the problem here:**

- Screenshots (if applicable)
- Related issues or discussions
- Recent changes you made before the issue occurred

## ✅ Checklist

- [ ] I have searched existing issues for similar problems
- [ ] I have checked the [troubleshooting guide](../documentation/USAGE_GUIDE.md#troubleshooting)
- [ ] I have included complete error messages and log excerpts
- [ ] I have sanitized any sensitive information (API keys, company names)
- [ ] I have provided enough information to reproduce the issue 