# 📖 Deep Research Documentation

Welcome to the comprehensive documentation for the Deep Research AI-powered sales intelligence system. This documentation covers everything you need to know to set up, configure, and use the system effectively.

## 📋 Documentation Overview

### 🚀 Getting Started
- **[Main README](../README.md)**: Project overview, quick start, and key features
- **[Configuration Guide](./CONFIGURATION.md)**: Environment setup and API configuration
- **[Usage Guide](./USAGE_GUIDE.md)**: Complete usage instructions with logging and monitoring

### 🏗️ System Architecture
- **[System Overview](./SYSTEM_OVERVIEW.md)**: Architecture, components, and design principles
- **[File Structure](./FILE_STRUCTURE.md)**: Project organization and file purposes

### 📊 Operations & Monitoring
- **[Logging & Monitoring](./USAGE_GUIDE.md#logging-and-monitoring)**: Production logging system
- **[Performance Monitoring](./USAGE_GUIDE.md#performance-monitoring)**: Real-time monitoring and metrics
- **[Troubleshooting](./USAGE_GUIDE.md#troubleshooting)**: Common issues and solutions

## 🎯 Quick Navigation

### For First-Time Users
1. **[📋 Configuration Guide](./CONFIGURATION.md)** - Set up your environment and API keys
2. **[🚀 Quick Start](../README.md#quick-start)** - Get running in minutes
3. **[📖 Usage Guide](./USAGE_GUIDE.md)** - Learn the integrated workflow

### For System Administrators
1. **[📊 Logging System](./USAGE_GUIDE.md#logging-and-monitoring)** - Monitor system health
2. **[🔧 Performance Tuning](./USAGE_GUIDE.md#performance-monitoring)** - Optimize operations
3. **[🛠️ Troubleshooting](./USAGE_GUIDE.md#troubleshooting)** - Diagnose and resolve issues

### For Developers
1. **[🏗️ System Overview](./SYSTEM_OVERVIEW.md)** - Understand the architecture
2. **[📁 File Structure](./FILE_STRUCTURE.md)** - Navigate the codebase
3. **[🤝 Contributing](../README.md#contributing)** - Development guidelines

## 🔥 Key Features Covered

### ✅ **Integrated Workflow**
- Seamless URL discovery → research → save process
- No separate phases or manual URL management
- Real-time processing with continuous updates

### ✅ **Production Logging**
- Comprehensive log file organization in `logs/` directory
- Real-time monitoring capabilities
- Error tracking and performance analysis

### ✅ **CSAV-Based Processing**
- 2.0x efficiency through parent-child company deduplication
- Intelligent relationship handling
- Optimized API usage and processing time

### ✅ **Multi-Format Output**
- Markdown reports for easy reading
- JSON data for system integration
- Word documents for business presentation
- Automatic cloud storage backup

### ✅ **Current Data Focus**
- 2024-2025 data filtering for relevance
- Website-grounded research methodology
- Real-time web search integration

## 📊 System Capabilities

```
📈 Production Scale:
   ✅ 23,519 customer records → 11,909 unique companies
   ✅ 2.0x efficiency gain through CSAV deduplication
   ✅ ~4 minutes per company research
   ✅ 19K+ character comprehensive reports
   ✅ 100% automated workflow with error recovery
   ✅ Real-time logging and monitoring
```

## 🛠️ Technical Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **AI Framework** | LangGraph + Azure OpenAI | Multi-agent research system |
| **Web Search** | Tavily API | Real-time data discovery |
| **Cloud Storage** | Google Cloud Storage | Report archival and sharing |
| **Data Processing** | Pandas + Python | CSV manipulation and analysis |
| **Logging** | Python logging | Production monitoring and debugging |
| **Document Generation** | python-docx + markdown | Multi-format report output |

## 📁 File Organization

```
documentation/
├── README.md              # This file - documentation index
├── SYSTEM_OVERVIEW.md     # Architecture and design principles  
├── CONFIGURATION.md       # Environment setup and API configuration
├── USAGE_GUIDE.md         # Complete usage instructions with logging
└── FILE_STRUCTURE.md      # Project organization and file purposes
```

## 🚀 Quick Start Links

| Task | Documentation Link |
|------|-------------------|
| **First-time setup** | [Configuration Guide](./CONFIGURATION.md) |
| **Run the system** | [Usage Guide](./USAGE_GUIDE.md#quick-start) |
| **Monitor progress** | [Logging & Monitoring](./USAGE_GUIDE.md#logging-and-monitoring) |
| **Troubleshoot issues** | [Troubleshooting Guide](./USAGE_GUIDE.md#troubleshooting) |
| **Understand architecture** | [System Overview](./SYSTEM_OVERVIEW.md) |
| **Navigate codebase** | [File Structure](./FILE_STRUCTURE.md) |

## 🆘 Support Resources

### 📖 **Documentation**
All guides include practical examples, code snippets, and troubleshooting tips.

### 📊 **Logging**
Comprehensive logging system provides real-time insights:
```bash
# Monitor main operations
tail -f logs/deep_research.log

# Track errors
tail -f logs/errors.log

# Watch workflow progress  
tail -f logs/workflow.log
```

### 🔍 **Debugging**
Detailed error tracking and performance monitoring built-in.

### 💬 **Community**
- GitHub Issues for bug reports
- GitHub Discussions for questions
- Pull requests welcome with proper documentation

---

## 🎯 Next Steps

1. **New to the system?** Start with [Configuration Guide](./CONFIGURATION.md)
2. **Ready to run?** Jump to [Usage Guide](./USAGE_GUIDE.md)
3. **Want to contribute?** Check [Contributing Guidelines](../README.md#contributing)
4. **Need help?** Review [Troubleshooting](./USAGE_GUIDE.md#troubleshooting)

**📝 Note**: All documentation is kept up-to-date with the latest system capabilities. If you find any discrepancies, please report them via GitHub Issues. 