# Data handling

Source file: `accepted_2007_to_2018Q4.csv.gz`, 392,582,231 bytes.

SHA-256: `55c16f75120f897683f02e7aabcf080d0e4a20c4832feb1d592cfa941bd62a2d`

The [full-file audit](../reports/DATA_AUDIT.md) records the schema, counts, date coverage, missing values and exclusions. The licence, official data dictionary and snapshot date still require verification.

Keep the original file outside Git, in `data/raw/` or another private location. `data/processed/` holds the loan-level modelling table and is also ignored. Do not upload borrower records.

Document every exclusion and transformation. Derived datasets must be traceable to the original checksum and code commit. Do not claim that the full dataset was processed when using a sample.

Large artifacts belong outside Git with location, checksum and reproduction instructions recorded in a manifest.
