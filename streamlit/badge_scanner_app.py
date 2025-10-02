"""
Snowflake Native Badge Scanner - Streamlit Application
Runs natively in Snowflake with Streamlit in Snowflake (SiS)
"""

import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import base64
import io
from typing import Optional

# Snowflake connector for native app
from snowflake.snowpark.context import get_active_session
from snowflake.snowpark import Session
from snowflake.snowpark.functions import col, lit, when
from snowflake.snowpark.types import VariantType

# Page configuration
st.set_page_config(
    page_title="Snowflake Badge Scanner",
    page_icon="🏷️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for native Snowflake styling
st.markdown("""
<style>
    .main {
        padding-top: 1rem;
    }
    .stAlert {
        margin-top: 1rem;
    }
    .metric-card {
        background: #f8f9fa;
        padding: 1.5rem;
        border-radius: 0.75rem;
        border: 1px solid #e3e6ea;
        margin: 0.5rem 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .scan-result {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1.5rem;
        border-radius: 0.75rem;
        margin: 1rem 0;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .success-card {
        background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
        color: white;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .error-card {
        background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
        color: white;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .info-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 1rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Snowpark session
@st.cache_resource
def get_snowpark_session():
    """Get the active Snowpark session for native app"""
    try:
        session = get_active_session()
        # Set the application schema
        session.sql("USE SCHEMA APP_SCHEMA").collect()
        return session
    except Exception as e:
        st.error(f"Failed to initialize Snowpark session: {str(e)}")
        return None

# Database operations for native Snowflake
class NativeSnowflakeDB:
    def __init__(self, session: Session):
        self.session = session
    
    def process_badge_native(self, image_filename: str, image_data: bytes, created_by: str = "streamlit_user", use_document_ai: bool = True):
        """Process badge using native Snowflake procedures with Document AI"""
        try:
            # Convert image data to base64 for storage
            image_b64 = base64.b64encode(image_data).decode('utf-8')
            
            # Call the Document AI enhanced procedure
            if use_document_ai:
                result = self.session.sql("""
                    CALL PROCESS_BADGE_DOCUMENT_AI(?, TO_BINARY(BASE64_DECODE(?)), ?, ?)
                """, params=[image_filename, image_b64, use_document_ai, created_by]).collect()
            else:
                # Fallback to original procedure
                result = self.session.sql("""
                    CALL PROCESS_BADGE_ENHANCED(?, TO_BINARY(BASE64_DECODE(?)), FALSE, ?)
                """, params=[image_filename, image_b64, created_by]).collect()
            
            if result:
                return result[0][0]  # Return the VARIANT result
            return None
        except Exception as e:
            st.error(f"Badge processing error: {str(e)}")
            return None
    
    def get_recent_scans(self, limit: int = 20):
        """Get recent badge scans"""
        try:
            df = self.session.sql(f"""
                SELECT 
                    ID,
                    SCAN_TIMESTAMP,
                    IMAGE_FILENAME,
                    PARSED_NAME,
                    PARSED_TITLE,
                    PARSED_COMPANY,
                    PARSED_EMAIL,
                    PARSED_PHONE,
                    CONFIDENCE_SCORE,
                    PROCESSING_STATUS
                FROM BADGE_SCANS 
                ORDER BY SCAN_TIMESTAMP DESC 
                LIMIT {limit}
            """).to_pandas()
            return df
        except Exception as e:
            st.error(f"Failed to fetch recent scans: {str(e)}")
            return pd.DataFrame()
    
    def get_analytics_data(self):
        """Get analytics data including Document AI metrics"""
        try:
            # Overall statistics
            stats_df = self.session.sql("""
                SELECT 
                    COUNT(*) as total_scans,
                    COUNT(DISTINCT PARSED_COMPANY) as unique_companies,
                    AVG(CONFIDENCE_SCORE) as avg_confidence,
                    COUNT(CASE WHEN QR_CODE_DATA IS NOT NULL AND QR_CODE_DATA != '[]' THEN 1 END) as scans_with_qr,
                    COUNT(CASE WHEN CONFIDENCE_SCORE >= 80 THEN 1 END) as high_confidence_scans,
                    COUNT(CASE WHEN METADATA:processing_method::STRING = 'document_ai_enhanced' THEN 1 END) as document_ai_scans
                FROM BADGE_SCANS
            """).to_pandas()
            
            # Daily scan counts with Document AI breakdown
            daily_df = self.session.sql("""
                SELECT 
                    DATE_TRUNC('day', SCAN_TIMESTAMP) as scan_date,
                    COUNT(*) as daily_count,
                    COUNT(CASE WHEN METADATA:processing_method::STRING = 'document_ai_enhanced' THEN 1 END) as document_ai_count,
                    AVG(CONFIDENCE_SCORE) as avg_confidence
                FROM BADGE_SCANS
                WHERE SCAN_TIMESTAMP >= CURRENT_DATE() - 30
                GROUP BY DATE_TRUNC('day', SCAN_TIMESTAMP)
                ORDER BY scan_date DESC
            """).to_pandas()
            
            # Company frequency
            company_df = self.session.sql("""
                SELECT 
                    PARSED_COMPANY,
                    COUNT(*) as count,
                    AVG(CONFIDENCE_SCORE) as avg_confidence
                FROM BADGE_SCANS
                WHERE PARSED_COMPANY IS NOT NULL
                GROUP BY PARSED_COMPANY
                ORDER BY count DESC
                LIMIT 10
            """).to_pandas()
            
            # Document AI performance metrics
            document_ai_df = self.session.sql("""
                SELECT * FROM DOCUMENT_AI_PERFORMANCE_METRICS
                ORDER BY processing_date DESC
                LIMIT 7
            """).to_pandas()
            
            return {
                'overall': stats_df,
                'daily': daily_df,
                'companies': company_df,
                'document_ai_performance': document_ai_df
            }
        except Exception as e:
            st.error(f"Failed to fetch analytics: {str(e)}")
            return {
                'overall': pd.DataFrame(),
                'daily': pd.DataFrame(),
                'companies': pd.DataFrame(),
                'document_ai_performance': pd.DataFrame()
            }
    
    def get_processing_logs(self, limit: int = 50):
        """Get recent processing logs"""
        try:
            df = self.session.sql(f"""
                SELECT 
                    pl.ID,
                    pl.BADGE_SCAN_ID,
                    pl.OPERATION,
                    pl.OPERATION_TIMESTAMP,
                    pl.STATUS,
                    pl.EXECUTION_TIME_MS,
                    pl.ERROR_MESSAGE,
                    bs.IMAGE_FILENAME,
                    bs.METADATA:processing_method::STRING as processing_method
                FROM PROCESSING_LOGS pl
                LEFT JOIN BADGE_SCANS bs ON pl.BADGE_SCAN_ID = bs.ID
                ORDER BY pl.OPERATION_TIMESTAMP DESC
                LIMIT {limit}
            """).to_pandas()
            return df
        except Exception as e:
            st.error(f"Failed to fetch processing logs: {str(e)}")
            return pd.DataFrame()
    
    def get_document_ai_statistics(self):
        """Get Document AI specific statistics"""
        try:
            result = self.session.sql("SELECT GET_DOCUMENT_AI_STATISTICS() as stats").collect()
            if result:
                return result[0][0]
            return {}
        except Exception as e:
            st.error(f"Failed to fetch Document AI statistics: {str(e)}")
            return {}

def format_processing_result(result_variant):
    """Format the processing result from native procedure"""
    try:
        if isinstance(result_variant, str):
            result = json.loads(result_variant)
        else:
            result = result_variant
        
        return {
            'success': result.get('success', False),
            'scan_id': result.get('scan_id'),
            'qr_codes': result.get('qr_codes', []),
            'extracted_text': result.get('extracted_text', ''),
            'structured_data': result.get('structured_data', {}),
            'contact_info': result.get('contact_info', {}),
            'confidence_score': result.get('confidence_score', 0),
            'execution_time': result.get('execution_time_ms', 0),
            'method': result.get('method', 'unknown'),
            'document_ai_used': result.get('document_ai_used', False),
            'error': result.get('error')
        }
    except Exception as e:
        return {
            'success': False,
            'error': f"Failed to parse result: {str(e)}"
        }

def display_scan_results(result):
    """Display processing results in a formatted way"""
    st.markdown("### 📊 Scan Results")
    
    if not result.get('success'):
        st.markdown(f"""
        <div class="error-card">
            <h4>❌ Processing Failed</h4>
            <p><strong>Error:</strong> {result.get('error', 'Unknown error')}</p>
        </div>
        """, unsafe_allow_html=True)
        return
    
    # Success case with processing method indicator
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Scan ID", result.get('scan_id', 'N/A'))
    
    with col2:
        confidence = result.get('confidence_score', 0)
        st.metric("Confidence Score", f"{confidence:.1f}%")
    
    with col3:
        execution_time = result.get('execution_time', 0)
        st.metric("Processing Time", f"{execution_time}ms")
    
    with col4:
        method = result.get('method', 'unknown')
        document_ai_used = result.get('document_ai_used', False)
        method_display = "🤖 Document AI" if document_ai_used else "🔧 Standard"
        st.metric("Processing Method", method_display)
    
    # QR Code and OCR results
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("#### 📱 QR Code Results")
        qr_codes = result.get('qr_codes', [])
        if qr_codes:
            st.success(f"✅ Found {len(qr_codes)} QR code(s)")
            for i, qr in enumerate(qr_codes):
                with st.expander(f"QR Code {i+1}"):
                    st.text(f"Type: {qr.get('type', 'Unknown')}")
                    st.text_area(f"Data {i+1}", qr.get('data', 'No data'), height=100)
        else:
            st.info("ℹ️ No QR codes detected")
    
    with col2:
        st.markdown("#### 📝 OCR Results")
        extracted_text = result.get('extracted_text', '')
        if extracted_text:
            st.success("✅ Text extracted successfully")
            st.text_area("Extracted Text", extracted_text, height=100)
        else:
            st.warning("⚠️ No text extracted")
    
    # Contact Information
    st.markdown("#### 👤 Contact Information")
    contact_info = result.get('contact_info', {})
    
    if any(contact_info.values()):
        # Create info grid
        st.markdown('<div class="info-grid">', unsafe_allow_html=True)
        
        info_items = [
            ("👤 Name", contact_info.get('name')),
            ("💼 Title", contact_info.get('title')),
            ("🏢 Company", contact_info.get('company')),
            ("📧 Email", contact_info.get('email')),
            ("📞 Phone", contact_info.get('phone'))
        ]
        
        cols = st.columns(3)
        for i, (label, value) in enumerate(info_items):
            with cols[i % 3]:
                if value:
                    st.markdown(f"""
                    <div class="metric-card">
                        <strong>{label}</strong><br>
                        {value}
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div class="metric-card">
                        <strong>{label}</strong><br>
                        <em>Not detected</em>
                    </div>
                    """, unsafe_allow_html=True)
        
        st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.warning("⚠️ No contact information extracted")

def main():
    """Main application function"""
    st.title("🏷️ Snowflake Native Badge Scanner")
    st.markdown("### AI-powered badge scanning with QR code detection and contact extraction")
    
    # Initialize session
    session = get_snowpark_session()
    if not session:
        st.error("❌ Unable to connect to Snowflake. Please check your configuration.")
        return
    
    db = NativeSnowflakeDB(session)
    
    # Sidebar for application info
    with st.sidebar:
        st.header("ℹ️ Application Info")
        st.info("Running natively in Snowflake")
        
        # Display connection info
        try:
            current_db = session.sql("SELECT CURRENT_DATABASE()").collect()[0][0]
            current_schema = session.sql("SELECT CURRENT_SCHEMA()").collect()[0][0]
            current_warehouse = session.sql("SELECT CURRENT_WAREHOUSE()").collect()[0][0]
            
            st.text(f"Database: {current_db}")
            st.text(f"Schema: {current_schema}")
            st.text(f"Warehouse: {current_warehouse}")
        except:
            st.warning("Could not fetch connection details")
        
        # Document AI Configuration
        st.header("🤖 Processing Options")
        use_document_ai = st.checkbox("Use Document AI", value=True, help="Enable Cortex AI Document AI for enhanced text extraction")
        if use_document_ai:
            st.info("🚀 Enhanced OCR with AI")
        else:
            st.warning("⚙️ Standard processing only")
        
        # Quick stats
        st.header("📊 Quick Stats")
        try:
            analytics = db.get_analytics_data()
            if not analytics['overall'].empty:
                stats = analytics['overall'].iloc[0]
                st.metric("Total Scans", int(stats.get('TOTAL_SCANS', 0)))
                st.metric("Unique Companies", int(stats.get('UNIQUE_COMPANIES', 0)))
                st.metric("Avg Confidence", f"{stats.get('AVG_CONFIDENCE', 0):.1f}%")
                st.metric("Document AI Scans", int(stats.get('DOCUMENT_AI_SCANS', 0)))
        except Exception as e:
            st.error(f"Failed to load stats: {str(e)}")
        
        # Document AI Stats
        if use_document_ai:
            st.header("🤖 Document AI Stats")
            try:
                doc_ai_stats = db.get_document_ai_statistics()
                if doc_ai_stats:
                    st.metric("AI Success Rate", f"{doc_ai_stats.get('document_ai_success_rate', 0):.1f}%")
                    extraction_rates = doc_ai_stats.get('extraction_rates', {})
                    st.metric("Email Extraction", f"{extraction_rates.get('emails', 0):.1f}%")
                    st.metric("Phone Extraction", f"{extraction_rates.get('phones', 0):.1f}%")
            except Exception as e:
                st.error(f"Failed to load Document AI stats: {str(e)}")
    
    # Main content tabs
    tab1, tab2, tab3, tab4 = st.tabs(["📸 Scan Badge", "📊 Recent Scans", "📈 Analytics", "🔧 System Logs"])
    
    with tab1:
        st.header("📸 Badge Scanner")
        st.markdown("Upload a badge image to extract QR codes and contact information")
        
        # File upload
        uploaded_file = st.file_uploader(
            "Choose a badge image...",
            type=['jpg', 'jpeg', 'png', 'bmp', 'tiff'],
            help="Upload an image file containing a badge to scan"
        )
        
        if uploaded_file is not None:
            # Display file info
            file_details = {
                "Filename": uploaded_file.name,
                "File size": f"{uploaded_file.size:,} bytes",
                "File type": uploaded_file.type
            }
            
            col1, col2 = st.columns([1, 1])
            
            with col1:
                st.subheader("📁 File Information")
                for key, value in file_details.items():
                    st.text(f"{key}: {value}")
                
                # Display image
                st.subheader("🖼️ Original Image")
                st.image(uploaded_file, use_column_width=True)
            
            with col2:
                st.subheader("⚡ Processing")
                
                # Process button
                if st.button("🔍 Process Badge", type="primary", use_container_width=True):
                    processing_method = "Cortex AI Document AI" if use_document_ai else "Standard OCR"
                    with st.spinner(f"Processing badge with {processing_method}..."):
                        # Read file data
                        file_data = uploaded_file.read()
                        
                        # Process with native Snowflake
                        result_variant = db.process_badge_native(
                            uploaded_file.name,
                            file_data,
                            "streamlit_native_user",
                            use_document_ai
                        )
                        
                        if result_variant:
                            # Format and display results
                            result = format_processing_result(result_variant)
                            display_scan_results(result)
                            
                            if result.get('success'):
                                st.balloons()
                                st.success(f"✅ Badge processed successfully! Scan ID: {result.get('scan_id')}")
                        else:
                            st.error("❌ Failed to process badge")
    
    with tab2:
        st.header("📊 Recent Scans")
        
        # Controls
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            limit = st.selectbox("Number of records", [10, 20, 50, 100], index=1)
        with col2:
            if st.button("🔄 Refresh", use_container_width=True):
                st.rerun()
        with col3:
            show_details = st.checkbox("Show details", value=False)
        
        try:
            recent_scans = db.get_recent_scans(limit)
            
            if not recent_scans.empty:
                # Configure column display
                column_config = {
                    "SCAN_TIMESTAMP": st.column_config.DatetimeColumn(
                        "Scan Time",
                        format="YYYY-MM-DD HH:mm:ss"
                    ),
                    "CONFIDENCE_SCORE": st.column_config.ProgressColumn(
                        "Confidence",
                        min_value=0,
                        max_value=100,
                        format="%.1f%%"
                    ),
                    "PROCESSING_STATUS": st.column_config.TextColumn(
                        "Status",
                        width="small"
                    )
                }
                
                # Display table
                st.dataframe(
                    recent_scans,
                    use_container_width=True,
                    column_config=column_config,
                    hide_index=True
                )
                
                # Show details if requested
                if show_details and len(recent_scans) > 0:
                    st.subheader("📋 Detailed View")
                    selected_id = st.selectbox(
                        "Select scan to view details:",
                        recent_scans['ID'].tolist(),
                        format_func=lambda x: f"ID {x} - {recent_scans[recent_scans['ID']==x]['IMAGE_FILENAME'].iloc[0]}"
                    )
                    
                    if selected_id:
                        scan_details = recent_scans[recent_scans['ID'] == selected_id].iloc[0]
                        
                        detail_cols = st.columns(2)
                        with detail_cols[0]:
                            st.text(f"ID: {scan_details['ID']}")
                            st.text(f"Filename: {scan_details['IMAGE_FILENAME']}")
                            st.text(f"Status: {scan_details['PROCESSING_STATUS']}")
                            st.text(f"Confidence: {scan_details['CONFIDENCE_SCORE']:.1f}%")
                        
                        with detail_cols[1]:
                            st.text(f"Name: {scan_details['PARSED_NAME'] or 'N/A'}")
                            st.text(f"Title: {scan_details['PARSED_TITLE'] or 'N/A'}")
                            st.text(f"Company: {scan_details['PARSED_COMPANY'] or 'N/A'}")
                            st.text(f"Email: {scan_details['PARSED_EMAIL'] or 'N/A'}")
                            st.text(f"Phone: {scan_details['PARSED_PHONE'] or 'N/A'}")
            else:
                st.info("📝 No scans found. Start by scanning some badges!")
                
        except Exception as e:
            st.error(f"❌ Failed to load recent scans: {str(e)}")
    
    with tab3:
        st.header("📈 Analytics Dashboard")
        
        try:
            analytics = db.get_analytics_data()
            
            if not analytics['overall'].empty:
                # Overall metrics
                stats = analytics['overall'].iloc[0]
                
                met_cols = st.columns(5)
                with met_cols[0]:
                    st.metric("Total Scans", int(stats.get('TOTAL_SCANS', 0)))
                with met_cols[1]:
                    st.metric("Unique Companies", int(stats.get('UNIQUE_COMPANIES', 0)))
                with met_cols[2]:
                    st.metric("Avg Confidence", f"{stats.get('AVG_CONFIDENCE', 0):.1f}%")
                with met_cols[3]:
                    st.metric("Scans with QR", int(stats.get('SCANS_WITH_QR', 0)))
                with met_cols[4]:
                    st.metric("High Confidence", int(stats.get('HIGH_CONFIDENCE_SCANS', 0)))
                
                # Document AI specific metrics
                st.subheader("🤖 Document AI Performance")
                doc_ai_cols = st.columns(3)
                with doc_ai_cols[0]:
                    st.metric("Document AI Scans", int(stats.get('DOCUMENT_AI_SCANS', 0)))
                with doc_ai_cols[1]:
                    doc_ai_rate = (int(stats.get('DOCUMENT_AI_SCANS', 0)) / max(1, int(stats.get('TOTAL_SCANS', 1)))) * 100
                    st.metric("AI Usage Rate", f"{doc_ai_rate:.1f}%")
                with doc_ai_cols[2]:
                    # Get Document AI specific stats
                    try:
                        doc_ai_stats = db.get_document_ai_statistics()
                        ai_confidence = doc_ai_stats.get('avg_document_ai_confidence', 0) if doc_ai_stats else 0
                        st.metric("AI Avg Confidence", f"{ai_confidence:.1f}%")
                    except:
                        st.metric("AI Avg Confidence", "N/A")
                
                # Charts
                chart_cols = st.columns(2)
                
                with chart_cols[0]:
                    st.subheader("📅 Daily Scan Activity")
                    if not analytics['daily'].empty:
                        # Create dual-axis chart for total vs Document AI scans
                        daily_chart_data = analytics['daily'].set_index('SCAN_DATE')[['DAILY_COUNT', 'DOCUMENT_AI_COUNT']]
                        st.line_chart(daily_chart_data)
                    else:
                        st.info("No daily data available")
                
                with chart_cols[1]:
                    st.subheader("🏢 Top Companies")
                    if not analytics['companies'].empty:
                        company_data = analytics['companies'].set_index('PARSED_COMPANY')['COUNT']
                        st.bar_chart(company_data)
                    else:
                        st.info("No company data available")
                
                # Document AI Performance Chart
                if not analytics['document_ai_performance'].empty:
                    st.subheader("🤖 Document AI Performance Trends")
                    doc_ai_perf = analytics['document_ai_performance'].set_index('PROCESSING_DATE')
                    
                    perf_chart_cols = st.columns(2)
                    with perf_chart_cols[0]:
                        st.line_chart(doc_ai_perf['DOCUMENT_AI_CONFIDENCE'])
                    with perf_chart_cols[1]:
                        extraction_data = doc_ai_perf[['EMAILS_EXTRACTED', 'PHONES_EXTRACTED', 'COMPANIES_EXTRACTED']]
                        st.line_chart(extraction_data)
            else:
                st.info("📊 No analytics data available yet. Start scanning badges to see insights!")
                
        except Exception as e:
            st.error(f"❌ Analytics error: {str(e)}")
    
    with tab4:
        st.header("🔧 System Logs")
        
        # Controls
        log_cols = st.columns([2, 1, 1])
        with log_cols[0]:
            log_limit = st.selectbox("Log entries", [25, 50, 100, 200], index=1)
        with log_cols[1]:
            if st.button("🔄 Refresh Logs", use_container_width=True):
                st.rerun()
        with log_cols[2]:
            show_errors_only = st.checkbox("Errors only", value=False)
        
        try:
            logs = db.get_processing_logs(log_limit)
            
            if not logs.empty:
                # Filter if needed
                if show_errors_only:
                    logs = logs[logs['STATUS'] == 'ERROR']
                
                if not logs.empty:
                    # Configure display
                    log_config = {
                        "OPERATION_TIMESTAMP": st.column_config.DatetimeColumn(
                            "Timestamp",
                            format="YYYY-MM-DD HH:mm:ss"
                        ),
                        "EXECUTION_TIME_MS": st.column_config.NumberColumn(
                            "Time (ms)",
                            format="%d ms"
                        ),
                        "STATUS": st.column_config.TextColumn(
                            "Status",
                            width="small"
                        )
                    }
                    
                    st.dataframe(
                        logs,
                        use_container_width=True,
                        column_config=log_config,
                        hide_index=True
                    )
                else:
                    st.info("No error logs found")
            else:
                st.info("No processing logs available")
                
        except Exception as e:
            st.error(f"❌ Failed to load logs: {str(e)}")

if __name__ == "__main__":
    main()
