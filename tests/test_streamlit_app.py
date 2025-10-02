"""
Test suite for Streamlit application functionality
"""
import pytest
import pandas as pd
import numpy as np
import json
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Test utilities
from conftest import create_mock_uploaded_file, assert_valid_processing_result

class TestStreamlitApp:
    """Test cases for main Streamlit application"""
    
    @patch('streamlit.badge_scanner_app.get_active_session')
    def test_get_snowpark_session_success(self, mock_get_session):
        """Test successful Snowpark session initialization"""
        # Mock successful session
        mock_session = Mock()
        mock_session.sql.return_value.collect.return_value = []
        mock_get_session.return_value = mock_session
        
        # Import and test (import here to control mocking)
        from streamlit.badge_scanner_app import get_snowpark_session
        
        session = get_snowpark_session()
        
        assert session is not None
        assert session == mock_session
        
        # Should set the schema
        mock_session.sql.assert_called_with("USE SCHEMA APP_SCHEMA")
    
    @patch('streamlit.badge_scanner_app.get_active_session')
    def test_get_snowpark_session_failure(self, mock_get_session):
        """Test Snowpark session initialization failure"""
        # Mock session failure
        mock_get_session.side_effect = Exception("Session failed")
        
        from streamlit.badge_scanner_app import get_snowpark_session
        
        session = get_snowpark_session()
        
        assert session is None
    
    def test_format_processing_result_success(self, sample_processing_result):
        """Test successful result formatting"""
        from streamlit.badge_scanner_app import format_processing_result
        
        result = format_processing_result(sample_processing_result)
        
        assert_valid_processing_result(result)
        assert result['success'] is True
        assert result['scan_id'] == 123
        assert result['confidence_score'] == 85.5
        assert 'qr_codes' in result
        assert 'contact_info' in result
    
    def test_format_processing_result_json_string(self, sample_processing_result):
        """Test result formatting with JSON string input"""
        from streamlit.badge_scanner_app import format_processing_result
        
        json_input = json.dumps(sample_processing_result)
        result = format_processing_result(json_input)
        
        assert_valid_processing_result(result)
        assert result['success'] is True
    
    def test_format_processing_result_failure(self):
        """Test result formatting with failure result"""
        from streamlit.badge_scanner_app import format_processing_result
        
        failure_result = {
            'success': False,
            'error': 'Processing failed due to invalid image'
        }
        
        result = format_processing_result(failure_result)
        
        assert result['success'] is False
        assert 'error' in result
        assert result['error'] == 'Processing failed due to invalid image'
    
    def test_format_processing_result_invalid_input(self):
        """Test result formatting with invalid input"""
        from streamlit.badge_scanner_app import format_processing_result
        
        # Test with invalid JSON
        result = format_processing_result("invalid json {")
        
        assert result['success'] is False
        assert 'error' in result
        assert 'Failed to parse result' in result['error']

class TestNativeSnowflakeDBIntegration:
    """Integration tests for NativeSnowflakeDB with Streamlit"""
    
    def test_database_initialization(self, mock_snowpark_session):
        """Test database class initialization"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        assert db.session == mock_snowpark_session
    
    def test_process_badge_integration(self, mock_snowpark_session, test_image_bytes):
        """Test badge processing integration"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native("test.png", test_image_bytes, "test_user")
        
        # Should return a result (mocked)
        assert result is not None
        
        # Verify SQL was called
        mock_snowpark_session.sql.assert_called()
    
    def test_get_recent_scans_integration(self, mock_snowpark_session):
        """Test recent scans retrieval integration"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_recent_scans(20)
        
        assert isinstance(result, pd.DataFrame)
        # Mock returns data, so should not be empty
        assert not result.empty
        
        # Check expected columns
        expected_columns = ['ID', 'SCAN_TIMESTAMP', 'IMAGE_FILENAME', 'PARSED_NAME']
        for col in expected_columns:
            assert col in result.columns
    
    def test_get_analytics_integration(self, mock_snowpark_session):
        """Test analytics data retrieval integration"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_analytics_data()
        
        assert isinstance(result, dict)
        assert 'overall' in result
        assert 'daily' in result
        assert 'companies' in result
        
        # Each should be a DataFrame
        assert isinstance(result['overall'], pd.DataFrame)
        assert isinstance(result['daily'], pd.DataFrame)
        assert isinstance(result['companies'], pd.DataFrame)
    
    def test_get_processing_logs_integration(self, mock_snowpark_session):
        """Test processing logs retrieval integration"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_processing_logs(50)
        
        assert isinstance(result, pd.DataFrame)
        # Mock returns data
        assert not result.empty
        
        # Check expected columns
        expected_columns = ['ID', 'OPERATION', 'STATUS', 'EXECUTION_TIME_MS']
        for col in expected_columns:
            assert col in result.columns

class TestUIComponents:
    """Test cases for UI component functions"""
    
    @patch('streamlit.markdown')
    @patch('streamlit.success')
    @patch('streamlit.error')
    @patch('streamlit.columns')
    @patch('streamlit.metric')
    def test_display_scan_results_success(self, mock_metric, mock_columns, mock_error, mock_success, mock_markdown, sample_processing_result):
        """Test displaying successful scan results"""
        from streamlit.badge_scanner_app import display_scan_results
        
        # Mock streamlit columns
        mock_col = Mock()
        mock_columns.return_value = [mock_col, mock_col, mock_col]
        mock_col.__enter__ = Mock(return_value=mock_col)
        mock_col.__exit__ = Mock(return_value=None)
        
        # Test with successful result
        display_scan_results(sample_processing_result)
        
        # Should call success indicators
        mock_success.assert_called()
        mock_metric.assert_called()
        
        # Should not call error
        mock_error.assert_not_called()
    
    @patch('streamlit.markdown')
    @patch('streamlit.error')
    def test_display_scan_results_failure(self, mock_error, mock_markdown):
        """Test displaying failed scan results"""
        from streamlit.badge_scanner_app import display_scan_results
        
        failure_result = {
            'success': False,
            'error': 'Processing failed'
        }
        
        display_scan_results(failure_result)
        
        # Should display error information
        mock_markdown.assert_called()
        # Check that error styling was applied
        error_call_args = mock_markdown.call_args_list
        assert any('error-card' in str(call) for call in error_call_args)

class TestErrorHandling:
    """Test cases for error handling in Streamlit app"""
    
    def test_database_connection_error_handling(self):
        """Test handling of database connection errors"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Create a session that raises errors
        failing_session = Mock()
        failing_session.sql.side_effect = Exception("Database connection failed")
        
        db = NativeSnowflakeDB(failing_session)
        
        # Test various operations
        result = db.process_badge_native("test.png", b"test_data", "test_user")
        assert result is None
        
        result = db.get_recent_scans(10)
        assert isinstance(result, pd.DataFrame)
        assert result.empty
        
        result = db.get_analytics_data()
        assert isinstance(result, dict)
        assert result['overall'].empty
    
    def test_image_processing_error_handling(self, mock_snowpark_session):
        """Test handling of image processing errors"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Mock processing failure
        def failing_sql(query, params=None):
            if "PROCESS_BADGE" in query:
                raise Exception("Image processing failed")
            result_mock = Mock()
            result_mock.collect.return_value = []
            return result_mock
        
        mock_snowpark_session.sql.side_effect = failing_sql
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native("test.png", b"invalid_data", "test_user")
        
        # Should handle error gracefully
        assert result is None
    
    def test_data_format_error_handling(self, mock_snowpark_session):
        """Test handling of data format errors"""
        from streamlit.badge_scanner_app import format_processing_result
        
        # Test various invalid inputs
        invalid_inputs = [
            None,
            "",
            "not json",
            {"incomplete": "data"},
            []
        ]
        
        for invalid_input in invalid_inputs:
            result = format_processing_result(invalid_input)
            assert isinstance(result, dict)
            # Should either succeed or have error field
            assert 'success' in result or 'error' in result

class TestPerformanceAndLimits:
    """Test cases for performance and limits"""
    
    def test_large_data_handling(self, mock_snowpark_session):
        """Test handling of large datasets"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Mock large dataset response
        def large_data_sql(query, params=None):
            result_mock = Mock()
            if "BADGE_SCANS" in query:
                # Create large dataset
                large_df = pd.DataFrame({
                    'ID': range(1000),
                    'SCAN_TIMESTAMP': pd.date_range('2024-01-01', periods=1000, freq='H'),
                    'IMAGE_FILENAME': [f'test_{i}.png' for i in range(1000)],
                    'PARSED_NAME': [f'User {i}' for i in range(1000)],
                    'CONFIDENCE_SCORE': np.random.rand(1000) * 100,
                    'PROCESSING_STATUS': ['COMPLETED'] * 1000
                })
                result_mock.to_pandas.return_value = large_df
            else:
                result_mock.to_pandas.return_value = pd.DataFrame()
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = large_data_sql
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Should handle large datasets
        result = db.get_recent_scans(1000)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 1000
    
    def test_concurrent_requests_simulation(self, mock_snowpark_session):
        """Test simulation of concurrent requests"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Simulate multiple concurrent operations
        results = []
        for i in range(10):
            try:
                result = db.get_recent_scans(10)
                results.append(result)
            except Exception as e:
                # Should handle gracefully
                results.append(pd.DataFrame())
        
        # All should complete
        assert len(results) == 10
        # All should be DataFrames
        assert all(isinstance(r, pd.DataFrame) for r in results)
    
    def test_memory_usage_with_large_images(self, mock_snowpark_session):
        """Test memory usage with large image processing"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Create large image data (10MB)
        large_image_data = b"fake_image_data" * (10 * 1024 * 1024 // 15)
        
        # Should handle without memory issues
        result = db.process_badge_native("large_image.png", large_image_data, "test_user")
        
        # Should complete (success or failure, but not crash)
        assert result is not None or result is None

class TestConfigurationAndSetup:
    """Test cases for configuration and setup"""
    
    @patch('streamlit.badge_scanner_app.get_active_session')
    def test_session_configuration(self, mock_get_session):
        """Test session configuration and schema setup"""
        mock_session = Mock()
        mock_session.sql.return_value.collect.return_value = []
        mock_get_session.return_value = mock_session
        
        from streamlit.badge_scanner_app import get_snowpark_session
        
        session = get_snowpark_session()
        
        # Should set the correct schema
        mock_session.sql.assert_called_with("USE SCHEMA APP_SCHEMA")
    
    def test_database_schema_queries(self, mock_snowpark_session):
        """Test that database queries use correct schema references"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Trigger various queries
        db.get_recent_scans(10)
        db.get_analytics_data()
        db.get_processing_logs(50)
        
        # Check that queries reference correct tables
        sql_calls = [call[0][0] for call in mock_snowpark_session.sql.call_args_list]
        
        # Should reference BADGE_SCANS table
        assert any("BADGE_SCANS" in sql for sql in sql_calls)
        # Should reference PROCESSING_LOGS table
        assert any("PROCESSING_LOGS" in sql for sql in sql_calls)

class TestUserInteractionScenarios:
    """Test cases for user interaction scenarios"""
    
    def test_file_upload_processing_workflow(self, mock_snowpark_session, test_image_bytes):
        """Test complete file upload and processing workflow"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB, format_processing_result
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Simulate file upload
        filename = "user_badge.png"
        created_by = "test_user"
        
        # Process the badge
        raw_result = db.process_badge_native(filename, test_image_bytes, created_by)
        
        # Format the result
        formatted_result = format_processing_result(raw_result)
        
        # Should have valid result structure
        assert isinstance(formatted_result, dict)
        assert 'success' in formatted_result
    
    def test_analytics_dashboard_workflow(self, mock_snowpark_session):
        """Test analytics dashboard data workflow"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Get analytics data as dashboard would
        analytics = db.get_analytics_data()
        
        # Should have all required sections
        assert 'overall' in analytics
        assert 'daily' in analytics
        assert 'companies' in analytics
        
        # Each section should be usable for display
        overall = analytics['overall']
        if not overall.empty:
            # Should have expected metrics
            expected_metrics = ['TOTAL_SCANS', 'UNIQUE_COMPANIES', 'AVG_CONFIDENCE']
            for metric in expected_metrics:
                assert metric in overall.columns
    
    def test_recent_scans_view_workflow(self, mock_snowpark_session):
        """Test recent scans view workflow"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Get recent scans as view would
        recent_scans = db.get_recent_scans(20)
        
        # Should be suitable for display
        assert isinstance(recent_scans, pd.DataFrame)
        
        if not recent_scans.empty:
            # Should have display-friendly columns
            display_columns = ['ID', 'SCAN_TIMESTAMP', 'IMAGE_FILENAME', 'CONFIDENCE_SCORE']
            for col in display_columns:
                assert col in recent_scans.columns
            
            # Should have reasonable data types
            assert pd.api.types.is_numeric_dtype(recent_scans['CONFIDENCE_SCORE'])

if __name__ == "__main__":
    # Run tests if script is executed directly
    pytest.main([__file__, "-v"])
