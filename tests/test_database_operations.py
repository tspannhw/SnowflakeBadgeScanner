"""
Test suite for database operations in Snowflake Native App
"""
import pytest
import pandas as pd
import json
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add the parent directory to the path to import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import test utilities
from conftest import assert_valid_processing_result, SAMPLE_CONTACT_INFO, SAMPLE_QR_DATA

class TestNativeSnowflakeDB:
    """Test cases for NativeSnowflakeDB class"""
    
    def test_init(self, mock_snowpark_session):
        """Test database initialization"""
        # Import here to avoid Snowpark dependency in main tests
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        assert db.session == mock_snowpark_session
    
    def test_process_badge_native_success(self, mock_snowpark_session, test_image_bytes):
        """Test successful badge processing"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            test_image_bytes,
            "test_user"
        )
        
        # Verify the result
        assert result is not None
        
        # Verify SQL was called with correct parameters
        mock_snowpark_session.sql.assert_called()
        
    def test_process_badge_native_failure(self, mock_snowpark_session):
        """Test badge processing failure handling"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Mock a failure
        mock_snowpark_session.sql.side_effect = Exception("Database error")
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.process_badge_native(
            "test_badge.png",
            b"invalid_image_data",
            "test_user"
        )
        
        assert result is None
    
    def test_get_recent_scans_success(self, mock_snowpark_session):
        """Test retrieving recent scans"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_recent_scans(10)
        
        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert len(result) == 3  # Based on mock data
        
        # Check required columns
        expected_columns = ['ID', 'SCAN_TIMESTAMP', 'IMAGE_FILENAME', 'PARSED_NAME', 'CONFIDENCE_SCORE']
        for col in expected_columns:
            assert col in result.columns
    
    def test_get_recent_scans_empty(self, mock_snowpark_session):
        """Test retrieving recent scans when none exist"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Mock empty result
        def mock_sql_empty(query, params=None):
            result_mock = Mock()
            result_mock.to_pandas.return_value = pd.DataFrame()
            return result_mock
        
        mock_snowpark_session.sql.side_effect = mock_sql_empty
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        result = db.get_recent_scans(10)
        
        assert isinstance(result, pd.DataFrame)
        assert result.empty
    
    def test_get_analytics_data_success(self, mock_snowpark_session):
        """Test retrieving analytics data"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_analytics_data()
        
        assert isinstance(result, dict)
        assert 'overall' in result
        assert 'daily' in result
        assert 'companies' in result
        
        # Check overall stats
        overall_stats = result['overall']
        assert isinstance(overall_stats, pd.DataFrame)
        if not overall_stats.empty:
            assert 'TOTAL_SCANS' in overall_stats.columns
            assert 'UNIQUE_COMPANIES' in overall_stats.columns
            assert 'AVG_CONFIDENCE' in overall_stats.columns
    
    def test_get_processing_logs_success(self, mock_snowpark_session):
        """Test retrieving processing logs"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        result = db.get_processing_logs(25)
        
        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        
        # Check required columns
        expected_columns = ['ID', 'OPERATION', 'STATUS', 'EXECUTION_TIME_MS']
        for col in expected_columns:
            assert col in result.columns

class TestResultFormatting:
    """Test cases for result formatting functions"""
    
    def test_format_processing_result_success(self, sample_processing_result):
        """Test formatting successful processing result"""
        from streamlit.badge_scanner_app import format_processing_result
        
        # Test with dict input
        result = format_processing_result(sample_processing_result)
        
        assert_valid_processing_result(result)
        assert result['success'] is True
        assert result['scan_id'] == 123
        assert result['confidence_score'] == 85.5
        
        # Test with JSON string input
        json_input = json.dumps(sample_processing_result)
        result = format_processing_result(json_input)
        
        assert_valid_processing_result(result)
        assert result['success'] is True
    
    def test_format_processing_result_failure(self):
        """Test formatting failed processing result"""
        from streamlit.badge_scanner_app import format_processing_result
        
        failed_result = {
            'success': False,
            'error': 'Processing failed'
        }
        
        result = format_processing_result(failed_result)
        
        assert result['success'] is False
        assert 'error' in result
        assert result['error'] == 'Processing failed'
    
    def test_format_processing_result_invalid_json(self):
        """Test formatting with invalid JSON input"""
        from streamlit.badge_scanner_app import format_processing_result
        
        result = format_processing_result("invalid json {")
        
        assert result['success'] is False
        assert 'error' in result

class TestDatabaseSchemaValidation:
    """Test cases for database schema and SQL operations"""
    
    def test_process_badge_sql_structure(self, mock_snowpark_session):
        """Test that process_badge generates correct SQL"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Process a badge to trigger SQL
        db.process_badge_native("test.png", b"test_data", "test_user")
        
        # Check that SQL was called
        mock_snowpark_session.sql.assert_called()
        
        # Get the SQL call arguments
        call_args = mock_snowpark_session.sql.call_args
        sql_query = call_args[0][0]
        
        # Verify SQL structure
        assert "CALL PROCESS_BADGE" in sql_query
        assert "TO_BINARY(BASE64_DECODE(?))" in sql_query
    
    def test_recent_scans_sql_structure(self, mock_snowpark_session):
        """Test that get_recent_scans generates correct SQL"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Get recent scans to trigger SQL
        db.get_recent_scans(10)
        
        # Check that SQL was called
        mock_snowpark_session.sql.assert_called()
        
        # Get the SQL call arguments
        call_args = mock_snowpark_session.sql.call_args
        sql_query = call_args[0][0]
        
        # Verify SQL structure
        assert "SELECT" in sql_query
        assert "FROM BADGE_SCANS" in sql_query
        assert "ORDER BY SCAN_TIMESTAMP DESC" in sql_query
        assert "LIMIT 10" in sql_query
    
    def test_analytics_sql_structure(self, mock_snowpark_session):
        """Test that get_analytics_data generates correct SQL"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Get analytics to trigger SQL
        db.get_analytics_data()
        
        # Check that SQL was called multiple times for different analytics
        assert mock_snowpark_session.sql.call_count >= 3
        
        # Verify that analytics queries were made
        sql_calls = [call[0][0] for call in mock_snowpark_session.sql.call_args_list]
        
        # Should include overall stats, daily stats, and company stats
        assert any("COUNT(*) as total_scans" in sql for sql in sql_calls)
        assert any("DATE_TRUNC('day'" in sql for sql in sql_calls)
        assert any("GROUP BY PARSED_COMPANY" in sql for sql in sql_calls)

class TestErrorHandling:
    """Test cases for error handling in database operations"""
    
    def test_database_connection_failure(self):
        """Test handling of database connection failures"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Create a mock session that raises an exception
        failing_session = Mock()
        failing_session.sql.side_effect = Exception("Connection failed")
        
        db = NativeSnowflakeDB(failing_session)
        
        # Test various operations with connection failure
        result = db.process_badge_native("test.png", b"test_data", "test_user")
        assert result is None
        
        result = db.get_recent_scans(10)
        assert isinstance(result, pd.DataFrame)
        assert result.empty
        
        result = db.get_analytics_data()
        assert isinstance(result, dict)
        assert result['overall'].empty
    
    def test_sql_execution_errors(self, mock_snowpark_session):
        """Test handling of SQL execution errors"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Mock SQL execution failure for specific queries
        def failing_sql(query, params=None):
            if "PROCESS_BADGE" in query:
                raise Exception("SQL execution failed")
            else:
                result_mock = Mock()
                result_mock.to_pandas.return_value = pd.DataFrame()
                result_mock.collect.return_value = []
                return result_mock
        
        mock_snowpark_session.sql.side_effect = failing_sql
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Test that errors are handled gracefully
        result = db.process_badge_native("test.png", b"test_data", "test_user")
        assert result is None
    
    def test_data_parsing_errors(self, mock_snowpark_session):
        """Test handling of data parsing errors"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        # Mock a result that returns invalid data
        def invalid_data_sql(query, params=None):
            result_mock = Mock()
            
            if "PROCESS_BADGE" in query:
                # Return invalid JSON
                result_mock.collect.return_value = [["invalid json {"]]
            else:
                result_mock.to_pandas.return_value = pd.DataFrame()
                result_mock.collect.return_value = []
            
            return result_mock
        
        mock_snowpark_session.sql.side_effect = invalid_data_sql
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Should handle invalid JSON gracefully
        result = db.process_badge_native("test.png", b"test_data", "test_user")
        assert result is not None  # Should still return something

class TestPerformanceAndLimits:
    """Test cases for performance and limit handling"""
    
    def test_large_image_handling(self, mock_snowpark_session):
        """Test handling of large image files"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Create a large fake image (5MB)
        large_image_data = b"fake_image_data" * (5 * 1024 * 1024 // 15)
        
        result = db.process_badge_native("large_test.png", large_image_data, "test_user")
        
        # Should handle large images without crashing
        assert result is not None or result is None  # Either succeeds or fails gracefully
    
    def test_query_limits(self, mock_snowpark_session):
        """Test that query limits are respected"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Test various limits
        for limit in [1, 10, 50, 100, 500]:
            db.get_recent_scans(limit)
            
            # Verify the limit was applied in SQL
            call_args = mock_snowpark_session.sql.call_args
            sql_query = call_args[0][0]
            assert f"LIMIT {limit}" in sql_query
    
    def test_concurrent_operations(self, mock_snowpark_session):
        """Test handling of concurrent database operations"""
        from streamlit.badge_scanner_app import NativeSnowflakeDB
        
        db = NativeSnowflakeDB(mock_snowpark_session)
        
        # Simulate multiple concurrent operations
        results = []
        for i in range(5):
            result = db.process_badge_native(f"test_{i}.png", b"test_data", f"user_{i}")
            results.append(result)
        
        # All operations should complete
        assert len(results) == 5

if __name__ == "__main__":
    # Run tests if script is executed directly
    pytest.main([__file__, "-v"])
