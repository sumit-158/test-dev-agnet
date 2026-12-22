-- All Unity Catalog grants of the PoC (TSD section 8). An administrator runs this file.
-- Replace the token first. It is the client ID of a service principal:
--   APP_SP: the app. Field service_principal_client_id of: databricks apps get eo-disposition-poc
-- Nothing here gives users access to contract prices. Only the app gets access,
-- and the app hides the prices from users who may not see them (BR-09).

GRANT USE CATALOG ON CATALOG sandbox_others TO `APP_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_silver TO `APP_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_gold TO `APP_SP`;
GRANT USE SCHEMA ON SCHEMA sandbox_others.eo_disposition_poc TO `APP_SP`;
GRANT SELECT ON TABLE sandbox_others.eo_disposition_poc.consumption_mb51 TO `APP_SP`;
GRANT SELECT ON TABLE sandbox_others.eo_disposition_poc.scrap_history TO `APP_SP`;
GRANT SELECT, MODIFY ON TABLE sandbox_others.eo_disposition_poc.disposition_decision TO `APP_SP`;
