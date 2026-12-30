# CivicPulse – Monthly Data Ingestion

## Project Overview

This module implements monthly ticket data ingestion, preliminary data validation, rejected record management and run logging using Python and DuckDB.

## Technologies Used

- Python
- pandas
- DuckDB
- SQL

## Features

- Monthly CSV ingestion using a single command
- Initial record validation
- Rejected records with reason codes
- Automated run logging
- Duplicate file loading prevention
- Row reconciliation
- Customer data privacy protection

## Installation

```bash
python -m pip install -r requirements.txt
```

## Execution

```bash
python src/inspect_data.py
python src/load_month.py data/raw/TB_tickets_2025_11.csv
python src/verify_load.py
```

## Database Tables

- tickets: Accepted ticket records
- rejects: Set-aside records with reason codes
- run_log: Monthly ingestion execution details

## Data Privacy

Raw datasets, generated databases and confidential client documents are excluded from version control.

Authorized source data must be placed in the data/raw directory before execution.

## Current Status

First-month ingestion and row reconciliation completed. Full business-rule validation and multi-month ingestion are pending.