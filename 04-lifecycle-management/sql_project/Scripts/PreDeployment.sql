/*
  Pre-deployment script: runs before the schema is deployed.
  Keeps a small deployment log so every release of the warehouse schema is recorded.
  Idempotent: creates the log table only if it does not exist yet.
*/
IF NOT EXISTS (SELECT 1 FROM sys.tables AS t INNER JOIN sys.schemas AS s ON t.schema_id = s.schema_id
               WHERE s.name = 'dbo' AND t.name = 'deployment_log')
BEGIN
    CREATE TABLE [dbo].[deployment_log]
    (
        [deployment_id] INT          NOT NULL,
        [deployed_at]   DATETIME2(6) NOT NULL,
        [release_name]  VARCHAR(60)  NOT NULL,
        [git_branch]    VARCHAR(60)  NOT NULL
    );
END;
