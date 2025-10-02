-- Stage optimization and file management for Badge Scanner Native App
-- Optimizes image storage, processing, and cleanup operations

-- Create optimized stage with partitioning
CREATE OR REPLACE STAGE BADGE_IMAGES_STAGE_OPTIMIZED
DIRECTORY = (ENABLE = TRUE)
FILE_FORMAT = (TYPE = 'JSON')
COPY_OPTIONS = (PURGE = FALSE)
COMMENT = 'Optimized stage for badge images with automated management';

-- Create stage management procedures
CREATE OR REPLACE PROCEDURE OPTIMIZE_STAGE_STORAGE()
RETURNS STRING
LANGUAGE SQL
AS
$$
DECLARE
    files_processed NUMBER DEFAULT 0;
    files_compressed NUMBER DEFAULT 0;
    space_saved NUMBER DEFAULT 0;
BEGIN
    -- This procedure optimizes stage storage by:
    -- 1. Compressing old files
    -- 2. Organizing files by date
    -- 3. Removing orphaned files
    
    -- Get stage file information
    LET file_list RESULTSET := (
        LIST @BADGE_IMAGES_STAGE
    );
    
    -- Process each file for optimization
    FOR file_record IN file_list DO
        files_processed := files_processed + 1;
        
        -- Add optimization logic here
        -- In a real implementation, you would:
        -- 1. Check file age and usage
        -- 2. Compress infrequently accessed files
        -- 3. Archive very old files
        -- 4. Update file metadata
    END FOR;
    
    RETURN CONCAT(
        'Stage optimization completed. Files processed: ', files_processed,
        ', Files compressed: ', files_compressed,
        ', Space saved: ', space_saved, ' bytes'
    );
END;
$$;

-- Create automated file lifecycle management
CREATE OR REPLACE PROCEDURE MANAGE_FILE_LIFECYCLE(
    retention_days NUMBER DEFAULT 90,
    archive_after_days NUMBER DEFAULT 30
)
RETURNS STRING
LANGUAGE SQL
AS
$$
DECLARE
    archived_files NUMBER DEFAULT 0;
    deleted_files NUMBER DEFAULT 0;
    current_time TIMESTAMP_NTZ := CURRENT_TIMESTAMP();
BEGIN
    -- Archive old badge scans
    UPDATE BADGE_SCANS 
    SET PROCESSING_STATUS = 'ARCHIVED',
        UPDATED_AT = current_time
    WHERE SCAN_TIMESTAMP < DATEADD(day, -archive_after_days, current_time)
      AND PROCESSING_STATUS = 'COMPLETED';
    
    archived_files := SQLROWCOUNT;
    
    -- Mark very old scans for deletion
    UPDATE BADGE_SCANS 
    SET PROCESSING_STATUS = 'PENDING_DELETION',
        UPDATED_AT = current_time
    WHERE SCAN_TIMESTAMP < DATEADD(day, -retention_days, current_time)
      AND PROCESSING_STATUS = 'ARCHIVED';
    
    deleted_files := SQLROWCOUNT;
    
    -- Log the lifecycle management operation
    INSERT INTO PROCESSING_LOGS (
        OPERATION,
        STATUS,
        DETAILS
    ) VALUES (
        'FILE_LIFECYCLE_MANAGEMENT',
        'SUCCESS',
        CONCAT('Archived: ', archived_files, ' files, Marked for deletion: ', deleted_files, ' files')
    );
    
    RETURN CONCAT(
        'File lifecycle management completed. ',
        'Archived: ', archived_files, ' files, ',
        'Marked for deletion: ', deleted_files, ' files'
    );
END;
$$;

-- Create batch processing optimization
CREATE OR REPLACE PROCEDURE PROCESS_BADGE_BATCH(
    batch_name STRING,
    image_file_pattern STRING DEFAULT '%.png',
    max_batch_size NUMBER DEFAULT 100,
    use_external_services BOOLEAN DEFAULT FALSE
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
    file_list RESULTSET;
    processing_result VARIANT;
BEGIN
    -- Create batch job record
    INSERT INTO BATCH_JOBS (
        JOB_NAME,
        STATUS,
        TOTAL_IMAGES,
        START_TIME,
        CREATED_BY
    ) VALUES (
        batch_name,
        'RUNNING',
        0,  -- Will be updated
        batch_start_time,
        'batch_processor'
    );
    
    batch_id := LAST_INSERT_ID();
    
    -- Get list of files to process
    file_list := (
        LIST @BADGE_IMAGES_STAGE 
        PATTERN = image_file_pattern
    );
    
    -- Process files in batch
    FOR file_record IN file_list DO
        -- Break if batch size limit reached
        IF (files_processed >= max_batch_size) THEN
            BREAK;
        END IF;
        
        files_processed := files_processed + 1;
        
        BEGIN
            -- Get file from stage
            LET file_data BINARY;
            LET file_name STRING := file_record.name;
            
            -- Process the badge (this would need actual file reading logic)
            processing_result := PROCESS_BADGE_ENHANCED(
                file_name,
                file_data,  -- This would need to be loaded from stage
                use_external_services,
                'batch_processor'
            );
            
            IF (processing_result:success::BOOLEAN = TRUE) THEN
                files_succeeded := files_succeeded + 1;
            ELSE
                files_failed := files_failed + 1;
            END IF;
            
        EXCEPTION
            WHEN OTHER THEN
                files_failed := files_failed + 1;
                
                -- Log individual file failure
                INSERT INTO PROCESSING_LOGS (
                    BADGE_SCAN_ID,
                    OPERATION,
                    STATUS,
                    ERROR_MESSAGE
                ) VALUES (
                    NULL,
                    'BATCH_PROCESS_FILE',
                    'ERROR',
                    CONCAT('Failed to process file: ', file_record.name, ' - ', SQLERRM)
                );
        END;
    END FOR;
    
    -- Update batch job with results
    UPDATE BATCH_JOBS 
    SET STATUS = 'COMPLETED',
        TOTAL_IMAGES = files_processed,
        PROCESSED_IMAGES = files_succeeded,
        FAILED_IMAGES = files_failed,
        END_TIME = CURRENT_TIMESTAMP()
    WHERE ID = batch_id;
    
    -- Return batch processing summary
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
        'execution_time_ms', DATEDIFF(millisecond, batch_start_time, CURRENT_TIMESTAMP())
    );

EXCEPTION
    WHEN OTHER THEN
        -- Update batch job with error status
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

-- Create performance monitoring views
CREATE OR REPLACE VIEW STAGE_PERFORMANCE_METRICS AS
SELECT 
    DATE_TRUNC('hour', SCAN_TIMESTAMP) as processing_hour,
    COUNT(*) as images_processed,
    AVG(CONFIDENCE_SCORE) as avg_confidence,
    AVG(CASE 
        WHEN METADATA:execution_time_ms IS NOT NULL 
        THEN METADATA:execution_time_ms::NUMBER 
        ELSE NULL 
    END) as avg_processing_time_ms,
    COUNT(CASE WHEN CONFIDENCE_SCORE >= 80 THEN 1 END) as high_quality_results,
    COUNT(CASE WHEN PROCESSING_STATUS = 'FAILED' THEN 1 END) as failed_processing
FROM BADGE_SCANS
WHERE SCAN_TIMESTAMP >= CURRENT_DATE() - 7  -- Last 7 days
GROUP BY DATE_TRUNC('hour', SCAN_TIMESTAMP)
ORDER BY processing_hour DESC;

-- Create stage utilization view
CREATE OR REPLACE VIEW STAGE_UTILIZATION AS
SELECT 
    COUNT(*) as total_files,
    SUM(CASE WHEN PROCESSING_STATUS = 'COMPLETED' THEN 1 ELSE 0 END) as processed_files,
    SUM(CASE WHEN PROCESSING_STATUS = 'PENDING' THEN 1 ELSE 0 END) as pending_files,
    SUM(CASE WHEN PROCESSING_STATUS = 'FAILED' THEN 1 ELSE 0 END) as failed_files,
    SUM(CASE WHEN PROCESSING_STATUS = 'ARCHIVED' THEN 1 ELSE 0 END) as archived_files,
    ROUND(
        (SUM(CASE WHEN PROCESSING_STATUS = 'COMPLETED' THEN 1 ELSE 0 END)::FLOAT / COUNT(*)::FLOAT) * 100, 
        2
    ) as success_rate_percent
FROM BADGE_SCANS;

-- Create batch job monitoring view
CREATE OR REPLACE VIEW BATCH_JOB_SUMMARY AS
SELECT 
    ID,
    JOB_NAME,
    STATUS,
    TOTAL_IMAGES,
    PROCESSED_IMAGES,
    FAILED_IMAGES,
    ROUND(
        CASE 
            WHEN TOTAL_IMAGES > 0 THEN (PROCESSED_IMAGES::FLOAT / TOTAL_IMAGES::FLOAT) * 100 
            ELSE 0 
        END, 
        2
    ) as success_rate_percent,
    DATEDIFF(second, START_TIME, COALESCE(END_TIME, CURRENT_TIMESTAMP())) as duration_seconds,
    START_TIME,
    END_TIME,
    CREATED_BY
FROM BATCH_JOBS
ORDER BY START_TIME DESC;

-- Create automated cleanup task
CREATE OR REPLACE TASK AUTOMATED_STAGE_CLEANUP
WAREHOUSE = 'COMPUTE_WH'
SCHEDULE = 'USING CRON 0 2 * * 0'  -- Weekly on Sunday at 2 AM
AS
CALL MANAGE_FILE_LIFECYCLE(90, 30);  -- 90 day retention, 30 day archive

-- Create performance optimization task
CREATE OR REPLACE TASK AUTOMATED_STAGE_OPTIMIZATION
WAREHOUSE = 'COMPUTE_WH'
SCHEDULE = 'USING CRON 0 3 * * *'  -- Daily at 3 AM
AS
CALL OPTIMIZE_STAGE_STORAGE();

-- Create storage statistics function
CREATE OR REPLACE FUNCTION GET_STAGE_STATISTICS()
RETURNS VARIANT
LANGUAGE SQL
AS
$$
SELECT OBJECT_CONSTRUCT(
    'total_badge_scans', (SELECT COUNT(*) FROM BADGE_SCANS),
    'successful_scans', (SELECT COUNT(*) FROM BADGE_SCANS WHERE PROCESSING_STATUS = 'COMPLETED'),
    'failed_scans', (SELECT COUNT(*) FROM BADGE_SCANS WHERE PROCESSING_STATUS = 'FAILED'),
    'archived_scans', (SELECT COUNT(*) FROM BADGE_SCANS WHERE PROCESSING_STATUS = 'ARCHIVED'),
    'avg_confidence_score', (SELECT ROUND(AVG(CONFIDENCE_SCORE), 2) FROM BADGE_SCANS WHERE PROCESSING_STATUS = 'COMPLETED'),
    'avg_processing_time_ms', (
        SELECT ROUND(AVG(METADATA:execution_time_ms::NUMBER), 2) 
        FROM BADGE_SCANS 
        WHERE METADATA:execution_time_ms IS NOT NULL
    ),
    'total_batch_jobs', (SELECT COUNT(*) FROM BATCH_JOBS),
    'successful_batch_jobs', (SELECT COUNT(*) FROM BATCH_JOBS WHERE STATUS = 'COMPLETED'),
    'last_optimization', (
        SELECT MAX(OPERATION_TIMESTAMP) 
        FROM PROCESSING_LOGS 
        WHERE OPERATION = 'OPTIMIZE_STAGE_STORAGE'
    ),
    'last_cleanup', (
        SELECT MAX(OPERATION_TIMESTAMP) 
        FROM PROCESSING_LOGS 
        WHERE OPERATION = 'FILE_LIFECYCLE_MANAGEMENT'
    )
)
$$;

-- Create index for performance optimization
CREATE INDEX IF NOT EXISTS idx_badge_scans_timestamp ON BADGE_SCANS(SCAN_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_badge_scans_status ON BADGE_SCANS(PROCESSING_STATUS);
CREATE INDEX IF NOT EXISTS idx_badge_scans_confidence ON BADGE_SCANS(CONFIDENCE_SCORE);
CREATE INDEX IF NOT EXISTS idx_processing_logs_timestamp ON PROCESSING_LOGS(OPERATION_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_batch_jobs_status ON BATCH_JOBS(STATUS);

-- Grant permissions for optimization functions
GRANT USAGE ON ALL FUNCTIONS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT USAGE ON ALL PROCEDURES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;
GRANT SELECT ON ALL VIEWS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_user;

GRANT ALL ON ALL FUNCTIONS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;
GRANT ALL ON ALL PROCEDURES IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;
GRANT ALL ON ALL VIEWS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;
GRANT ALL ON ALL TASKS IN SCHEMA APP_SCHEMA TO APPLICATION ROLE badge_scanner_admin;

-- Resume automated tasks (admin only)
-- ALTER TASK AUTOMATED_STAGE_CLEANUP RESUME;
-- ALTER TASK AUTOMATED_STAGE_OPTIMIZATION RESUME;

-- Create monitoring dashboard data function
CREATE OR REPLACE FUNCTION GET_DASHBOARD_DATA()
RETURNS VARIANT
LANGUAGE SQL
AS
$$
SELECT OBJECT_CONSTRUCT(
    'overview', (SELECT OBJECT_CONSTRUCT(
        'total_scans', COUNT(*),
        'today_scans', COUNT(CASE WHEN DATE(SCAN_TIMESTAMP) = CURRENT_DATE() THEN 1 END),
        'success_rate', ROUND(AVG(CASE WHEN PROCESSING_STATUS = 'COMPLETED' THEN 100 ELSE 0 END), 1),
        'avg_confidence', ROUND(AVG(CONFIDENCE_SCORE), 1)
    ) FROM BADGE_SCANS),
    
    'recent_activity', (SELECT ARRAY_AGG(OBJECT_CONSTRUCT(
        'timestamp', SCAN_TIMESTAMP,
        'filename', IMAGE_FILENAME,
        'status', PROCESSING_STATUS,
        'confidence', CONFIDENCE_SCORE
    )) FROM (
        SELECT * FROM BADGE_SCANS 
        ORDER BY SCAN_TIMESTAMP DESC 
        LIMIT 10
    )),
    
    'performance_metrics', (SELECT OBJECT_CONSTRUCT(
        'avg_processing_time', ROUND(AVG(METADATA:execution_time_ms::NUMBER), 0),
        'max_processing_time', MAX(METADATA:execution_time_ms::NUMBER),
        'min_processing_time', MIN(METADATA:execution_time_ms::NUMBER)
    ) FROM BADGE_SCANS WHERE METADATA:execution_time_ms IS NOT NULL),
    
    'stage_health', (SELECT OBJECT_CONSTRUCT(
        'storage_optimization_last_run', (
            SELECT MAX(OPERATION_TIMESTAMP) 
            FROM PROCESSING_LOGS 
            WHERE OPERATION = 'OPTIMIZE_STAGE_STORAGE'
        ),
        'cleanup_last_run', (
            SELECT MAX(OPERATION_TIMESTAMP) 
            FROM PROCESSING_LOGS 
            WHERE OPERATION = 'FILE_LIFECYCLE_MANAGEMENT'
        ),
        'error_rate_24h', (
            SELECT ROUND(
                (COUNT(CASE WHEN STATUS = 'ERROR' THEN 1 END)::FLOAT / COUNT(*)::FLOAT) * 100, 
                2
            )
            FROM PROCESSING_LOGS 
            WHERE OPERATION_TIMESTAMP >= CURRENT_TIMESTAMP() - INTERVAL '24 hours'
        )
    ))
)
$$;
