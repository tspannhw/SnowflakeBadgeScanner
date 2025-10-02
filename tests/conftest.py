"""
Pytest configuration and fixtures for Badge Scanner tests
"""
import pytest
import os
import json
import tempfile
import base64
from pathlib import Path
from unittest.mock import Mock, MagicMock
import pandas as pd
from PIL import Image, ImageDraw, ImageFont
import qrcode
import io

# Test configuration
TEST_CONFIG = {
    'test_database': 'BADGE_SCANNER_TEST_DB',
    'test_schema': 'TEST_SCHEMA',
    'test_warehouse': 'COMPUTE_WH',
    'sample_images_dir': 'test_images'
}

@pytest.fixture(scope="session")
def test_config():
    """Test configuration fixture"""
    return TEST_CONFIG

@pytest.fixture(scope="session")
def sample_images_dir(tmp_path_factory):
    """Create directory with sample test images"""
    images_dir = tmp_path_factory.mktemp("test_images")
    
    # Create sample badge images for testing
    sample_badges = [
        {
            'filename': 'test_badge_1.png',
            'name': 'John Doe',
            'title': 'Software Engineer',
            'company': 'Tech Corp',
            'email': 'john.doe@techcorp.com',
            'phone': '(555) 123-4567'
        },
        {
            'filename': 'test_badge_2.png',
            'name': 'Jane Smith',
            'title': 'Product Manager',
            'company': 'Innovation Labs',
            'email': 'jane.smith@innovationlabs.com',
            'phone': '(555) 987-6543'
        },
        {
            'filename': 'test_badge_no_qr.png',
            'name': 'Bob Johnson',
            'title': 'Designer',
            'company': 'Creative Studio',
            'email': 'bob@creativestudio.com',
            'phone': '(555) 456-7890',
            'include_qr': False
        }
    ]
    
    for badge_data in sample_badges:
        create_test_badge(images_dir / badge_data['filename'], badge_data)
    
    return images_dir

def create_test_badge(filepath, badge_data):
    """Create a test badge image with QR code and text"""
    # Create image
    width, height = 400, 300
    image = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(image)
    
    # Add border
    draw.rectangle([10, 10, width-10, height-10], outline='black', width=2)
    
    # Add text
    try:
        font = ImageFont.load_default()
    except:
        font = None
    
    y_pos = 30
    text_items = [
        badge_data['name'],
        badge_data['title'],
        badge_data['company'],
        badge_data['email'],
        badge_data['phone']
    ]
    
    for text in text_items:
        draw.text((20, y_pos), text, fill='black', font=font)
        y_pos += 25
    
    # Add QR code if requested
    if badge_data.get('include_qr', True):
        qr_data = f"Name: {badge_data['name']}\nTitle: {badge_data['title']}\nCompany: {badge_data['company']}\nEmail: {badge_data['email']}\nPhone: {badge_data['phone']}"
        
        qr = qrcode.QRCode(version=1, box_size=3, border=2)
        qr.add_data(qr_data)
        qr.make()
        
        qr_img = qr.make_image(fill_color="black", back_color="white")
        qr_img = qr_img.resize((80, 80))
        image.paste(qr_img, (300, 50))
    
    # Save image
    image.save(filepath)

@pytest.fixture
def mock_snowpark_session():
    """Mock Snowpark session for testing"""
    session = Mock()
    
    # Mock SQL execution
    def mock_sql(query, params=None):
        result_mock = Mock()
        
        # Mock different query responses
        if "PROCESS_BADGE" in query:
            result_mock.collect.return_value = [[json.dumps({
                'success': True,
                'scan_id': 123,
                'qr_codes': [{'data': 'test qr data', 'type': 'QRCODE'}],
                'extracted_text': 'test extracted text',
                'contact_info': {
                    'name': 'Test Name',
                    'title': 'Test Title',
                    'company': 'Test Company',
                    'email': 'test@example.com',
                    'phone': '(555) 123-4567'
                },
                'confidence_score': 85.5,
                'execution_time_ms': 1250
            })]]
        elif "BADGE_SCANS" in query and "ORDER BY" in query:
            # Mock recent scans
            result_mock.to_pandas.return_value = pd.DataFrame({
                'ID': [1, 2, 3],
                'SCAN_TIMESTAMP': pd.to_datetime(['2024-01-01 10:00:00', '2024-01-01 11:00:00', '2024-01-01 12:00:00']),
                'IMAGE_FILENAME': ['test1.png', 'test2.png', 'test3.png'],
                'PARSED_NAME': ['John Doe', 'Jane Smith', 'Bob Johnson'],
                'PARSED_COMPANY': ['Tech Corp', 'Innovation Labs', 'Creative Studio'],
                'CONFIDENCE_SCORE': [85.5, 90.2, 78.3],
                'PROCESSING_STATUS': ['COMPLETED', 'COMPLETED', 'COMPLETED']
            })
        elif "COUNT(*)" in query and "total_scans" in query:
            # Mock analytics
            result_mock.to_pandas.return_value = pd.DataFrame({
                'TOTAL_SCANS': [10],
                'UNIQUE_COMPANIES': [5],
                'AVG_CONFIDENCE': [83.5],
                'SCANS_WITH_QR': [8],
                'HIGH_CONFIDENCE_SCANS': [7]
            })
        elif "PROCESSING_LOGS" in query:
            # Mock processing logs
            result_mock.to_pandas.return_value = pd.DataFrame({
                'ID': [1, 2, 3],
                'BADGE_SCAN_ID': [1, 2, 3],
                'OPERATION': ['PROCESS_BADGE', 'PROCESS_BADGE', 'PROCESS_BADGE'],
                'OPERATION_TIMESTAMP': pd.to_datetime(['2024-01-01 10:00:00', '2024-01-01 11:00:00', '2024-01-01 12:00:00']),
                'STATUS': ['SUCCESS', 'SUCCESS', 'ERROR'],
                'EXECUTION_TIME_MS': [1250, 980, 1500],
                'ERROR_MESSAGE': [None, None, 'Test error message'],
                'IMAGE_FILENAME': ['test1.png', 'test2.png', 'test3.png']
            })
        else:
            # Default empty result
            result_mock.collect.return_value = []
            result_mock.to_pandas.return_value = pd.DataFrame()
        
        return result_mock
    
    session.sql.side_effect = mock_sql
    
    return session

@pytest.fixture
def sample_badge_data():
    """Sample badge data for testing"""
    return {
        'name': 'Test User',
        'title': 'Test Engineer',
        'company': 'Test Company',
        'email': 'test@example.com',
        'phone': '(555) 123-4567'
    }

@pytest.fixture
def sample_qr_code():
    """Generate a sample QR code for testing"""
    qr_data = "Name: Test User\nCompany: Test Corp\nEmail: test@example.com"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make()
    
    qr_img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to bytes
    img_byte_arr = io.BytesIO()
    qr_img.save(img_byte_arr, format='PNG')
    img_byte_arr = img_byte_arr.getvalue()
    
    return img_byte_arr

@pytest.fixture
def sample_processing_result():
    """Sample processing result for testing"""
    return {
        'success': True,
        'scan_id': 123,
        'qr_codes': [
            {
                'data': 'Name: Test User\nTitle: Test Engineer\nCompany: Test Company\nEmail: test@example.com\nPhone: (555) 123-4567',
                'type': 'QRCODE',
                'confidence': 1.0
            }
        ],
        'extracted_text': 'Test User Test Engineer Test Company test@example.com (555) 123-4567',
        'contact_info': {
            'name': 'Test User',
            'title': 'Test Engineer',
            'company': 'Test Company',
            'email': 'test@example.com',
            'phone': '(555) 123-4567'
        },
        'confidence_score': 85.5,
        'execution_time_ms': 1250
    }

@pytest.fixture
def test_image_bytes(sample_images_dir):
    """Load test image as bytes"""
    image_path = sample_images_dir / 'test_badge_1.png'
    with open(image_path, 'rb') as f:
        return f.read()

# Test data constants
SAMPLE_QR_DATA = "Name: John Doe\nTitle: Software Engineer\nCompany: Tech Corp\nEmail: john.doe@techcorp.com\nPhone: (555) 123-4567"

SAMPLE_OCR_TEXT = """
John Doe
Software Engineer
Tech Corp
john.doe@techcorp.com
(555) 123-4567
"""

SAMPLE_CONTACT_INFO = {
    'name': 'John Doe',
    'title': 'Software Engineer',
    'company': 'Tech Corp',
    'email': 'john.doe@techcorp.com',
    'phone': '(555) 123-4567'
}

# Utility functions for tests
def assert_valid_processing_result(result):
    """Assert that a processing result has the expected structure"""
    assert isinstance(result, dict)
    assert 'success' in result
    
    if result['success']:
        assert 'scan_id' in result
        assert 'confidence_score' in result
        assert isinstance(result['confidence_score'], (int, float))
        assert 0 <= result['confidence_score'] <= 100
        
        if 'qr_codes' in result:
            assert isinstance(result['qr_codes'], list)
        
        if 'contact_info' in result:
            assert isinstance(result['contact_info'], dict)
    else:
        assert 'error' in result

def create_mock_uploaded_file(filename, content, content_type='image/png'):
    """Create a mock uploaded file for Streamlit testing"""
    mock_file = Mock()
    mock_file.name = filename
    mock_file.size = len(content)
    mock_file.type = content_type
    mock_file.read.return_value = content
    return mock_file
