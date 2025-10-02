"""
Test suite for image processing functionality
"""
import pytest
import numpy as np
import cv2
from PIL import Image
import qrcode
import io
import json
from unittest.mock import Mock, patch
import sys
import os

# Add the parent directory to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Import our image processor
from image_processor import BadgeProcessor, load_image_from_upload

class TestBadgeProcessor:
    """Test cases for BadgeProcessor class"""
    
    def test_init(self):
        """Test BadgeProcessor initialization"""
        processor = BadgeProcessor()
        assert processor is not None
        
        # Test with custom tesseract path
        processor_with_path = BadgeProcessor("/custom/path/tesseract")
        assert processor_with_path is not None
    
    def test_preprocess_image_color(self):
        """Test image preprocessing with color image"""
        processor = BadgeProcessor()
        
        # Create a test color image
        test_image = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        
        processed = processor.preprocess_image(test_image)
        
        # Should return a 2D array (grayscale)
        assert len(processed.shape) == 2
        assert processed.shape[0] == 100
        assert processed.shape[1] == 100
        assert processed.dtype == np.uint8
    
    def test_preprocess_image_grayscale(self):
        """Test image preprocessing with grayscale image"""
        processor = BadgeProcessor()
        
        # Create a test grayscale image
        test_image = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        
        processed = processor.preprocess_image(test_image)
        
        # Should still return a 2D array
        assert len(processed.shape) == 2
        assert processed.shape[0] == 100
        assert processed.shape[1] == 100
    
    def test_preprocess_image_error_handling(self):
        """Test error handling in image preprocessing"""
        processor = BadgeProcessor()
        
        # Test with invalid image data
        invalid_image = None
        
        result = processor.preprocess_image(invalid_image)
        
        # Should return the original input on error
        assert result is None
    
    def test_detect_qr_codes_with_qr(self, sample_qr_code):
        """Test QR code detection with valid QR code"""
        processor = BadgeProcessor()
        
        # Convert bytes to numpy array
        image_array = np.frombuffer(sample_qr_code, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        
        qr_results = processor.detect_qr_codes(image)
        
        assert isinstance(qr_results, list)
        assert len(qr_results) >= 1
        
        # Check first QR code result
        qr = qr_results[0]
        assert 'data' in qr
        assert 'type' in qr
        assert 'confidence' in qr
        assert qr['confidence'] == 1.0  # pyzbar always returns 1.0
        
        # Data should contain our test information
        assert "Test User" in qr['data']
    
    def test_detect_qr_codes_without_qr(self, sample_images_dir):
        """Test QR code detection without QR code"""
        processor = BadgeProcessor()
        
        # Load test image without QR code
        image_path = sample_images_dir / 'test_badge_no_qr.png'
        image = cv2.imread(str(image_path))
        
        qr_results = processor.detect_qr_codes(image)
        
        assert isinstance(qr_results, list)
        assert len(qr_results) == 0
    
    def test_detect_qr_codes_error_handling(self):
        """Test error handling in QR code detection"""
        processor = BadgeProcessor()
        
        # Test with invalid image
        invalid_image = np.array([])
        
        result = processor.detect_qr_codes(invalid_image)
        
        assert isinstance(result, list)
        assert len(result) == 0
    
    @patch('pytesseract.image_to_data')
    def test_extract_text_ocr_success(self, mock_tesseract):
        """Test successful OCR text extraction"""
        processor = BadgeProcessor()
        
        # Mock tesseract response
        mock_tesseract.return_value = {
            'text': ['John', 'Doe', 'Engineer', 'TechCorp', 'john@tech.com'],
            'conf': [85, 90, 88, 92, 87]
        }
        
        # Create a test image
        test_image = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        
        result = processor.extract_text_ocr(test_image)
        
        assert isinstance(result, dict)
        assert 'text' in result
        assert 'confidence' in result
        assert 'word_count' in result
        
        assert result['text'] == 'John Doe Engineer TechCorp john@tech.com'
        assert 0 <= result['confidence'] <= 100
        assert result['word_count'] == 5
    
    @patch('pytesseract.image_to_data')
    def test_extract_text_ocr_low_confidence(self, mock_tesseract):
        """Test OCR with low confidence results"""
        processor = BadgeProcessor()
        
        # Mock tesseract response with low confidence
        mock_tesseract.return_value = {
            'text': ['unclear', 'text', 'here'],
            'conf': [20, 25, 15]  # All below threshold
        }
        
        test_image = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        
        result = processor.extract_text_ocr(test_image)
        
        assert isinstance(result, dict)
        assert result['text'] == ''  # Should be empty due to low confidence
        assert result['confidence'] == 0
        assert result['word_count'] == 0
    
    @patch('pytesseract.image_to_data')
    def test_extract_text_ocr_error_handling(self, mock_tesseract):
        """Test error handling in OCR"""
        processor = BadgeProcessor()
        
        # Mock tesseract to raise an exception
        mock_tesseract.side_effect = Exception("OCR failed")
        
        test_image = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        
        result = processor.extract_text_ocr(test_image)
        
        assert isinstance(result, dict)
        assert result['text'] == ''
        assert result['confidence'] == 0
        assert result['word_count'] == 0
    
    def test_parse_contact_info_complete(self):
        """Test contact info parsing with complete information"""
        processor = BadgeProcessor()
        
        test_text = """
        John Doe
        Senior Software Engineer
        TechCorp Inc.
        john.doe@techcorp.com
        (555) 123-4567
        """
        
        result = processor.parse_contact_info(test_text)
        
        assert isinstance(result, dict)
        assert 'name' in result
        assert 'title' in result
        assert 'company' in result
        assert 'email' in result
        assert 'phone' in result
        
        assert result['name'] == 'John Doe'
        assert result['email'] == 'john.doe@techcorp.com'
        assert result['phone'] == '(555) 123-4567'
    
    def test_parse_contact_info_partial(self):
        """Test contact info parsing with partial information"""
        processor = BadgeProcessor()
        
        test_text = """
        Jane Smith
        Product Manager
        No email or phone here
        """
        
        result = processor.parse_contact_info(test_text)
        
        assert isinstance(result, dict)
        assert result['name'] == 'Jane Smith'
        assert result['title'] == 'Product Manager'
        assert result['email'] is None
        assert result['phone'] is None
    
    def test_parse_contact_info_email_patterns(self):
        """Test email pattern recognition"""
        processor = BadgeProcessor()
        
        test_cases = [
            "john.doe@example.com",
            "jane_smith@company.co.uk",
            "user123@test-domain.org",
            "admin@sub.domain.com"
        ]
        
        for email in test_cases:
            text = f"Contact: {email}"
            result = processor.parse_contact_info(text)
            assert result['email'] == email
    
    def test_parse_contact_info_phone_patterns(self):
        """Test phone pattern recognition"""
        processor = BadgeProcessor()
        
        test_cases = [
            "(555) 123-4567",
            "555-123-4567",
            "555.123.4567",
            "+1-555-123-4567"
        ]
        
        for phone in test_cases:
            text = f"Phone: {phone}"
            result = processor.parse_contact_info(text)
            assert result['phone'] == phone
    
    def test_parse_contact_info_error_handling(self):
        """Test error handling in contact info parsing"""
        processor = BadgeProcessor()
        
        # Test with empty/invalid text
        result = processor.parse_contact_info("")
        assert isinstance(result, dict)
        assert all(value is None for value in result.values())
        
        result = processor.parse_contact_info(None)
        assert isinstance(result, dict)
    
    def test_process_badge_image_complete(self, sample_images_dir):
        """Test complete badge processing"""
        processor = BadgeProcessor()
        
        # Load a test image with QR code
        image_path = sample_images_dir / 'test_badge_1.png'
        image = cv2.imread(str(image_path))
        
        result = processor.process_badge_image(image)
        
        assert isinstance(result, dict)
        assert 'qr_codes' in result
        assert 'ocr_data' in result
        assert 'contact_info' in result
        assert 'confidence_score' in result
        assert 'processing_status' in result
        
        assert isinstance(result['qr_codes'], list)
        assert isinstance(result['ocr_data'], dict)
        assert isinstance(result['contact_info'], dict)
        assert isinstance(result['confidence_score'], (int, float))
        assert 0 <= result['confidence_score'] <= 100
        assert result['processing_status'] in ['SUCCESS', 'FAILED']
    
    def test_process_badge_image_error_handling(self):
        """Test error handling in complete badge processing"""
        processor = BadgeProcessor()
        
        # Test with invalid image
        invalid_image = None
        
        result = processor.process_badge_image(invalid_image)
        
        assert isinstance(result, dict)
        assert result['processing_status'] == 'FAILED'
        assert result['confidence_score'] == 0.0
    
    def test_visualize_detections(self, sample_images_dir):
        """Test detection visualization"""
        processor = BadgeProcessor()
        
        # Load a test image
        image_path = sample_images_dir / 'test_badge_1.png'
        image = cv2.imread(str(image_path))
        
        # Create mock results with QR codes
        mock_results = {
            'qr_codes': [
                {
                    'data': 'test data',
                    'bbox': (50, 50, 100, 100)
                }
            ]
        }
        
        vis_image = processor.visualize_detections(image, mock_results)
        
        # Should return an image of the same size
        assert vis_image.shape == image.shape
        assert vis_image.dtype == image.dtype
    
    def test_visualize_detections_error_handling(self):
        """Test error handling in detection visualization"""
        processor = BadgeProcessor()
        
        # Test with invalid inputs
        invalid_image = None
        empty_results = {}
        
        result = processor.visualize_detections(invalid_image, empty_results)
        
        # Should return the original input on error
        assert result == invalid_image

class TestImageLoading:
    """Test cases for image loading functionality"""
    
    def test_load_image_from_upload_png(self, sample_images_dir):
        """Test loading PNG image from upload"""
        # Create a mock uploaded file
        image_path = sample_images_dir / 'test_badge_1.png'
        
        with open(image_path, 'rb') as f:
            image_data = f.read()
        
        mock_file = Mock()
        mock_file.read.return_value = image_data
        
        # Mock PIL Image.open
        with patch('PIL.Image.open') as mock_open:
            mock_image = Mock()
            mock_image.mode = 'RGB'
            mock_image.convert.return_value = mock_image
            mock_open.return_value = mock_image
            
            # Mock numpy array conversion
            with patch('numpy.array') as mock_array:
                mock_array.return_value = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
                
                with patch('cv2.cvtColor') as mock_cvt:
                    mock_cvt.return_value = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
                    
                    result = load_image_from_upload(mock_file)
                    
                    assert result is not None
                    assert isinstance(result, np.ndarray)
    
    def test_load_image_from_upload_mode_conversion(self):
        """Test image mode conversion during loading"""
        mock_file = Mock()
        
        with patch('PIL.Image.open') as mock_open:
            mock_image = Mock()
            mock_image.mode = 'RGBA'  # Non-RGB mode
            mock_converted = Mock()
            mock_image.convert.return_value = mock_converted
            mock_open.return_value = mock_image
            
            with patch('numpy.array') as mock_array:
                mock_array.return_value = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
                
                with patch('cv2.cvtColor') as mock_cvt:
                    mock_cvt.return_value = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
                    
                    result = load_image_from_upload(mock_file)
                    
                    # Should call convert to RGB
                    mock_image.convert.assert_called_with('RGB')
    
    def test_load_image_from_upload_error_handling(self):
        """Test error handling in image loading"""
        mock_file = Mock()
        
        # Mock PIL to raise an exception
        with patch('PIL.Image.open', side_effect=Exception("Failed to open image")):
            result = load_image_from_upload(mock_file)
            
            assert result is None

class TestIntegrationScenarios:
    """Integration test scenarios combining multiple components"""
    
    def test_end_to_end_processing(self, sample_images_dir):
        """Test end-to-end badge processing workflow"""
        processor = BadgeProcessor()
        
        # Load test image
        image_path = sample_images_dir / 'test_badge_1.png'
        image = cv2.imread(str(image_path))
        
        # Process the complete pipeline
        result = processor.process_badge_image(image)
        
        # Verify all components worked
        assert result['processing_status'] == 'SUCCESS'
        
        # Should have detected QR code (since we created one)
        assert len(result['qr_codes']) > 0
        
        # Should have extracted some text
        assert len(result['ocr_data']['text']) > 0
        
        # Should have parsed some contact info
        contact_info = result['contact_info']
        assert any(value is not None for value in contact_info.values())
    
    def test_performance_with_large_image(self):
        """Test performance with large image"""
        processor = BadgeProcessor()
        
        # Create a large test image (1000x1000)
        large_image = np.random.randint(0, 255, (1000, 1000, 3), dtype=np.uint8)
        
        import time
        start_time = time.time()
        
        result = processor.process_badge_image(large_image)
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Should complete within reasonable time (adjust as needed)
        assert processing_time < 30  # seconds
        assert result['processing_status'] in ['SUCCESS', 'FAILED']
    
    def test_batch_processing_simulation(self, sample_images_dir):
        """Test processing multiple badges in sequence"""
        processor = BadgeProcessor()
        
        image_files = list(sample_images_dir.glob('*.png'))
        results = []
        
        for image_file in image_files:
            image = cv2.imread(str(image_file))
            result = processor.process_badge_image(image)
            results.append(result)
        
        # All should complete
        assert len(results) == len(image_files)
        
        # All should have valid structure
        for result in results:
            assert 'processing_status' in result
            assert 'confidence_score' in result
            assert isinstance(result['confidence_score'], (int, float))

if __name__ == "__main__":
    # Run tests if script is executed directly
    pytest.main([__file__, "-v"])
