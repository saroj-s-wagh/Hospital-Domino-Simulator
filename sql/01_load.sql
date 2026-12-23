-- Load the prepared files. ${DATA} is replaced by run_sql.py.
CREATE SCHEMA IF NOT EXISTS stg; CREATE SCHEMA IF NOT EXISTS dw; CREATE SCHEMA IF NOT EXISTS rpt;
CREATE OR REPLACE TABLE stg.hospital    AS SELECT * FROM read_parquet('${DATA}/hospital.parquet');
CREATE OR REPLACE TABLE stg.block_group AS SELECT * FROM read_parquet('${DATA}/block_group.parquet');
CREATE OR REPLACE TABLE stg.county      AS SELECT * FROM read_parquet('${DATA}/county.parquet');
CREATE OR REPLACE TABLE stg.drive_time  AS SELECT * FROM read_parquet('${DATA}/drive_time.parquet');
CREATE OR REPLACE TABLE stg.receiver    AS SELECT * FROM read_parquet('${DATA}/receiver.parquet');
-- The same measures from the uncorrected Medicare ER list, kept only for the before-and-after comparison
CREATE OR REPLACE TABLE stg.before_correction AS SELECT * FROM read_csv('${DATA}/before_correction.csv', types = {'hospital_id': 'VARCHAR'});
