-- Cortex AI Document AI Integration for Badge Scanner
-- Enhanced text extraction using Snowflake's Cortex AI Document AI

-- Create enhanced function for Document AI text extraction
CREATE OR REPLACE FUNCTION EXTRACT_TEXT_DOCUMENT_AI(image_data BINARY)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('pillow', 'numpy', 'base64')
HANDLER = 'extract_with_document_ai'
AS
$$
import base64
import json

def extract_with_document_ai(image_data):
    """
    Extract text using Snowflake Cortex AI Document AI
    This function prepares image data for Document AI processing
    """
    try:
        # Convert binary data to base64 for Document AI
        if not image_data or len(image_data) == 0:
            return {
                "success": False,
                "error": "No image data provided",
                "text": "",
                "confidence": 0,
                "blocks": []
            }
        
        # Encode image for Document AI
        image_b64 = base64.b64encode(image_data).decode('utf-8')
        
        # Return formatted data for SQL Document AI call
        return {
            "success": True,
            "image_base64": image_b64,
            "ready_for_document_ai": True,
            "image_size_bytes": len(image_data)
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Image preparation failed: {str(e)}",
            "text": "",
            "confidence": 0
        }
$$;

-- Create main Document AI processing procedure
CREATE OR REPLACE PROCEDURE PROCESS_WITH_DOCUMENT_AI(image_data BINARY)
RETURNS VARIANT
LANGUAGE SQL
AS
$$
DECLARE
    image_prep_result VARIANT;
    document_ai_result VARIANT;
    parsed_result VARIANT;
    final_result VARIANT;
BEGIN
    -- Step 1: Prepare image for Document AI
    image_prep_result := EXTRACT_TEXT_DOCUMENT_AI(image_data);
    
    IF (image_prep_result:success::BOOLEAN != TRUE) THEN
        RETURN image_prep_result;
    END IF;
    
    -- Step 2: Use Cortex AI Document AI for text extraction
    BEGIN
        document_ai_result := SNOWFLAKE.CORTEX.EXTRACT_ANSWER(
            PARSE_JSON(CONCAT('{"image": "data:image/png;base64,', 
                       image_prep_result:image_base64::STRING, '"}')),
            'Extract all text from this badge image. Return the text in a structured format with any names, titles, companies, email addresses, and phone numbers clearly identified.'
        );
    EXCEPTION
        WHEN OTHER THEN
            -- Fallback to COMPLETE function if EXTRACT_ANSWER is not available
            document_ai_result := SNOWFLAKE.CORTEX.COMPLETE(
                'snowflake-arctic',
                CONCAT('Analyze this badge image (base64): data:image/png;base64,', 
                       SUBSTR(image_prep_result:image_base64::STRING, 1, 1000), 
                       '... Extract all visible text and structure it with names, titles, companies, emails, and phone numbers.')
            );
    END;
    
    -- Step 3: Parse and structure the Document AI results
    parsed_result := PARSE_DOCUMENT_AI_RESPONSE(document_ai_result);
    
    -- Step 4: Create final structured result
    final_result := OBJECT_CONSTRUCT(
        'success', TRUE,
        'method', 'document_ai',
        'raw_response', document_ai_result,
        'extracted_text', parsed_result:text,
        'structured_data', parsed_result:structured,
        'confidence', parsed_result:confidence,
        'processing_timestamp', CURRENT_TIMESTAMP()
    );
    
    RETURN final_result;

EXCEPTION
    WHEN OTHER THEN
        RETURN OBJECT_CONSTRUCT(
            'success', FALSE,
            'error', SQLERRM,
            'method', 'document_ai'
        );
END;
$$;

-- Create function to parse Document AI response
CREATE OR REPLACE FUNCTION PARSE_DOCUMENT_AI_RESPONSE(ai_response VARIANT)
RETURNS VARIANT
LANGUAGE PYTHON
RUNTIME_VERSION = '3.8'
PACKAGES = ('json', 'regex')
HANDLER = 'parse_ai_response'
AS
$$
import json
import re

def parse_ai_response(ai_response):
    """
    Parse the Document AI response and extract structured information
    """
    try:
        # Convert response to string if needed
        if isinstance(ai_response, dict):
            response_text = json.dumps(ai_response)
        else:
            response_text = str(ai_response)
        
        # Initialize result structure
        result = {
            "text": "",
            "structured": {
                "name": None,
                "title": None,
                "company": None,
                "email": None,
                "phone": None,
                "additional_fields": []
            },
            "confidence": 0.0,
            "blocks": []
        }
        
        # Try to parse as JSON first (if Document AI returns structured data)
        try:
            parsed_json = json.loads(response_text) if isinstance(ai_response, str) else ai_response
            
            # If it's a structured response, extract accordingly
            if isinstance(parsed_json, dict):
                # Look for common Document AI response patterns
                if 'text' in parsed_json:
                    result["text"] = parsed_json['text']
                elif 'extracted_text' in parsed_json:
                    result["text"] = parsed_json['extracted_text']
                else:
                    result["text"] = response_text
                
                # Extract confidence if available
                if 'confidence' in parsed_json:
                    result["confidence"] = float(parsed_json['confidence'])
                
                # Extract blocks/regions if available
                if 'blocks' in parsed_json:
                    result["blocks"] = parsed_json['blocks']
                elif 'regions' in parsed_json:
                    result["blocks"] = parsed_json['regions']
            else:
                result["text"] = response_text
        except:
            # If not JSON, treat as plain text
            result["text"] = response_text
        
        # Extract structured information using regex patterns
        text_to_parse = result["text"]
        
        # Email pattern (enhanced)
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text_to_parse)
        if emails:
            result["structured"]["email"] = emails[0]
        
        # Phone pattern (multiple formats)
        phone_patterns = [
            r'\+?1?[-.\s]?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})',  # US format
            r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
            r'\(\d{3}\)\s?\d{3}[-.]?\d{4}',
            r'\+\d{1,3}[-.\s]?\d{1,14}'
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text_to_parse)
            if phones:
                if isinstance(phones[0], tuple):
                    result["structured"]["phone"] = ''.join(phones[0])
                else:
                    result["structured"]["phone"] = phones[0]
                break
        
        # Company indicators (enhanced)
        company_patterns = [
            r'\b[A-Z][a-zA-Z\s&.,-]+(?:Inc\.?|LLC\.?|Corp\.?|Corporation|Company|Co\.?|Ltd\.?|Limited)\b',
            r'\b(?:Inc\.?|LLC\.?|Corp\.?|Corporation|Company|Co\.?|Ltd\.?|Limited)\s+[A-Z][a-zA-Z\s&.,-]+\b'
        ]
        
        for pattern in company_patterns:
            companies = re.findall(pattern, text_to_parse)
            if companies:
                result["structured"]["company"] = companies[0].strip()
                break
        
        # Extract lines for name and title detection
        lines = [line.strip() for line in text_to_parse.split('\n') if line.strip()]
        
        # Heuristic for name detection (first substantial line that's not email/phone/company)
        for line in lines:
            if (len(line.split()) >= 2 and 
                not re.search(r'@|\.com|inc|corp|ltd|llc|\d{3}[-.]?\d{3}[-.]?\d{4}', line.lower()) and
                not result["structured"]["name"]):
                # Check if it looks like a name (title case, reasonable length)
                if line.istitle() and len(line) <= 50:
                    result["structured"]["name"] = line
                    break
        
        # Heuristic for title detection
        title_keywords = [
            'manager', 'director', 'engineer', 'analyst', 'specialist', 'coordinator',
            'supervisor', 'lead', 'senior', 'junior', 'associate', 'executive',
            'officer', 'president', 'vice', 'chief', 'head', 'developer'
        ]
        
        for line in lines:
            if (any(keyword in line.lower() for keyword in title_keywords) and
                not result["structured"]["title"] and
                not re.search(r'@|\.com|\d{3}[-.]?\d{3}[-.]?\d{4}', line.lower())):
                result["structured"]["title"] = line
                break
        
        # Calculate confidence based on how much structured data we extracted
        extracted_fields = sum(1 for v in result["structured"].values() if v is not None and v != [])
        result["confidence"] = min(95.0, (extracted_fields / 5.0) * 100 + 20)  # Base 20% + up to 75% for fields
        
        return result
        
    except Exception as e:
        return {
            "text": str(ai_response) if ai_response else "",
            "structured": {
                "name": None,
                "title": None,
                "company": None,
                "email": None,
                "phone": None,
                "additional_fields": []
            },
            "confidence": 0.0,
            "error": str(e)
        }
$$;

-- Enhanced badge processing procedure with Document AI
CREATE OR REPLACE PROCEDURE PROCESS_BADGE_DOCUMENT_AI(
    image_filename STRING,
    image_data BINARY,
    use_document_ai BOOLEAN DEFAULT TRUE,
    created_by STRING DEFAULT 'document_ai_user'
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
    qr_result VARIANT;
    document_ai_result VARIANT;
    contact_result VARIANT;
    
    -- Calculated values
    overall_confidence NUMBER;
    stage_path STRING;
    final_result VARIANT;
BEGIN
    processing_start := CURRENT_TIMESTAMP();
    stage_path := CONCAT('@BADGE_IMAGES_STAGE/', image_filename);
    
    -- Step 1: QR Code detection (existing functionality)
    qr_result := DETECT_QR_SIMPLE(image_data);
    
    -- Step 2: Document AI text extraction
    IF (use_document_ai) THEN
        document_ai_result := PROCESS_WITH_DOCUMENT_AI(image_data);
    ELSE
        -- Fallback to simple extraction
        document_ai_result := EXTRACT_TEXT_SIMPLE(image_data);
    END IF;
    
    -- Step 3: Parse contact information from Document AI results
    IF (document_ai_result:success::BOOLEAN = TRUE AND 
        document_ai_result:structured_data IS NOT NULL) THEN
        
        -- Use Document AI structured data
        contact_result := document_ai_result:structured_data:structured;
        
        -- Enhance with Cortex AI if needed
        IF (document_ai_result:extracted_text::STRING IS NOT NULL AND 
            LENGTH(document_ai_result:extracted_text::STRING) > 0) THEN
            
            -- Use Cortex COMPLETE for additional parsing if Document AI missed anything
            LET cortex_enhancement VARIANT := SNOWFLAKE.CORTEX.COMPLETE(
                'snowflake-arctic',
                CONCAT(
                    'Review this extracted badge text and improve the contact information extraction: ',
                    document_ai_result:extracted_text::STRING,
                    '. Return JSON with keys: name, title, company, email, phone. ',
                    'Current extraction: ', contact_result::STRING
                )
            );
            
            -- Try to enhance with Cortex results
            BEGIN
                LET cortex_parsed VARIANT := PARSE_JSON(cortex_enhancement);
                
                -- Fill in missing fields from Cortex
                IF (contact_result:name IS NULL AND cortex_parsed:name IS NOT NULL) THEN
                    contact_result := OBJECT_INSERT(contact_result, 'name', cortex_parsed:name);
                END IF;
                
                IF (contact_result:title IS NULL AND cortex_parsed:title IS NOT NULL) THEN
                    contact_result := OBJECT_INSERT(contact_result, 'title', cortex_parsed:title);
                END IF;
                
                IF (contact_result:company IS NULL AND cortex_parsed:company IS NOT NULL) THEN
                    contact_result := OBJECT_INSERT(contact_result, 'company', cortex_parsed:company);
                END IF;
                
                IF (contact_result:email IS NULL AND cortex_parsed:email IS NOT NULL) THEN
                    contact_result := OBJECT_INSERT(contact_result, 'email', cortex_parsed:email);
                END IF;
                
                IF (contact_result:phone IS NULL AND cortex_parsed:phone IS NOT NULL) THEN
                    contact_result := OBJECT_INSERT(contact_result, 'phone', cortex_parsed:phone);
                END IF;
                
            EXCEPTION
                WHEN OTHER THEN
                    -- Continue with Document AI results only
                    NULL;
            END;
        END IF;
    ELSE
        -- Fallback contact parsing
        contact_result := OBJECT_CONSTRUCT(
            'name', NULL,
            'title', NULL,
            'company', NULL,
            'email', NULL,
            'phone', NULL,
            'note', 'Document AI processing failed, no contact extraction'
        );
    END IF;
    
    -- Step 4: Calculate overall confidence
    DECLARE
        qr_confidence NUMBER DEFAULT 0;
        ai_confidence NUMBER DEFAULT 0;
    BEGIN
        qr_confidence := CASE 
            WHEN qr_result:count::NUMBER > 0 THEN 100 
            ELSE 0 
        END;
        
        ai_confidence := COALESCE(document_ai_result:confidence::NUMBER, 0);
        overall_confidence := (qr_confidence + ai_confidence) / 2;
    END;
    
    -- Step 5: Store results in database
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
        document_ai_result:extracted_text::STRING,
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
            'document_ai_result', document_ai_result,
            'contact_result', contact_result,
            'processing_timestamp', processing_start,
            'use_document_ai', use_document_ai,
            'processing_method', 'document_ai_enhanced'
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
        'PROCESS_BADGE_DOCUMENT_AI',
        'SUCCESS',
        'Document AI enhanced badge processing completed',
        execution_time
    );
    
    -- Return comprehensive result
    final_result := OBJECT_CONSTRUCT(
        'scan_id', scan_id,
        'success', TRUE,
        'method', 'document_ai',
        'qr_codes', qr_result:qr_codes,
        'extracted_text', document_ai_result:extracted_text,
        'structured_data', document_ai_result:structured_data,
        'contact_info', contact_result,
        'confidence_score', overall_confidence,
        'execution_time_ms', execution_time,
        'document_ai_used', use_document_ai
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
            'PROCESS_BADGE_DOCUMENT_AI',
            'ERROR',
            'Document AI enhanced badge processing failed',
            SQLERRM,
            DATEDIFF(millisecond, processing_start, CURRENT_TIMESTAMP())
        );
        
        RETURN OBJECT_CONSTRUCT(
            'success', FALSE,
            'error', SQLERRM,
            'method', 'document_ai'
        );
END;
$$;

-- Create batch processing with Document AI
CREATE OR REPLACE PROCEDURE PROCESS_BADGE_BATCH_DOCUMENT_AI(
    batch_name STRING,
    image_file_pattern STRING DEFAULT '%.png',
    max_batch_size NUMBER DEFAULT 50,
    use_document_ai BOOLEAN DEFAULT TRUE
)
RETURNS VARIANT
LANGUAGE SQL
AS
$$
DECLARE
    batch_id NUMBER;
    files_processed NUMBER DEFAULT 0;
    files_succeeded NUMBER DEFAULT 0;
    files_failed NUMBER DEFAULT 0;
    batch_start_time TIMESTAMP_NTZ := CURRENT_TIMESTAMP();
    processing_result VARIANT;
    total_ai_time NUMBER DEFAULT 0;
    avg_confidence NUMBER DEFAULT 0;
BEGIN
    -- Create batch job record
    INSERT INTO BATCH_JOBS (
        JOB_NAME,
        STATUS,
        TOTAL_IMAGES,
        START_TIME,
        CREATED_BY,
        METADATA
    ) VALUES (
        batch_name,
        'RUNNING',
        0,
        batch_start_time,
        'document_ai_batch_processor',
        OBJECT_CONSTRUCT('use_document_ai', use_document_ai, 'method', 'document_ai_batch')
    );
    
    batch_id := LAST_INSERT_ID();
    
    -- Note: In a real implementation, you would iterate through stage files
    -- This is a template for the batch processing logic
    
    -- Simulated batch processing (replace with actual file iteration)
    FOR i IN 1 TO LEAST(max_batch_size, 10) DO
        files_processed := files_processed + 1;
        
        BEGIN
            -- Simulate processing (replace with actual file processing)
            LET simulated_result VARIANT := OBJECT_CONSTRUCT(
                'success', TRUE,
                'execution_time_ms', 2000 + (RANDOM() * 3000)::NUMBER,
                'confidence_score', 75 + (RANDOM() * 20)::NUMBER
            );
            
            IF (simulated_result:success::BOOLEAN = TRUE) THEN
                files_succeeded := files_succeeded + 1;
                total_ai_time := total_ai_time + simulated_result:execution_time_ms::NUMBER;
                avg_confidence := avg_confidence + simulated_result:confidence_score::NUMBER;
            ELSE
                files_failed := files_failed + 1;
            END IF;
            
        EXCEPTION
            WHEN OTHER THEN
                files_failed := files_failed + 1;
        END;
    END FOR;
    
    -- Calculate averages
    IF (files_succeeded > 0) THEN
        avg_confidence := avg_confidence / files_succeeded;
        total_ai_time := total_ai_time / files_succeeded;
    END IF;
    
    -- Update batch job with results
    UPDATE BATCH_JOBS 
    SET STATUS = 'COMPLETED',
        TOTAL_IMAGES = files_processed,
        PROCESSED_IMAGES = files_succeeded,
        FAILED_IMAGES = files_failed,
        END_TIME = CURRENT_TIMESTAMP(),
        METADATA = OBJECT_INSERT(
            METADATA,
            'avg_processing_time_ms', total_ai_time,
            'avg_confidence_score', avg_confidence
        )
    WHERE ID = batch_id;
    
    RETURN OBJECT_CONSTRUCT(
        'batch_id', batch_id,
        'batch_name', batch_name,
        'files_processed', files_processed,
        'files_succeeded', files_succeeded,
        'files_failed', files_failed,
        'success_rate', CASE 
            WHEN files_processed > 0 THEN (files_succeeded::FLOAT / files_processed::FLOAT) * 100 
            ELSE 0 
        END,
        'avg_processing_time_ms', total_ai_time,
        'avg_confidence_score', avg_confidence,
        'execution_time_ms', DATEDIFF(millisecond, batch_start_time, CURRENT_TIMESTAMP()),
        'document_ai_enabled', use_document_ai
    );

EXCEPTION
    WHEN OTHER THEN
        UPDATE BATCH_JOBS 
        SET STATUS = 'FAILED',
            END_TIME = CURRENT_TIMESTAMP()
        WHERE ID = batch_id;
        
        RETURN OBJECT_CONSTRUCT(
            'success', FALSE,
            'error', SQLERRM,
            'batch_id', batch_id
        );
END;
$$;

-- Create view for Document AI performance metrics
CREATE OR REPLACE VIEW DOCUMENT_AI_PERFORMANCE_METRICS AS
SELECT 
    DATE_TRUNC('day', SCAN_TIMESTAMP) as processing_date,
    COUNT(*) as total_scans,
    COUNT(CASE WHEN METADATA:processing_method::STRING = 'document_ai_enhanced' THEN 1 END) as document_ai_scans,
    AVG(CONFIDENCE_SCORE) as avg_confidence,
    AVG(CASE 
        WHEN METADATA:document_ai_result:confidence IS NOT NULL 
        THEN METADATA:document_ai_result:confidence::NUMBER 
    END) as avg_document_ai_confidence,
    AVG(CASE 
        WHEN METADATA:execution_time_ms IS NOT NULL 
        THEN METADATA:execution_time_ms::NUMBER 
    END) as avg_processing_time_ms,
    COUNT(CASE WHEN PARSED_EMAIL IS NOT NULL THEN 1 END) as emails_extracted,
    COUNT(CASE WHEN PARSED_PHONE IS NOT NULL THEN 1 END) as phones_extracted,
    COUNT(CASE WHEN PARSED_COMPANY IS NOT NULL THEN 1 END) as companies_extracted
FROM BADGE_SCANS
WHERE SCAN_TIMESTAMP >= CURRENT_DATE() - 30  -- Last 30 days
GROUP BY DATE_TRUNC('day', SCAN_TIMESTAMP)
ORDER BY processing_date DESC;

-- Create function to get Document AI statistics
CREATE OR REPLACE FUNCTION GET_DOCUMENT_AI_STATISTICS()
RETURNS VARIANT
LANGUAGE SQL
AS
$$
SELECT OBJECT_CONSTRUCT(
    'total_document_ai_scans', (
        SELECT COUNT(*) 
        FROM BADGE_SCANS 
        WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
    ),
    'document_ai_success_rate', (
        SELECT ROUND(
            (COUNT(CASE WHEN PROCESSING_STATUS = 'COMPLETED' THEN 1 END)::FLOAT / 
             COUNT(*)::FLOAT) * 100, 2
        )
        FROM BADGE_SCANS 
        WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
    ),
    'avg_document_ai_confidence', (
        SELECT ROUND(AVG(METADATA:document_ai_result:confidence::NUMBER), 2)
        FROM BADGE_SCANS 
        WHERE METADATA:document_ai_result:confidence IS NOT NULL
    ),
    'extraction_rates', OBJECT_CONSTRUCT(
        'emails', (
            SELECT ROUND(
                (COUNT(CASE WHEN PARSED_EMAIL IS NOT NULL THEN 1 END)::FLOAT / 
                 COUNT(*)::FLOAT) * 100, 2
            )
            FROM BADGE_SCANS 
            WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
        ),
        'phones', (
            SELECT ROUND(
                (COUNT(CASE WHEN PARSED_PHONE IS NOT NULL THEN 1 END)::FLOAT / 
                 COUNT(*)::FLOAT) * 100, 2
            )
            FROM BADGE_SCANS 
            WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
        ),
        'companies', (
            SELECT ROUND(
                (COUNT(CASE WHEN PARSED_COMPANY IS NOT NULL THEN 1 END)::FLOAT / 
                 COUNT(*)::FLOAT) * 100, 2
            )
            FROM BADGE_SCANS 
            WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
        )
    ),
    'performance_metrics', OBJECT_CONSTRUCT(
        'avg_processing_time_ms', (
            SELECT ROUND(AVG(METADATA:execution_time_ms::NUMBER), 0)
            FROM BADGE_SCANS 
            WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
              AND METADATA:execution_time_ms IS NOT NULL
        ),
        'total_processing_time_hours', (
            SELECT ROUND(SUM(METADATA:execution_time_ms::NUMBER) / 3600000.0, 2)
            FROM BADGE_SCANS 
            WHERE METADATA:processing_method::STRING = 'document_ai_enhanced'
              AND METADATA:execution_time_ms IS NOT NULL
        )
    )
)
$$;

-- Grant permissions for Document AI functions
GRANT USAGE ON ALL FUNCTIONS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT USAGE ON ALL PROCEDURES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT SELECT ON ALL VIEWS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;

GRANT ALL ON ALL FUNCTIONS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;
GRANT ALL ON ALL PROCEDURES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;
GRANT ALL ON ALL VIEWS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;
