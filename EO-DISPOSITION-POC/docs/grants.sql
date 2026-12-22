-- All Unity Catalog grants of the PoC (TSD section 8). An administrator runs this file.
-- Replace the two tokens first. Both are client IDs of service principals:
--   APP_SP: the app. Field service_principal_client_id of: databricks apps get eo-disposition-poc
--   JOB_SP: the daily job. The value of the bundle variable job_sp.
-- Nothing here gives users access to contract prices. Only the two service principals
-- get access, and the app hides the prices from users who may not see them (BR-09).

GRANT USE CATALOG ON CATALOG sandbox_others TO `APP_SP`;
GRANT USE CATALOG ON CATALOG sandbox_others TO `JOB_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_silver TO `APP_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_gold TO `APP_SP`;
GRANT USE SCHEMA ON SCHEMA sandbox_others.eo_disposition_poc TO `APP_SP`;
GRANT SELECT ON TABLE sandbox_others.eo_disposition_poc.consumption_mb51 TO `APP_SP`;
GRANT SELECT ON TABLE sandbox_others.eo_disposition_poc.scrap_history TO `APP_SP`;
GRANT SELECT, MODIFY ON TABLE sandbox_others.eo_disposition_poc.disposition_decision TO `APP_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_poc TO `JOB_SP`;
GRANT USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE VIEW ON SCHEMA sandbox_others.eo_disposition_silver TO `JOB_SP`;
GRANT USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE VIEW ON SCHEMA sandbox_others.eo_disposition_gold TO `JOB_SP`;
