-- Snowflake Native App Setup Script
-- Badge Scanner Application

-- Create application schema
CREATE SCHEMA IF NOT EXISTS APP_SCHEMA;
USE SCHEMA APP_SCHEMA;

-- Create stage for badge images
CREATE STAGE IF NOT EXISTS BADGE_IMAGES_STAGE
  DIRECTORY = (ENABLE = TRUE)
  COMMENT = 'Stage for storing badge images and processing files';

-- Create main badge scans table
CREATE TABLE IF NOT EXISTS BADGE_SCANS (
    ID NUMBER AUTOINCREMENT PRIMARY KEY,
    SCAN_TIMESTAMP TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    IMAGE_FILENAME VARCHAR(500),
    IMAGE_STAGE_PATH VARCHAR(1000),
    QR_CODE_DATA TEXT,
    EXTRACTED_TEXT TEXT,
    PARSED_NAME VARCHAR(200),
    PARSED_TITLE VARCHAR(200),
    PARSED_COMPANY VARCHAR(200),
    PARSED_EMAIL VARCHAR(200),
    PARSED_PHONE VARCHAR(50),
    CONFIDENCE_SCORE FLOAT,
    PROCESSING_STATUS VARCHAR(50) DEFAULT 'PENDING',
    CREATED_BY VARCHAR(100),
    METADATA VARIANT,
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    UPDATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Create processing logs table
CREATE TABLE IF NOT EXISTS PROCESSING_LOGS (
    ID NUMBER AUTOINCREMENT PRIMARY KEY,
    BADGE_SCAN_ID NUMBER,
    OPERATION VARCHAR(100),
    OPERATION_TIMESTAMP TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    STATUS VARCHAR(50),
    DETAILS TEXT,
    EXECUTION_TIME_MS NUMBER,
    ERROR_MESSAGE TEXT,
    FOREIGN KEY (BADGE_SCAN_ID) REFERENCES BADGE_SCANS(ID)
);

-- Create batch processing table for bulk operations
CREATE TABLE IF NOT EXISTS BATCH_JOBS (
    ID NUMBER AUTOINCREMENT PRIMARY KEY,
    JOB_NAME VARCHAR(200),
    STATUS VARCHAR(50) DEFAULT 'PENDING',
    TOTAL_IMAGES NUMBER,
    PROCESSED_IMAGES NUMBER DEFAULT 0,
    FAILED_IMAGES NUMBER DEFAULT 0,
    START_TIME TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    END_TIME TIMESTAMP_NTZ,
    CREATED_BY VARCHAR(100),
    METADATA VARIANT
);

-- Create function for QR code processing using Python
CREATE OR REPLACE FUNCTION PROCESS_QR_CODE(image_data BINARY)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('opencv-python', 'pyzbar', 'pillow', 'numpy')
HANDLER = 'process_qr'
AS
$$
import cv2
import numpy as np
from pyzbar import pyzbar
from PIL import Image
import json
import io

def process_qr(image_data):
    try:
        # Convert binary data to image
        image_array = np.frombuffer(image_data, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        
        if image is None:
            return {"error": "Could not decode image", "qr_codes": []}
        
        # Detect QR codes
        qr_codes = pyzbar.decode(image)
        
        results = []
        for qr in qr_codes:
            qr_data = {
                "data": qr.data.decode('utf-8'),
                "type": qr.type,
                "confidence": 1.0
            }
            results.append(qr_data)
        
        return {
            "success": True,
            "qr_codes": results,
            "count": len(results)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "qr_codes": []
        }
$$;

-- Create function for OCR text extraction
CREATE OR REPLACE FUNCTION EXTRACT_TEXT_OCR(image_data BINARY)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('opencv-python', 'pytesseract', 'pillow', 'numpy')
HANDLER = 'extract_text'
AS
$$
import cv2
import numpy as np
import pytesseract
from PIL import Image
import json
import io

def extract_text(image_data):
    try:
        # Convert binary data to image
        image_array = np.frombuffer(image_data, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        
        if image is None:
            return {"error": "Could not decode image", "text": "", "confidence": 0}
        
        # Convert to grayscale for better OCR
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply preprocessing
        denoised = cv2.fastNlMeansDenoising(gray)
        
        # Extract text
        text = pytesseract.image_to_string(denoised)
        
        # Get confidence data
        data = pytesseract.image_to_data(denoised, output_type=pytesseract.Output.DICT)
        confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        return {
            "success": True,
            "text": text.strip(),
            "confidence": avg_confidence,
            "word_count": len(text.split()) if text.strip() else 0
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "text": "",
            "confidence": 0
        }
$$;

-- Create procedure for processing contact information with Cortex AI
CREATE OR REPLACE PROCEDURE PARSE_CONTACT_INFO(raw_text STRING)
RETURNS VARIANT
LANGUAGE SQL
AS
$$
DECLARE
    cortex_result VARIANT;
    parsed_data VARIANT;
BEGIN
    -- Use Cortex COMPLETE for intelligent parsing
    cortex_result := SNOWFLAKE.CORTEX.COMPLETE(
        'snowflake-arctic',
        CONCAT(
            'Extract the following information from this badge text and return as JSON: ',
            'name, title, company, email, phone. ',
            'Text: ', raw_text, ' ',
            'Return only valid JSON format with these exact keys: name, title, company, email, phone. ',
            'If information is not found, use null for that field.'
        )
    );
    
    -- Try to parse the result as JSON
    BEGIN
        parsed_data := PARSE_JSON(cortex_result);
    EXCEPTION
        WHEN OTHER THEN
            -- Fallback if Cortex doesn't return valid JSON
            parsed_data := OBJECT_CONSTRUCT(
                'name', NULL,
                'title', NULL,
                'company', NULL,
                'email', NULL,
                'phone', NULL,
                'error', 'Failed to parse Cortex response'
            );
    END;
    
    RETURN parsed_data;
END;
$$;

-- Create comprehensive badge processing procedure
CREATE OR REPLACE PROCEDURE PROCESS_BADGE(
    image_filename STRING,
    image_data BINARY,
    created_by STRING DEFAULT 'native_app_user'
)
RETURNS VARIANT
LANGUAGE SQL
AS
$$
DECLARE
    scan_id NUMBER;
    qr_result VARIANT;
    ocr_result VARIANT;
    contact_result VARIANT;
    stage_path STRING;
    processing_start TIMESTAMP_NTZ;
    processing_end TIMESTAMP_NTZ;
    execution_time NUMBER;
    final_result VARIANT;
BEGIN
    processing_start := CURRENT_TIMESTAMP();
    
    -- Generate stage path
    stage_path := CONCAT('@BADGE_IMAGES_STAGE/', image_filename);
    
    -- Process QR codes
    qr_result := PROCESS_QR_CODE(image_data);
    
    -- Extract text via OCR
    ocr_result := EXTRACT_TEXT_OCR(image_data);
    
    -- Parse contact information if text was extracted
    IF (ocr_result:text::STRING IS NOT NULL AND LENGTH(ocr_result:text::STRING) > 0) THEN
        contact_result := PARSE_CONTACT_INFO(ocr_result:text::STRING);
    ELSE
        contact_result := OBJECT_CONSTRUCT(
            'name', NULL,
            'title', NULL,
            'company', NULL,
            'email', NULL,
            'phone', NULL
        );
    END IF;
    
    -- Calculate overall confidence
    DECLARE
        qr_confidence NUMBER DEFAULT 0;
        ocr_confidence NUMBER DEFAULT 0;
        overall_confidence NUMBER;
    BEGIN
        qr_confidence := CASE WHEN ARRAY_SIZE(qr_result:qr_codes) > 0 THEN 100 ELSE 0 END;
        ocr_confidence := COALESCE(ocr_result:confidence::NUMBER, 0);
        overall_confidence := (qr_confidence + ocr_confidence) / 2;
    END;
    
    -- Insert badge scan record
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
            'qr_result', qr_result,
            'ocr_result', ocr_result,
            'contact_result', contact_result,
            'processing_timestamp', processing_start
        )
    );
    
    scan_id := LAST_INSERT_ID();
    
    processing_end := CURRENT_TIMESTAMP();
    execution_time := DATEDIFF(millisecond, processing_start, processing_end);
    
    -- Log the processing operation
    INSERT INTO PROCESSING_LOGS (
        BADGE_SCAN_ID,
        OPERATION,
        STATUS,
        DETAILS,
        EXECUTION_TIME_MS
    ) VALUES (
        scan_id,
        'PROCESS_BADGE',
        'SUCCESS',
        'Badge processed successfully',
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
        'execution_time_ms', execution_time
    );
    
    RETURN final_result;

EXCEPTION
    WHEN OTHER THEN
        -- Log error
        INSERT INTO PROCESSING_LOGS (
            BADGE_SCAN_ID,
            OPERATION,
            STATUS,
            DETAILS,
            ERROR_MESSAGE,
            EXECUTION_TIME_MS
        ) VALUES (
            NULL,
            'PROCESS_BADGE',
            'ERROR',
            'Badge processing failed',
            SQLERRM,
            DATEDIFF(millisecond, processing_start, CURRENT_TIMESTAMP())
        );
        
        RETURN OBJECT_CONSTRUCT(
            'success', FALSE,
            'error', SQLERRM
        );
END;
$$;

-- Create view for analytics
CREATE OR REPLACE VIEW BADGE_ANALYTICS AS
SELECT 
    COUNT(*) as total_scans,
    COUNT(DISTINCT PARSED_COMPANY) as unique_companies,
    AVG(CONFIDENCE_SCORE) as avg_confidence,
    COUNT(CASE WHEN QR_CODE_DATA IS NOT NULL AND QR_CODE_DATA != '[]' THEN 1 END) as scans_with_qr,
    COUNT(CASE WHEN CONFIDENCE_SCORE >= 80 THEN 1 END) as high_confidence_scans,
    DATE_TRUNC('day', SCAN_TIMESTAMP) as scan_date,
    COUNT(*) as daily_scan_count
FROM BADGE_SCANS
GROUP BY DATE_TRUNC('day', SCAN_TIMESTAMP)
ORDER BY scan_date DESC;

-- Grant permissions
GRANT USAGE ON SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT USAGE ON SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;

GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT ALL ON ALL TABLES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;

GRANT USAGE ON ALL STAGES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT ALL ON ALL STAGES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;

GRANT USAGE ON ALL FUNCTIONS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT ALL ON ALL FUNCTIONS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;

GRANT USAGE ON ALL PROCEDURES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT ALL ON ALL PROCEDURES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;

-- Create sample data for testing (optional)
-- INSERT INTO BADGE_SCANS (IMAGE_FILENAME, PROCESSING_STATUS, CREATED_BY) 
-- VALUES ('test_badge.png', 'PENDING', 'setup_script');
