-- Load the three source tables. Run from the repo root.
CREATE OR REPLACE TABLE deals AS SELECT * FROM read_csv_auto('data/deals.csv');
CREATE OR REPLACE TABLE deal_lines AS SELECT * FROM read_csv_auto('data/deal_lines.csv');
CREATE OR REPLACE TABLE renewals AS SELECT * FROM read_csv_auto('data/renewals.csv');
CREATE OR REPLACE TABLE lost_deals AS SELECT * FROM read_csv_auto('data/lost_deals.csv');
