"""
Test suite for Document AI integration
"""
import pytest
import pandas as pd
import json
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add the streamlit directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'streamlit'))

# Test utilities
from conftest import assert_valid_processing_result, SAMPLE_CONTACT_INFO

class TestDocumentAIIntegration:
    """Test cases for Document AI enhanced processing"""
    
    def test_document_ai_processing_success(self, mock_snowpark_session, test_image_bytes):
        """Test successful Document AI processing"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock Document AI enhanced response
        def mock_sql_document_ai(query, params=None):
            result_mock = Mock()
            
            if "PROCESS_BADGE_DOCUMENT_AI" in query:
                result_mock.collect.return_value = [[json.dumps({
                    'success': True,
                    'scan_id': 456,
                    'method': 'document_ai',
                    'qr_codes': [{'data': 'test qr data', 'type': 'QRCODE'}],
                    'extracted_text': 'John Doe\nSenior Engineer\nTech Corp\njohn@techcorp.com\n555-123-4567',
                    'structured_data': {
                        'structured': {
                            'name': 'John Doe',
                            'title': 'Senior Engineer',
                            'company': 'Tech Corp',
                            'email': 'john@techcorp.com',
                            'phone': '555-123-4567'
                        },
                        'confidence': 92.5
                    },
                    'contact_info': {
                        'name': 'John Doe',
                        'title': 'Senior Engineer',
                        'company': 'Tech Corp',
                        'email': 'john@techcorp.com',
                        'phone': '555-123-4567'
                    },
                    'confidence_score': 92.5,
                    'execution_time_ms': 1800,
                    'document_ai_used': True
                })]]
            else:
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_document_ai
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            test_image_bytes,
            "test_user",
            use_document_ai=True
        )
        
        # Verify the result
        assert result is not None
        
        # Verify SQL was called with Document AI procedure
        mock_snowpark_session.sql.assert_called()
        call_args = mock_snowpark_session.sql.call_args
        assert "PROCESS_BADGE_DOCUMENT_AI" in call_args[0][0]
    
    def test_document_ai_fallback_to_standard(self, mock_snowpark_session, test_image_bytes):
        """Test fallback to standard processing when Document AI is disabled"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock standard processing response
        def mock_sql_standard(query, params=None):
            result_mock = Mock()
            
            if "PROCESS_BADGE_ENHANCED" in query:
                result_mock.collect.return_value = [[json.dumps({
                    'success': True,
                    'scan_id': 789,
                    'method': 'standard',
                    'qr_codes': [],
                    'extracted_text': 'Basic extracted text',
                    'contact_info': {
                        'name': 'Basic Name',
                        'title': None,
                        'company': None,
                        'email': None,
                        'phone': None
                    },
                    'confidence_score': 65.0,
                    'execution_time_ms': 1200,
                    'document_ai_used': False
                })]]
            else:
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_standard
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            test_image_bytes,
            "test_user",
            use_document_ai=False
        )
        
        # Verify the result
        assert result is not None
        
        # Verify SQL was called with standard procedure
        mock_snowpark_session.sql.assert_called()
        call_args = mock_snowpark_session.sql.call_args
        assert "PROCESS_BADGE_ENHANCED" in call_args[0][0]
    
    def test_document_ai_statistics_retrieval(self, mock_snowpark_session):
        """Test Document AI statistics functionality"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock Document AI statistics response
        def mock_sql_stats(query, params=None):
            result_mock = Mock()
            
            if "GET_DOCUMENT_AI_STATISTICS" in query:
                result_mock.collect.return_value = [[{
                    'total_document_ai_scans': 150,
                    'document_ai_success_rate': 94.5,
                    'avg_document_ai_confidence': 87.3,
                    'extraction_rates': {
                        'emails': 89.2,
                        'phones': 76.8,
                        'companies': 91.4
                    },
                    'performance_metrics': {
                        'avg_processing_time_ms': 2200,
                        'total_processing_time_hours': 5.5
                    }
                }]]
            else:
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_stats
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_document_ai_statistics()
        
        # Verify the result structure
        assert isinstance(result, dict)
        assert 'total_document_ai_scans' in result
        assert 'document_ai_success_rate' in result
        assert 'extraction_rates' in result
        assert 'performance_metrics' in result
        
        # Verify values
        assert result['total_document_ai_scans'] == 150
        assert result['document_ai_success_rate'] == 94.5
        assert result['extraction_rates']['emails'] == 89.2
    
    def test_document_ai_analytics_data(self, mock_snowpark_session):
        """Test analytics data with Document AI metrics"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock analytics with Document AI data
        def mock_sql_analytics(query, params=None):
            result_mock = Mock()
            
            if "document_ai_enhanced" in query and "BADGE_SCANS" in query:
                # Overall stats
                result_mock.to_pandas.return_value = pd.DataFrame({
                    'TOTAL_SCANS': [200],
                    'UNIQUE_COMPANIES': [45],
                    'AVG_CONFIDENCE': [85.7],
                    'SCANS_WITH_QR': [120],
                    'HIGH_CONFIDENCE_SCANS': [160],
                    'DOCUMENT_AI_SCANS': [150]
                })
            elif "DATE_TRUNC" in query and "document_ai_count" in query:
                # Daily stats with Document AI breakdown
                result_mock.to_pandas.return_value = pd.DataFrame({
                    'SCAN_DATE': pd.date_range('2024-01-01', periods=7),
                    'DAILY_COUNT': [10, 15, 12, 8, 20, 18, 14],
                    'DOCUMENT_AI_COUNT': [8, 12, 10, 6, 16, 15, 11],
                    'AVG_CONFIDENCE': [85.2, 88.1, 82.5, 79.3, 90.2, 87.8, 84.6]
                })
            elif "DOCUMENT_AI_PERFORMANCE_METRICS" in query:
                # Document AI performance data
                result_mock.to_pandas.return_value = pd.DataFrame({
                    'PROCESSING_DATE': pd.date_range('2024-01-01', periods=7),
                    'TOTAL_SCANS': [10, 15, 12, 8, 20, 18, 14],
                    'DOCUMENT_AI_SCANS': [8, 12, 10, 6, 16, 15, 11],
                    'DOCUMENT_AI_CONFIDENCE': [88.5, 92.1, 85.2, 83.7, 94.3, 89.8, 87.2],
                    'EMAILS_EXTRACTED': [7, 10, 8, 5, 14, 13, 9],
                    'PHONES_EXTRACTED': [6, 9, 7, 4, 12, 11, 8],
                    'COMPANIES_EXTRACTED': [8, 11, 9, 6, 15, 14, 10]
                })
            else:
                result_mock.to_pandas.return_value = pd.DataFrame()
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_analytics
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_analytics_data()
        
        # Verify the result structure
        assert isinstance(result, dict)
        assert 'overall' in result
        assert 'daily' in result
        assert 'document_ai_performance' in result
        
        # Verify Document AI specific data
        overall = result['overall']
        if not overall.empty:
            assert 'DOCUMENT_AI_SCANS' in overall.columns
            assert overall['DOCUMENT_AI_SCANS'].iloc[0] == 150
        
        daily = result['daily']
        if not daily.empty:
            assert 'DOCUMENT_AI_COUNT' in daily.columns
            assert daily['DOCUMENT_AI_COUNT'].sum() > 0

class TestDocumentAIResultFormatting:
    """Test cases for Document AI result formatting"""
    
    def test_format_document_ai_result_success(self):
        """Test formatting successful Document AI result"""
        from badge_scanner_app import format_processing_result
        
        document_ai_result = {
            'success': True,
            'scan_id': 123,
            'method': 'document_ai',
            'qr_codes': [{'data': 'test qr', 'type': 'QRCODE'}],
            'extracted_text': 'John Doe\nSenior Engineer\nTech Corp',
            'structured_data': {
                'structured': {
                    'name': 'John Doe',
                    'title': 'Senior Engineer',
                    'company': 'Tech Corp',
                    'email': 'john@techcorp.com',
                    'phone': '555-123-4567'
                },
                'confidence': 90.5
            },
            'contact_info': {
                'name': 'John Doe',
                'title': 'Senior Engineer',
                'company': 'Tech Corp',
                'email': 'john@techcorp.com',
                'phone': '555-123-4567'
            },
            'confidence_score': 90.5,
            'execution_time_ms': 2200,
            'document_ai_used': True
        }
        
        result = format_processing_result(document_ai_result)
        
        assert_valid_processing_result(result)
        assert result['success'] is True
        assert result['method'] == 'document_ai'
        assert result['document_ai_used'] is True
        assert result['structured_data'] is not None
        assert result['confidence_score'] == 90.5
    
    def test_format_document_ai_result_with_json_string(self):
        """Test formatting Document AI result from JSON string"""
        from badge_scanner_app import format_processing_result
        
        document_ai_result_json = json.dumps({
            'success': True,
            'scan_id': 456,
            'method': 'document_ai',
            'extracted_text': 'AI extracted text',
            'structured_data': {
                'structured': {
                    'name': 'AI User',
                    'email': 'ai@example.com'
                }
            },
            'document_ai_used': True,
            'confidence_score': 88.2
        })
        
        result = format_processing_result(document_ai_result_json)
        
        assert_valid_processing_result(result)
        assert result['success'] is True
        assert result['method'] == 'document_ai'
        assert result['document_ai_used'] is True
    
    def test_format_document_ai_result_failure(self):
        """Test formatting failed Document AI result"""
        from badge_scanner_app import format_processing_result
        
        failed_result = {
            'success': False,
            'error': 'Document AI processing failed',
            'method': 'document_ai',
            'document_ai_used': True
        }
        
        result = format_processing_result(failed_result)
        
        assert result['success'] is False
        assert 'error' in result
        assert result['method'] == 'document_ai'
        assert result['document_ai_used'] is True

class TestDocumentAIPerformanceMetrics:
    """Test cases for Document AI performance tracking"""
    
    def test_document_ai_performance_view(self, mock_snowpark_session):
        """Test Document AI performance metrics view"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock performance metrics query
        def mock_sql_performance(query, params=None):
            result_mock = Mock()
            
            if "DOCUMENT_AI_PERFORMANCE_METRICS" in query:
                result_mock.to_pandas.return_value = pd.DataFrame({
                    'PROCESSING_DATE': pd.date_range('2024-01-01', periods=5),
                    'TOTAL_SCANS': [20, 25, 18, 30, 22],
                    'DOCUMENT_AI_SCANS': [18, 23, 16, 28, 20],
                    'AVG_CONFIDENCE': [87.5, 89.2, 85.1, 91.3, 88.7],
                    'AVG_DOCUMENT_AI_CONFIDENCE': [89.1, 91.5, 87.3, 93.2, 90.1],
                    'AVG_PROCESSING_TIME_MS': [2100, 1950, 2200, 1800, 2050],
                    'EMAILS_EXTRACTED': [16, 20, 14, 25, 18],
                    'PHONES_EXTRACTED': [14, 18, 12, 22, 16],
                    'COMPANIES_EXTRACTED': [17, 21, 15, 26, 19]
                })
            else:
                result_mock.to_pandas.return_value = pd.DataFrame()
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_performance
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # This would be called by the analytics function
        analytics = db.get_analytics_data()
        
        if 'document_ai_performance' in analytics:
            perf_data = analytics['document_ai_performance']
            
            # Verify performance metrics structure
            if not perf_data.empty:
                assert 'DOCUMENT_AI_SCANS' in perf_data.columns
                assert 'AVG_DOCUMENT_AI_CONFIDENCE' in perf_data.columns
                assert 'EMAILS_EXTRACTED' in perf_data.columns
                assert 'PHONES_EXTRACTED' in perf_data.columns
                assert 'COMPANIES_EXTRACTED' in perf_data.columns
    
    def test_document_ai_extraction_rates(self, mock_snowpark_session):
        """Test Document AI extraction rate calculations"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock extraction rate statistics
        def mock_sql_extraction(query, params=None):
            result_mock = Mock()
            
            if "GET_DOCUMENT_AI_STATISTICS" in query:
                result_mock.collect.return_value = [[{
                    'total_document_ai_scans': 100,
                    'extraction_rates': {
                        'emails': 85.0,
                        'phones': 72.0,
                        'companies': 90.0
                    }
                }]]
            else:
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_extraction
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        stats = db.get_document_ai_statistics()
        
        # Verify extraction rates
        assert 'extraction_rates' in stats
        extraction_rates = stats['extraction_rates']
        
        assert extraction_rates['emails'] == 85.0
        assert extraction_rates['phones'] == 72.0
        assert extraction_rates['companies'] == 90.0
        
        # Verify all rates are percentages (0-100)
        for rate in extraction_rates.values():
            assert 0 <= rate <= 100

class TestDocumentAIErrorHandling:
    """Test cases for Document AI error handling"""
    
    def test_document_ai_processing_failure(self, mock_snowpark_session, test_image_bytes):
        """Test handling of Document AI processing failures"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock Document AI failure
        def mock_sql_failure(query, params=None):
            if "PROCESS_BADGE_DOCUMENT_AI" in query:
                raise Exception("Document AI service unavailable")
            
            result_mock = Mock()
            result_mock.collect.return_value = []
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_failure
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            test_image_bytes,
            "test_user",
            use_document_ai=True
        )
        
        # Should handle failure gracefully
        assert result is None
    
    def test_document_ai_statistics_failure(self, mock_snowpark_session):
        """Test handling of Document AI statistics retrieval failures"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock statistics failure
        def mock_sql_stats_failure(query, params=None):
            if "GET_DOCUMENT_AI_STATISTICS" in query:
                raise Exception("Statistics query failed")
            
            result_mock = Mock()
            result_mock.collect.return_value = []
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_stats_failure
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_document_ai_statistics()
        
        # Should return empty dict on failure
        assert isinstance(result, dict)
        assert len(result) == 0

class TestDocumentAIConfigurationOptions:
    """Test cases for Document AI configuration and options"""
    
    def test_document_ai_enabled_configuration(self, mock_snowpark_session, test_image_bytes):
        """Test Document AI enabled configuration"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock Document AI enabled response
        def mock_sql_enabled(query, params=None):
            result_mock = Mock()
            
            if "PROCESS_BADGE_DOCUMENT_AI" in query:
                # Check the parameters - should include use_document_ai=True
                assert params[2] is True  # use_document_ai parameter
                
                result_mock.collect.return_value = [[json.dumps({
                    'success': True,
                    'document_ai_used': True,
                    'method': 'document_ai'
                })]]
            else:
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_enabled
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            test_image_bytes,
            "test_user",
            use_document_ai=True
        )
        
        assert result is not None
    
    def test_document_ai_disabled_configuration(self, mock_snowpark_session, test_image_bytes):
        """Test Document AI disabled configuration"""
        from badge_scanner_app import NativeSnowflakeDB
        
        # Mock Document AI disabled response
        def mock_sql_disabled(query, params=None):
            result_mock = Mock()
            
            if "PROCESS_BADGE_ENHANCED" in query:
                # Should use the enhanced procedure with external_services=FALSE
                result_mock.collect.return_value = [[json.dumps({
                    'success': True,
                    'document_ai_used': False,
                    'method': 'standard'
                })]]
            else:
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_disabled
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            test_image_bytes,
            "test_user",
            use_document_ai=False
        )
        
        assert result is not None

if __name__ == "__main__":
    # Run tests if script is executed directly
    pytest.main([__file__, "-v"])
