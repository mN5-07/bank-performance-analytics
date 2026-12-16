-- Validation 1 | Activate the Project Environment
USE ROLE BANK_ANALYTICS_ROLE;

USE SECONDARY ROLES NONE;

USE WAREHOUSE BANK_ANALYTICS_WH;

USE DATABASE BANK_ANALYTICS;

USE SCHEMA RAW;



SELECT
    CURRENT_ROLE() AS active_role,
    CURRENT_WAREHOUSE() AS active_warehouse,
    CURRENT_DATABASE() AS active_database,
    CURRENT_SCHEMA() AS active_schema;


-- Validation 2 | Verify Schemas
SHOW SCHEMAS IN DATABASE BANK_ANALYTICS;


-- Validation 3 | Verify Permissions
SHOW GRANTS TO ROLE BANK_ANALYTICS_ROLE;


-- Validation 4 | Test Table Creation/Querying
CREATE OR REPLACE TEMPORARY TABLE
    BANK_ANALYTICS.RAW.environment_test (
        bank_id INTEGER,
        bank_name VARCHAR,
        total_deposits NUMBER(18, 2)
    );

INSERT INTO BANK_ANALYTICS.RAW.environment_test
VALUES
    (1, 'Bank A', 1000000.00),
    (2, 'Bank B', 1500000.00),
    (3, 'Bank C', 2000000.00);

SELECT
    COUNT(*) AS bank_count,
    SUM(total_deposits) AS total_deposits,
    AVG(total_deposits) AS average_deposits
FROM BANK_ANALYTICS.RAW.environment_test;

DROP TABLE IF EXISTS BANK_ANALYTICS.RAW.environment_test;