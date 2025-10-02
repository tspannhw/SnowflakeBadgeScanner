-- Dependencies and library management for Snowflake Native App
-- Badge Scanner Application

-- Create Python environment and package management
CREATE OR REPLACE PROCEDURE SETUP_PYTHON_ENVIRONMENT()
RETURNS STRING
LANGUAGE SQL
AS
$$
BEGIN
    -- This procedure sets up the Python environment for the native app
    -- In Snowflake Native Apps, dependencies are handled through:
    -- 1. UDF/Procedure PACKAGES specification
    -- 2. Stage-based custom libraries
    -- 3. Pre-installed Snowflake packages
    
    RETURN 'Python environment configured for native app';
END;
$$;

-- Create function to check available packages
CREATE OR REPLACE FUNCTION CHECK_PYTHON_PACKAGES()
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('opencv-python', 'pillow', 'numpy', 'pyzbar')
HANDLER = 'check_packages'
AS
$$
import sys
import pkg_resources

def check_packages(session):
    """Check available Python packages in Snowflake environment"""
    
    available_packages = []
    required_packages = [
        'opencv-python',
        'pillow', 
        'numpy',
        'pyzbar'
    ]
    
    # Check which packages are available
    for package in required_packages:
        try:
            pkg_resources.get_distribution(package)
            available_packages.append({
                'package': package,
                'status': 'available',
                'version': pkg_resources.get_distribution(package).version
            })
        except pkg_resources.DistributionNotFound:
            available_packages.append({
                'package': package,
                'status': 'not_found',
                'version': None
            })
    
    return {
        'python_version': sys.version,
        'packages': available_packages,
        'environment': 'snowflake_native'
    }
$$;

-- Create alternative OCR function using available libraries
CREATE OR REPLACE FUNCTION EXTRACT_TEXT_SIMPLE(image_data BINARY)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('pillow', 'numpy')
HANDLER = 'extract_text_simple'
AS
$$
import numpy as np
from PIL import Image
import io
import re

def extract_text_simple(image_data):
    """
    Simple text extraction without external OCR dependencies
    This is a fallback for when pytesseract is not available
    """
    try:
        # Convert binary data to image
        image_array = np.frombuffer(image_data, dtype=np.uint8)
        
        # For now, return a placeholder since we can't do actual OCR
        # In a real implementation, you might:
        # 1. Use Snowflake's ML functions
        # 2. Call external OCR services
        # 3. Use computer vision APIs
        
        return {
            "success": True,
            "text": "",
            "confidence": 0,
            "word_count": 0,
            "note": "OCR requires external service in native environment"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "text": "",
            "confidence": 0
        }
$$;

-- Create QR code detector that works with available packages
CREATE OR REPLACE FUNCTION DETECT_QR_SIMPLE(image_data BINARY)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('pillow', 'numpy')
HANDLER = 'detect_qr_simple'
AS
$$
import numpy as np
from PIL import Image
import io

def detect_qr_simple(image_data):
    """
    Simple QR detection without pyzbar dependency
    This is a fallback implementation
    """
    try:
        # Convert binary data to image
        image_array = np.frombuffer(image_data, dtype=np.uint8)
        
        # Basic image validation
        if len(image_array) == 0:
            return {"error": "Empty image data", "qr_codes": []}
        
        # Placeholder for QR detection
        # In production, you would:
        # 1. Use external QR detection services
        # 2. Implement basic pattern matching
        # 3. Use Snowflake ML functions if available
        
        return {
            "success": True,
            "qr_codes": [],
            "count": 0,
            "note": "QR detection requires external service in native environment"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "qr_codes": []
        }
$$;

-- Create hybrid processing function that uses available capabilities
CREATE OR REPLACE FUNCTION PROCESS_IMAGE_HYBRID(image_data BINARY)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('pillow', 'numpy')
HANDLER = 'process_hybrid'
AS
$$
import numpy as np
from PIL import Image
import io
import base64
import json

def process_hybrid(image_data):
    """
    Hybrid image processing that works within Snowflake constraints
    Combines available local processing with external service calls
    """
    try:
        # Validate image data
        if not image_data or len(image_data) == 0:
            return {
                "success": False,
                "error": "No image data provided"
            }
        
        # Convert to PIL Image for basic processing
        try:
            image = Image.open(io.BytesIO(image_data))
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to open image: {str(e)}"
            }
        
        # Basic image analysis
        width, height = image.size
        mode = image.mode
        
        # Convert to RGB if needed
        if mode != 'RGB':
            image = image.convert('RGB')
        
        # Basic preprocessing
        # Resize if too large (for performance)
        max_size = 1024
        if width > max_size or height > max_size:
            ratio = min(max_size/width, max_size/height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Convert back to bytes for storage
        output_buffer = io.BytesIO()
        image.save(output_buffer, format='PNG')
        processed_image_data = output_buffer.getvalue()
        
        # Encode for JSON storage
        image_b64 = base64.b64encode(processed_image_data).decode('utf-8')
        
        return {
            "success": True,
            "original_size": {"width": width, "height": height},
            "processed_size": {"width": image.size[0], "height": image.size[1]},
            "mode": mode,
            "processed_image": image_b64,
            "ready_for_external_processing": True
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Image processing failed: {str(e)}"
        }
$$;

-- Create external service integration function
CREATE OR REPLACE FUNCTION CALL_EXTERNAL_OCR_SERVICE(image_b64 STRING, service_url STRING DEFAULT NULL)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('requests', 'json')
HANDLER = 'call_external_ocr'
AS
$$
import json
import requests
from urllib.parse import urljoin

def call_external_ocr(image_b64, service_url=None):
    """
    Call external OCR service for text extraction
    This allows the native app to use external services when needed
    """
    try:
        # Default to a placeholder service
        if not service_url:
            service_url = "https://api.ocr-service.example.com/extract"
        
        # Prepare request payload
        payload = {
            "image": image_b64,
            "format": "base64",
            "language": "en",
            "confidence_threshold": 30
        }
        
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "SnowflakeBadgeScanner/1.0"
        }
        
        # For demo purposes, return mock data
        # In production, you would make the actual API call:
        # response = requests.post(service_url, json=payload, headers=headers, timeout=30)
        
        mock_response = {
            "success": True,
            "text": "Sample extracted text from external service",
            "confidence": 85.5,
            "word_count": 6,
            "service": "external_ocr_api"
        }
        
        return mock_response
        
    except Exception as e:
        return {
            "success": False,
            "error": f"External OCR service call failed: {str(e)}",
            "text": "",
            "confidence": 0
        }
$$;

-- Enhanced badge processing procedure that uses hybrid approach
CREATE OR REPLACE PROCEDURE PROCESS_BADGE_ENHANCED(
    image_filename STRING,
    image_data BINARY,
    use_external_services BOOLEAN DEFAULT FALSE,
    created_by STRING DEFAULT 'native_app_user'
)
RETURNS VARIANT
LANGUAGE SQL
AS
$$
DECLARE
    scan_id NUMBER;
    processing_start TIMESTAMP_NTZ;
    processing_end TIMESTAMP_NTZ;
    execution_time NUMBER;
    
    -- Processing results
    image_processing_result VARIANT;
    qr_result VARIANT;
    ocr_result VARIANT;
    contact_result VARIANT;
    
    -- Calculated values
    overall_confidence NUMBER;
    stage_path STRING;
    final_result VARIANT;
BEGIN
    processing_start := CURRENT_TIMESTAMP();
    stage_path := CONCAT('@BADGE_IMAGES_STAGE/', image_filename);
    
    -- Step 1: Basic image processing and validation
    image_processing_result := PROCESS_IMAGE_HYBRID(image_data);
    
    IF (image_processing_result:success::BOOLEAN != TRUE) THEN
        RETURN OBJECT_CONSTRUCT(
            'success', FALSE,
            'error', 'Image processing failed: ' || image_processing_result:error::STRING
        );
    END IF;
    
    -- Step 2: QR Code detection
    IF (use_external_services) THEN
        -- In production, call external QR service here
        qr_result := OBJECT_CONSTRUCT(
            'success', TRUE,
            'qr_codes', ARRAY_CONSTRUCT(),
            'count', 0,
            'note', 'External QR service would be called here'
        );
    ELSE
        qr_result := DETECT_QR_SIMPLE(image_data);
    END IF;
    
    -- Step 3: OCR text extraction
    IF (use_external_services) THEN
        -- Call external OCR service with processed image
        ocr_result := CALL_EXTERNAL_OCR_SERVICE(image_processing_result:processed_image::STRING);
    ELSE
        ocr_result := EXTRACT_TEXT_SIMPLE(image_data);
    END IF;
    
    -- Step 4: Parse contact information using Cortex AI
    IF (ocr_result:text::STRING IS NOT NULL AND LENGTH(ocr_result:text::STRING) > 0) THEN
        contact_result := PARSE_CONTACT_INFO(ocr_result:text::STRING);
    ELSE
        contact_result := OBJECT_CONSTRUCT(
            'name', NULL,
            'title', NULL,
            'company', NULL,
            'email', NULL,
            'phone', NULL,
            'note', 'No text available for parsing'
        );
    END IF;
    
    -- Step 5: Calculate overall confidence
    DECLARE
        qr_confidence NUMBER DEFAULT 0;
        ocr_confidence NUMBER DEFAULT 0;
    BEGIN
        qr_confidence := CASE 
            WHEN qr_result:count::NUMBER > 0 THEN 100 
            ELSE 0 
        END;
        
        ocr_confidence := COALESCE(ocr_result:confidence::NUMBER, 0);
        overall_confidence := (qr_confidence + ocr_confidence) / 2;
    END;
    
    -- Step 6: Store results in database
    INSERT INTO BADGE_SCANS (
        IMAGE_FILENAME,
        IMAGE_STAGE_PATH,
        QR_CODE_DATA,
        EXTRACTED_TEXT,
        PARSED_NAME,
        PARSED_TITLE,
        PARSED_COMPANY,
        PARSED_EMAIL,
        PARSED_PHONE,
        CONFIDENCE_SCORE,
        PROCESSING_STATUS,
        CREATED_BY,
        METADATA
    ) VALUES (
        image_filename,
        stage_path,
        qr_result:qr_codes::STRING,
        ocr_result:text::STRING,
        contact_result:name::STRING,
        contact_result:title::STRING,
        contact_result:company::STRING,
        contact_result:email::STRING,
        contact_result:phone::STRING,
        overall_confidence,
        'COMPLETED',
        created_by,
        OBJECT_CONSTRUCT(
            'image_processing', image_processing_result,
            'qr_result', qr_result,
            'ocr_result', ocr_result,
            'contact_result', contact_result,
            'processing_timestamp', processing_start,
            'use_external_services', use_external_services
        )
    );
    
    scan_id := LAST_INSERT_ID();
    processing_end := CURRENT_TIMESTAMP();
    execution_time := DATEDIFF(millisecond, processing_start, processing_end);
    
    -- Log processing operation
    INSERT INTO PROCESSING_LOGS (
        BADGE_SCAN_ID,
        OPERATION,
        STATUS,
        DETAILS,
        EXECUTION_TIME_MS
    ) VALUES (
        scan_id,
        'PROCESS_BADGE_ENHANCED',
        'SUCCESS',
        'Enhanced badge processing completed',
        execution_time
    );
    
    -- Return comprehensive result
    final_result := OBJECT_CONSTRUCT(
        'scan_id', scan_id,
        'success', TRUE,
        'qr_codes', qr_result:qr_codes,
        'extracted_text', ocr_result:text,
        'contact_info', contact_result,
        'confidence_score', overall_confidence,
        'execution_time_ms', execution_time,
        'image_processing', image_processing_result,
        'external_services_used', use_external_services
    );
    
    RETURN final_result;

EXCEPTION
    WHEN OTHER THEN
        -- Error handling
        INSERT INTO PROCESSING_LOGS (
            BADGE_SCAN_ID,
            OPERATION,
            STATUS,
            DETAILS,
            ERROR_MESSAGE,
            EXECUTION_TIME_MS
        ) VALUES (
            NULL,
            'PROCESS_BADGE_ENHANCED',
            'ERROR',
            'Enhanced badge processing failed',
            SQLERRM,
            DATEDIFF(millisecond, processing_start, CURRENT_TIMESTAMP())
        );
        
        RETURN OBJECT_CONSTRUCT(
            'success', FALSE,
            'error', SQLERRM,
            'external_services_used', use_external_services
        );
END;
$$;

-- Create configuration table for external services
CREATE TABLE IF NOT EXISTS EXTERNAL_SERVICE_CONFIG (
    SERVICE_NAME VARCHAR(100) PRIMARY KEY,
    SERVICE_URL VARCHAR(500),
    API_KEY_SECRET VARCHAR(200),
    ENABLED BOOLEAN DEFAULT FALSE,
    CONFIG_JSON VARIANT,
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    UPDATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Insert default external service configurations
MERGE INTO EXTERNAL_SERVICE_CONFIG AS target
USING (
    SELECT * FROM VALUES 
        ('OCR_SERVICE', 'https://api.ocr-service.example.com', NULL, FALSE, OBJECT_CONSTRUCT('timeout', 30, 'language', 'en')),
        ('QR_SERVICE', 'https://api.qr-detector.example.com', NULL, FALSE, OBJECT_CONSTRUCT('timeout', 15, 'format', 'json')),
        ('VISION_API', 'https://vision.googleapis.com/v1', NULL, FALSE, OBJECT_CONSTRUCT('timeout', 45, 'features', ARRAY_CONSTRUCT('TEXT_DETECTION', 'DOCUMENT_TEXT_DETECTION')))
) AS source(SERVICE_NAME, SERVICE_URL, API_KEY_SECRET, ENABLED, CONFIG_JSON)
ON target.SERVICE_NAME = source.SERVICE_NAME
WHEN NOT MATCHED THEN
    INSERT (SERVICE_NAME, SERVICE_URL, API_KEY_SECRET, ENABLED, CONFIG_JSON)
    VALUES (source.SERVICE_NAME, source.SERVICE_URL, source.API_KEY_SECRET, source.ENABLED, source.CONFIG_JSON);

-- Grant permissions for dependency management
GRANT ALL ON TABLE EXTERNAL_SERVICE_CONFIG TO APPLICATION ROLE badge_scanner_admin;
GRANT SELECT ON TABLE EXTERNAL_SERVICE_CONFIG TO APPLICATION ROLE badge_scanner_user;
