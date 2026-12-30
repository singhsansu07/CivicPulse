# CivicPulse Phase 1 – Data Ingestion Design

## 1. Project Information

- Project: CivicPulse
- Client: Tarang Broadband Private Limited
- Release: v1.0.0
- Module: Monthly Data Ingestion and Run Logging

## 2. Objective

To load one monthly CSV file into DuckDB using a single command, validate the records, preserve rejected records and maintain a run log.

## 3. Technologies Used

- Python
- pandas
- DuckDB
- Pandera
- Parquet

## 4. Source Data

Source file: TB_tickets_2025_11.csv

Expected source rows: 2552

Total columns: 11

Raw files are preserved without modification.

## 5. Data Ingestion Process

1. Read the monthly CSV file.
2. Count the total source records.
3. Check the required columns.
4. Remove customer names and phone numbers from derived data.
5. Validate each record.
6. Load accepted records into the tickets table.
7. Store failing records in the rejects table.
8. Record the execution details in the run_log table.
9. Verify row reconciliation.

## 6. Proposed Validation Reason Codes

| Reason Code | Description |
|---|---|
| MISSING_TICKET_ID | Ticket ID is missing |
| INVALID_CREATED | Creation date is missing or invalid |
| INVALID_CLOSED | Closing date is invalid |
| CLOSED_BEFORE_CREATED | Closing date precedes creation date |
| MISSING_CLOSED | Closed ticket has no closing date |
| UNKNOWN_ISSUE | Issue category is not recognised |
| UNKNOWN_AREA | Area is not recognised |
| INVALID_STATE | Ticket status is invalid |
| MISSING_CUSTOMER_ID | Customer ID is missing |
| INVALID_PLAN | Plan type is missing or invalid |
| TEST_RECORD | Record is marked as TEST |
| DUPLICATE_TICKET | Duplicate ticket reference |
| DUPLICATE_CHANNEL | Same fault reported through different channels within one hour |

## 7. Business Rules

- Original raw files must not be modified.
- Missing areas are reported as Unallocated.
- Installation and billing tickets are excluded from analytical measures.
- TEST records are not treated as genuine tickets.
- Duplicate tickets must not be loaded repeatedly.
- Every rejected record must have a reason code and source filename.
- Customer names and phone numbers must not appear outside the raw files.

## 8. Database Tables

### tickets

Stores successfully validated ticket records.

### rejects

Stores set-aside records with reason codes, source filenames and source row numbers, excluding personal information.

### run_log

Stores the following information:

- Run ID
- Source filename
- File hash
- Execution timestamp
- Rows read
- Rows loaded
- Rows set aside
- Execution duration
- Run status

## 9. Row Reconciliation

Rows Read = Rows Loaded + Rows Set Aside

For the November 2025 file:

2552 = Rows Loaded + Rows Set Aside

## 10. Acceptance Criteria

- One monthly file loads using a single command.
- A new run log entry is created.
- All source records are accounted for.
- Repeated loading does not create duplicate records.
- Confidential customer information is protected.

## 11. Pending Client Clarifications

- Approved issue category mapping.
- Approved area and plan mappings.
- Handling missing customer IDs and plan types.
- Handling conflicting duplicate records.
- Handling missing closure timestamps.

The proposed validation rules are subject to client approval.