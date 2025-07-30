# Deep Research System - Overview

## 🎯 Purpose
The Deep Research System is an automated AI-powered research platform designed to generate comprehensive Elite Sales Strategy reports for high-value customers (400K+ bookings) across all business segments.

## 🏗️ Architecture

### Core Components

1. **Research Workflow Engine** (`scripts/research_workflow.py`)
   - Orchestrates the entire research process
   - Manages CSAV-based deduplication
   - Handles batch processing and error recovery

2. **Research Agent** (`src/deep_research/agents/research_agent.py`)
   - Executes deep research using LangGraph and open_deep_research
   - Integrates with Tavily API for current web search
   - Generates comprehensive Elite Sales Strategy reports

3. **URL Finder** (`src/deep_research/agents/url_finder.py`)
   - Discovers company websites using AI search
   - Validates and stores URLs for research

4. **Output Generators** (`src/deep_research/outputs/`)
   - Creates reports in multiple formats (Markdown, JSON, Word)
   - Handles GCS upload and local storage

## 🔄 System Flow

```mermaid
graph TD
    A[Load 400K+ Customer Data] --> B[Group by CSAV Parent Companies]
    B --> C[Find Missing URLs]
    C --> D[CSAV-Based Research Processing]
    D --> E[Research Parent Company Once]
    E --> F[Generate Elite Sales Strategy Report]
    F --> G[Distribute Report to All Child SAVMs]
    G --> H[Save to Multiple Formats]
    H --> I[Upload to GCS & Local Storage]
```

## 🎯 Key Features

### CSAV Parent-Child Deduplication
- **Efficiency**: Research each parent company once, distribute to all subsidiaries
- **Scale**: Reduces 23,519 individual research tasks to 11,909 parent companies
- **Accuracy**: Ensures consistent information across related entities

### Current Data Focus (2024-2025)
- **Primary Search**: 365 days back (July 2024 - present)
- **Fallback Search**: 450 days back (April 2024 - present)
- **Relevance**: Only current market intelligence and business developments

### Elite Sales Strategy Focus
- **IT Challenges**: Technology modernization needs, infrastructure gaps
- **Business Context**: Market position, financial health, strategic direction
- **External Challenges**: Competitive pressures, regulatory changes, economic factors
- **Internal Pain Points**: Operational inefficiencies, technology debt, security vulnerabilities
- **Desired Outcomes**: Digital transformation goals, cloud strategy, cybersecurity improvements

### Multi-Segment Coverage
- **Commercial**: 6,559 unique parent companies
- **Public Sector**: 2,878 unique parent companies
- **Enterprise**: 1,676 unique parent companies
- **Service Provider**: 604 unique parent companies
- **SMB**: 188 unique parent companies

## 📊 Performance Metrics

### Efficiency Gains
- **2.0x reduction** through CSAV deduplication
- **794 hours** estimated total processing time
- **~4 minutes** per comprehensive research report
- **19K+ characters** average report length

### Quality Improvements
- **400K+ booking threshold** ensures high-value prospects only
- **3,290K average booking** value across all customers
- **Current data only** for maximum relevance
- **Comprehensive coverage** across all business segments

## 🛠️ Technology Stack

### AI/ML Components
- **LangGraph**: Orchestrates multi-agent research workflows
- **open_deep_research**: Advanced research agent framework
- **Azure OpenAI**: GPT-4 for analysis and report generation
- **Tavily API**: Real-time web search and content extraction

### Data Processing
- **Pandas**: Data manipulation and CSV processing
- **Asyncio**: Concurrent processing for efficiency
- **JSON/CSV**: Structured data storage and exchange

### Cloud Integration
- **Google Cloud Storage**: Report archival and distribution
- **Azure OpenAI**: LLM services for research and analysis

## 🔒 Security & Compliance
- Environment variable-based configuration
- Secure API key management
- Data sanitization and validation
- Audit logging and progress tracking

## 📈 Scalability
- Batch processing with configurable sizes
- Automatic retry mechanisms
- Resume capability for interrupted processing
- Parallel URL discovery and research execution

---

*Last Updated: July 21, 2025*
*System Version: 2.0 (CSAV-Optimized)* 