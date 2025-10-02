-- Register warehouse callback for Badge Scanner Native App

-- Store warehouse reference for the application
CREATE OR REPLACE PROCEDURE REGISTER_WAREHOUSE_REFERENCE(warehouse_name STRING)
RETURNS STRING
LANGUAGE SQL
AS
$$
BEGIN
    -- Create a configuration table if it doesn't exist
    CREATE TABLE IF NOT EXISTS APP_CONFIG (
        CONFIG_KEY VARCHAR(100) PRIMARY KEY,
        CONFIG_VALUE VARCHAR(500),
        CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
        UPDATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
    );
    
    -- Store the warehouse reference
    MERGE INTO APP_CONFIG AS target
    USING (SELECT 'COMPUTE_WAREHOUSE' as CONFIG_KEY, :warehouse_name as CONFIG_VALUE) AS source
    ON target.CONFIG_KEY = source.CONFIG_KEY
    WHEN MATCHED THEN
        UPDATE SET CONFIG_VALUE = source.CONFIG_VALUE, UPDATED_AT = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN
        INSERT (CONFIG_KEY, CONFIG_VALUE) VALUES (source.CONFIG_KEY, source.CONFIG_VALUE);
    
    RETURN 'Warehouse reference registered: ' || :warehouse_name;
END;
$$;

-- Execute the registration
CALL REGISTER_WAREHOUSE_REFERENCE('{{ warehouse_name }}');
