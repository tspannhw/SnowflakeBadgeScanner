# 🏷️ Snowflake Native Badge Scanner Application

A comprehensive Snowflake Native Application that scans badges with QR codes and extracts contact information using AI and computer vision, running entirely within the Snowflake ecosystem.

## 🌟 Features

### Core Functionality
- **Native Snowflake Execution**: Runs completely within Snowflake using Streamlit in Snowflake (SiS)
- **QR Code Detection**: Advanced QR code detection and decoding
- **Document AI OCR**: Enhanced text extraction using Snowflake Cortex AI Document AI
- **AI-Powered Contact Parsing**: Uses Snowflake Cortex AI for structured data extraction
- **Hybrid Processing**: Intelligent fallback between Document AI and standard OCR
- **Batch Processing**: Handle multiple badges efficiently with AI optimization
- **Real-time Analytics**: Built-in performance monitoring and AI metrics reporting

### Native App Benefits
- **Zero External Dependencies**: Everything runs within Snowflake's secure environment
- **Automatic Scaling**: Leverages Snowflake's compute scaling
- **Built-in Security**: Uses Snowflake's security model and data governance
- **Easy Deployment**: One-click installation via Native App framework
- **Integrated Storage**: Uses Snowflake stages for image storage

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                   SNOWFLAKE NATIVE APP                         │
├─────────────────────────────────────────────────────────────────┤
│  Streamlit in Snowflake (SiS) - User Interface                 │
├─────────────────────────────────────────────────────────────────┤
│  Python UDFs & Procedures - AI-Enhanced Processing Logic      │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐    │
│  │ QR Detection│ Document AI │ Cortex AI   │ Batch Proc  │    │
│  │ Functions   │ OCR Service │ NLP Engine  │ Procedures  │    │
│  └─────────────┴─────────────┴─────────────┴─────────────┘    │
├─────────────────────────────────────────────────────────────────┤
│  Snowflake Tables & Views - Data Storage                       │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐    │
│  │ Badge Scans │ Processing  │ Batch Jobs  │ Config      │    │
│  │ Table       │ Logs Table  │ Table       │ Tables      │    │
│  └─────────────┴─────────────┴─────────────┴─────────────┘    │
├─────────────────────────────────────────────────────────────────┤
│  Snowflake Stages - File Storage                               │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │ BADGE_IMAGES_STAGE - Optimized Image Storage           │  │
│  └─────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## 📋 Prerequisites

- Snowflake account with Native App support
- `ACCOUNTADMIN` role or equivalent permissions
- Warehouse with sufficient compute resources
- Cortex AI enabled in your Snowflake account

## 🚀 Quick Start

### 1. Deploy the Native App

```bash
# Clone and navigate to the native app directory
cd native_app

# Install deployment dependencies
pip install snowflake-connector-python

# Configure connection (create config.json or set environment variables)
export SNOWFLAKE_ACCOUNT=your-account
export SNOWFLAKE_USER=your-username
export SNOWFLAKE_PASSWORD=your-password

# Deploy the application
python deploy.py --version 1.0.0
```

### 2. Access the Application

1. Navigate to Snowsight
2. Go to "Apps" section
3. Find "Badge Scanner" application
4. Launch the Streamlit interface

### 3. Start Scanning Badges

1. Upload badge images via the interface
2. Review extracted QR codes and text
3. Verify AI-parsed contact information
4. Save results to Snowflake tables

## 📁 Project Structure

```
native_app/
├── manifest.yml                 # Native app configuration
├── scripts/
│   ├── setup.sql               # Database schema and functions
│   ├── dependencies.sql        # Python environment setup
│   ├── stage_optimization.sql  # Performance optimization
│   └── register_warehouse.sql  # Warehouse registration
├── streamlit/
│   └── badge_scanner_app.py    # Streamlit interface
├── tests/
│   ├── conftest.py            # Test configuration
│   ├── test_*.py              # Test suites
│   ├── requirements.txt       # Test dependencies
│   └── run_tests.py           # Test runner
├── deploy.py                  # Deployment automation
└── README.md                  # This file
```

## 🗄️ Database Schema

### Core Tables

#### `BADGE_SCANS`
Stores all badge scan results with extracted information:
- `ID`: Unique scan identifier
- `SCAN_TIMESTAMP`: When the scan occurred
- `IMAGE_FILENAME`: Original image filename
- `QR_CODE_DATA`: Extracted QR code information
- `EXTRACTED_TEXT`: Raw OCR text
- `PARSED_NAME/TITLE/COMPANY/EMAIL/PHONE`: AI-extracted contact fields
- `CONFIDENCE_SCORE`: Overall processing confidence
- `METADATA`: Additional processing details

#### `PROCESSING_LOGS`
Tracks all processing operations and performance:
- `OPERATION`: Type of processing operation
- `STATUS`: Success/failure status
- `EXECUTION_TIME_MS`: Processing performance metrics
- `ERROR_MESSAGE`: Error details for debugging

#### `BATCH_JOBS`
Manages bulk processing operations:
- `JOB_NAME`: Batch processing job identifier
- `TOTAL_IMAGES/PROCESSED_IMAGES/FAILED_IMAGES`: Progress tracking
- `START_TIME/END_TIME`: Job duration metrics

### Key Functions & Procedures

#### AI-Enhanced Image Processing
- `PROCESS_BADGE_DOCUMENT_AI()`: Main Document AI processing procedure
- `PROCESS_WITH_DOCUMENT_AI()`: Cortex AI Document AI text extraction
- `EXTRACT_TEXT_DOCUMENT_AI()`: Enhanced OCR with AI preprocessing
- `PARSE_DOCUMENT_AI_RESPONSE()`: Intelligent AI response parsing
- `DETECT_QR_SIMPLE()`: QR code detection
- `PARSE_CONTACT_INFO()`: Cortex AI contact parsing

#### Document AI Batch Operations
- `PROCESS_BADGE_BATCH_DOCUMENT_AI()`: AI-enhanced bulk processing
- `OPTIMIZE_STAGE_STORAGE()`: Storage optimization
- `MANAGE_FILE_LIFECYCLE()`: Automated cleanup

#### Analytics & AI Monitoring
- `GET_DOCUMENT_AI_STATISTICS()`: Document AI performance metrics
- `GET_STAGE_STATISTICS()`: General performance metrics
- `GET_DASHBOARD_DATA()`: Comprehensive dashboard data
- `DOCUMENT_AI_PERFORMANCE_METRICS` (View): AI processing trends

## 🔧 Configuration

### External Services Integration

The app supports integration with external OCR and QR detection services:

```sql
-- Configure external services
INSERT INTO EXTERNAL_SERVICE_CONFIG VALUES 
('OCR_SERVICE', 'https://api.your-ocr-service.com', 'your-api-key', TRUE, {...});
```

### Performance Optimization

Built-in optimization features:
- **Automated Cleanup**: Removes old processed images
- **Stage Optimization**: Compresses and archives files
- **Batch Processing**: Handles multiple images efficiently
- **Performance Monitoring**: Tracks processing metrics

### Automated Tasks

The app includes automated maintenance tasks:
- **Daily Stage Optimization**: Runs at 3 AM daily
- **Weekly Cleanup**: Runs on Sundays at 2 AM
- **Performance Monitoring**: Continuous metrics collection

## 🧪 Testing

### Run the Test Suite

```bash
# Navigate to tests directory
cd tests

# Install test dependencies
pip install -r requirements.txt

# Run all tests
python run_tests.py --all

# Run specific test categories
python run_tests.py --unit --coverage
python run_tests.py --integration
python run_tests.py --performance
```

### Test Categories

- **Unit Tests**: Individual function testing
- **Integration Tests**: Component interaction testing
- **Performance Tests**: Load and stress testing
- **Database Tests**: SQL function validation

## 📊 Analytics & Monitoring

### Built-in Dashboards

The app provides comprehensive analytics with AI insights:

1. **Processing Overview**
   - Total scans processed
   - Document AI vs Standard processing breakdown
   - Success rates and confidence score distributions

2. **Document AI Performance**
   - AI processing success rates
   - Enhanced extraction accuracy metrics
   - Processing time comparisons (AI vs Standard)

3. **Data Quality & Extraction Rates**
   - Contact information extraction rates by method
   - Email, phone, company extraction success rates
   - QR code detection performance
   - Document AI confidence trends

### Custom Queries

Access raw data for custom analysis:

```sql
-- Document AI performance trends
SELECT * FROM DOCUMENT_AI_PERFORMANCE_METRICS;

-- Processing performance by hour
SELECT * FROM STAGE_PERFORMANCE_METRICS;

-- Storage utilization overview
SELECT * FROM STAGE_UTILIZATION;

-- Document AI statistics
SELECT GET_DOCUMENT_AI_STATISTICS();

-- AI vs Standard processing comparison
SELECT 
    METADATA:processing_method::STRING as method,
    COUNT(*) as scans,
    AVG(CONFIDENCE_SCORE) as avg_confidence,
    AVG(METADATA:execution_time_ms::NUMBER) as avg_time_ms
FROM BADGE_SCANS 
GROUP BY METADATA:processing_method::STRING;
```

## 🔒 Security & Governance

### Data Protection
- All processing occurs within Snowflake's secure environment
- No data leaves your Snowflake account
- Built-in access controls and role-based permissions
- Audit logging for all operations

### Role-Based Access
- `badge_scanner_admin`: Full administrative access
- `badge_scanner_user`: Standard user operations
- Configurable permissions per organizational needs

## 🚀 Deployment Options

### Development Deployment
```bash
# Deploy for testing
python deploy.py --version dev-1.0.0 --instance-name BADGE_SCANNER_DEV
```

### Production Deployment
```bash
# Create production package
python deploy.py --package-only --version 1.0.0

# Deploy to production
python deploy.py --version 1.0.0 --no-test --instance-name BADGE_SCANNER_PROD
```

### Cleanup Deployment
```bash
# Remove deployment
python deploy.py --cleanup --instance-name BADGE_SCANNER_DEV
```

## 🛠️ Troubleshooting

### Common Issues

**Deployment Failures:**
- Verify Snowflake connection parameters
- Ensure account has Native App permissions
- Check warehouse availability

**Processing Errors:**
- Monitor `PROCESSING_LOGS` table for error details
- Verify image format compatibility
- Check Cortex AI service availability

**Performance Issues:**
- Run stage optimization: `CALL OPTIMIZE_STAGE_STORAGE()`
- Monitor processing metrics in dashboard
- Scale warehouse compute resources

### Monitoring Commands

```sql
-- Check application health
SELECT GET_STAGE_STATISTICS();

-- View recent errors
SELECT * FROM PROCESSING_LOGS WHERE STATUS = 'ERROR' ORDER BY OPERATION_TIMESTAMP DESC LIMIT 10;

-- Performance metrics
SELECT * FROM STAGE_PERFORMANCE_METRICS ORDER BY processing_hour DESC LIMIT 24;
```

## 📝 Maintenance

### Regular Tasks
- **Weekly**: Review processing logs and error rates
- **Monthly**: Run manual stage optimization if needed
- **Quarterly**: Review and update external service configurations

### Updates and Upgrades
- Use deployment script with new version numbers
- Test in development environment first
- Monitor performance after upgrades

## 🤝 Support

### Resources
- **Documentation**: Native app manifest and SQL comments
- **Testing**: Comprehensive test suite with coverage reports
- **Monitoring**: Built-in analytics and performance tracking
- **Debugging**: Detailed logging and error reporting

### Best Practices
- Process badges in batches for better performance
- Monitor confidence scores and tune thresholds
- Regular cleanup of old processed images
- Use external services for enhanced accuracy when needed

---

**Happy Badge Scanning in Snowflake! 🏷️❄️**
