# SAP O2C (Order-to-Cash) Domain Skill

## Overview
Full lifecycle: Quotation → Contract → Billing Plan → SD Invoice → AR Invoice → Payment.
All sales are linked to projects. Use `projectdefinition` (text) as the primary project join key.

---

## Table Reference (exact PostgreSQL lowercase names)

| Table | Business Name | Primary Key | Purpose |
|-------|--------------|-------------|---------|
| `zvprj_overview` | Project Overview | `projectdefinition` | Project master: names, dates, org data, people |
| `zvwbs_overview` | WBS Overview | `wbselement` (int), `wbselementexternalid` | WBS details; join to project via `projectexternalid` = `zvprj_overview.projectdefinition`; completion date is `cdd` |
| `zvquotationdet` | Sales Quotation | `quotationnumber`, `quotationitem` | Quotation lines: amounts, dates, status |
| `zv_contract` | Customer Contract | `contractnumber`, `contractitemnumber` | Contract lines: values, dates, status |
| `zvbillplandet` | Billing Plan | `billingplanno`, `billingplanitemno`, `documentnumber`, `documentitemno` | Billing schedule milestones |
| `zvsdinvdetail` | SD Invoice | `invoicenumber`, `invoiceitemno` | Sales invoice lines from SD module |
| `zv_ar_invc_det` | AR Invoice | `accountinginvoicenumber`, `companycode`, `documentyear`, `gllineitem` | Finance/AR invoice postings |
| `zv_pay_coll_sum` | Customer Payment | `companycode`, `documentnumber`, `documentitemnumber`, `documentyear` | Payment receipts and clearing |

---

## TABLE SELECTION RULE: SD Invoice vs AR Invoice

There are TWO invoice tables. Choosing the wrong one is the most common error.

| Question Type | Use This Table | Reason |
|--------------|----------------|--------|
| Invoice amounts, revenue, billed totals | **`zvsdinvdetail`** (SD Invoice) | This is the PRIMARY invoice table. It contains the actual sales invoice amounts. |
| Invoice count, largest invoices | **`zvsdinvdetail`** | SD invoice = actual sales document |
| Invoices by year / date / period | **`zvsdinvdetail`** | Use `EXTRACT(YEAR FROM "invoicedate")` for year filtering |
| Outstanding / unpaid / open invoices | **`zv_ar_invc_det`** (AR Invoice) | AR has `clearingdocument` for payment status |
| Payment matching / clearing status | **`zv_ar_invc_det`** | AR is the finance/accounting view |
| Full lifecycle (invoice → payment) | Both joined | SD for amounts, AR for clearing status |

**DEFAULT**: When the user says "invoices" without specifying AR/accounting/outstanding, use **`zvsdinvdetail`**.
Use `zv_ar_invc_det` ONLY when the question is specifically about payment status, outstanding/overdue amounts, or clearing documents.

---

## Year/Date Filtering

| Table | How to Filter by Year | How to Filter by Date |
|-------|----------------------|----------------------|
| `zvsdinvdetail` | `EXTRACT(YEAR FROM "invoicedate") = 2025` | `"invoicedate" BETWEEN '2025-01-01' AND '2025-12-31'` |
| `zv_ar_invc_det` | `"documentyear" = 2025` (integer column) | `"postingdate" BETWEEN '2025-01-01' AND '2025-12-31'` |
| `zvquotationdet` | `EXTRACT(YEAR FROM "createdondate") = 2025` | `"createdondate" BETWEEN ...` |
| `zv_contract` | `EXTRACT(YEAR FROM "createdondate") = 2025` | `"createdondate" BETWEEN ...` |
| `zv_pay_coll_sum` | `"documentyear" = 2025` (integer column) | `"paidondate" BETWEEN ...` |

**CRITICAL**: `zvsdinvdetail` has NO `documentyear` column. Always use `EXTRACT(YEAR FROM "invoicedate")` for year filtering on SD invoices.

---

## Revenue & Amount Fields

| Table | Amount Column | Notes |
|-------|--------------|-------|
| `zvsdinvdetail` | `totalinvoiceamountdc` | Total SD invoice amount in document currency — **PRIMARY revenue column** |
| `zvsdinvdetail` | `invoiceamount` | Base invoice amount (pre-tax) |
| `zvquotationdet` | `totalquotationamount` | Total quotation value |
| `zv_contract` | `totalcontractamount` | Total contract value |
| `zvbillplandet` | `billingplannetvalue` | Billing milestone amount |
| `zv_ar_invc_det` | `totalinvoiceamountdc` | AR invoice amount — finance/accounting view, may have debit/credit splits |
| `zv_pay_coll_sum` | `receivedamtbank_dc` | Payment received in document currency |

**CRITICAL**: `zvsdinvdetail` has NO `debitcreditindicator` column. Do NOT filter by any indicator for revenue — use `totalinvoiceamountdc` directly.

---

## Verified Join Paths

### Project Joins (most common)
```sql
-- SD Invoice → Project
"zvsdinvdetail"."projectdefinition" = "zvprj_overview"."projectdefinition"

-- AR Invoice → Project
"zv_ar_invc_det"."projectdefinition" = "zvprj_overview"."projectdefinition"

-- Contract → Project
"zv_contract"."projectdefinition" = "zvprj_overview"."projectdefinition"

-- Quotation → Project
"zvquotationdet"."projectdefinition" = "zvprj_overview"."projectdefinition"

-- Billing Plan → Project
"zvbillplandet"."projectdefinition" = "zvprj_overview"."projectdefinition"
```

### Document Chain Joins
```sql
-- SD Invoice → AR Invoice (billing doc link)
"zvsdinvdetail"."invoicenumber" = "zv_ar_invc_det"."invoicenumber"

-- AR Invoice → Payment
"zv_pay_coll_sum"."refdocument" = "zv_ar_invc_det"."accountinginvoicenumber"

-- Contract → Billing Plan
"zvbillplandet"."documentnumber" = "zv_contract"."contractnumber"

-- Quotation → Contract (via project)
"zvquotationdet"."quotationnumber" = "zv_contract"."quotationnumber"
```

### WBS Joins (use only when specifically asked about WBS elements)
```sql
-- WBS → Project (CRITICAL: use projectexternalid on zvwbs_overview, NOT projectdefinition)
"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"

-- Quotation → WBS
"zvquotationdet"."wbselement" = "zvwbs_overview"."wbselement"
```
Note: `zvsdinvdetail` has WBS data embedded (`wbsuserstatuscode`, `wbsuserstatustext`, etc.) but has no `wbselement` column to join with `zvwbs_overview`. For WBS details, go through `zvquotationdet`.
**CRITICAL**: `zvwbs_overview` has `projectexternalid` (NOT `projectdefinition`). Always use `projectexternalid` to filter or join WBS to a project.

---

## Key Columns on `zvprj_overview` (Project Overview)

**CRITICAL**: `zvprj_overview` has `startdate` and `enddate`. NEVER use `invoicedate` or `cddate` on this table.

| Column | Business Name | Use For |
|--------|--------------|---------|
| `projectdefinition` | Project ID (text) | Join key, project lookup |
| `projectdescription` | Project Name | Display / search project name |
| `startdate` | Project Start Date | Date range, "projects started after/before" |
| `enddate` | Project End Date | **Use this for "end date" questions — NOT `invoicedate`** |
| `userstatuscode` | Project Status Code | Status filtering (see status codes below) |
| `userstatustext` | Project Status Text | Human-readable status |
| `personresponsiblename` | Sales AM / Person Responsible | Person responsible for project |
| `applicantname` | Applicant Name | Project applicant |
| `salesorg` | Sales Org Code | Filter by organization |
| `profitcenter` | Profit Center Code | Filter by profit center |
| `profitcenterdescription` | Profit Center Name | Use ILIKE for profit center name search |
| `projectprofile` | Project Type Code | C000001=Capex, C000002=Customer, C000003=Opex, C000004=Other Capex |
| `projectcurrency` | Currency | Currency denomination |
| `companycode` | Company Code | Company code |
| `systemstatus` | System Status | System-level status |
| `customername` | Customer Name | Project-level customer name (distinct from invoice customer — use ILIKE for search) |
| `customernumber` | Customer Number | Project-level customer code |
| `masterproject` | Master Project | Parent project linkage |
| `accountingcontactpersonname` | Accounting Contact | Accounting contact for the project |
| `technicalcontactpersonname` | Technical Contact | Technical contact for the project |
| `createdon` | Creation Date | Date project was created (for "recently created projects") |
| `updatedon` | Last Updated | Date project was last updated (for "recently updated projects") |

## Key Columns on `zvwbs_overview` (WBS Overview)

**CRITICAL**: `zvwbs_overview` does NOT have `projectdefinition`, `startdate`, or `enddate` columns. Use `projectexternalid` to match projects, and `cdd` for the completion due date.

| Column | Business Name | Use For |
|--------|--------------|---------|
| `wbselement` | WBS Element Number (int) | PK / join with zvquotationdet |
| `wbselementexternalid` | WBS External ID (text) | PK (text version) |
| `wbsdescription` | WBS Description | WBS name / description search |
| `projectexternalid` | Project ID (text) | **Use this to filter/join by project** (NOT projectdefinition) |
| `projectinternalid` | Project Internal ID (int) | Internal project number |
| `applicantname` | Applicant Name | Person who applied for WBS |
| `applicantid` | Applicant Employee ID (int) | Employee ID of applicant |
| `personresponsiblename` | Person Responsible | WBS owner name |
| `userstatuscode` | WBS Status Code | WBS status |
| `userstatustext` | WBS Status Text | Human-readable WBS status |
| `cdd` | Completion Due Date | **Use for "end date" / "completion date" on WBS — NOT startdate** |

**WBS Join to Project**: `"zvwbs_overview"."projectexternalid" = "zvprj_overview"."projectdefinition"`
**WBS filter by project**: `WHERE "projectexternalid" = 'P-202'` (NOT `projectdefinition`)
**WBS by person**: `WHERE "applicantname" ILIKE '%Sandipan Mukherjee%'`
**WBS completion date filter**: `WHERE "cdd" > '2023-01-01'` (NOT startdate, NOT enddate)

## Status Codes & Value Mappings

### Project Status (`zvprj_overview.userstatuscode`)
| Code | Meaning |
|------|---------|
| E0001 | Opportunity Created |
| E0002 | Solutioning In-Progress |
| E0003 | Quotation Approved |
| E0004 | Quotation Accepted |
| E0007 | Customer PO Received |
| E0010 | Project Active |
| E0018 | Project Completed with Renewal |

### Status Code Intent Mapping (CRITICAL — prevents wrong status filters)
| User says | Filter to use | Notes |
|-----------|--------------|-------|
| "active projects" | `"userstatuscode" = 'E0010'` | Project Active only |
| "completed projects" | `"userstatuscode" = 'E0018'` | Project Completed |
| "all projects" / no status | **NO status filter** | Do not add userstatuscode filter |
| "end dates" / "project names" | **NO status filter** | Do not add unless user specifies a phase |

**Rule**: Only filter by `userstatuscode` if the user explicitly mentions a project phase or status. Questions about "end dates", "project names", "list of projects" do NOT imply an active-only filter.

### WBS Status (`zvwbs_overview.userstatuscode` or `zvsdinvdetail.wbsuserstatuscode`)
Similar status flow as project.

### AR Invoice Clearing
- `zv_ar_invc_det.clearingdocument` IS NULL → Invoice is open/unpaid
- `zv_ar_invc_det.clearingdocument` IS NOT NULL → Invoice is cleared/paid
- `zv_ar_invc_det.debitcredit` → debit/credit indicator (exists in AR table)

---

## Named Entity Type Classification

**CRITICAL**: Before choosing a filter column, identify what TYPE of entity the user is referring to. This determines which column to search.

| Entity Type | Signals in Question | Wrong Column (common mistake) | Correct Column(s) |
|-------------|--------------------|-----------------------------|-------------------|
| **Person / Human name** | "by [name]", "of [name]", "managed by", "responsible", "sales by", "from [person]", Indian/human name patterns | `projectdescription`, `customername`, `billtopartyfullname` | On `zvsdinvdetail`: `projectpersonresponsiblename`, `projectapplicantname`. On `zvprj_overview`: `personresponsiblename`, `applicantname` |
| **Customer / Company name** | "customer", "client", "from [company]", "for [company]" | `personresponsiblename`, `projectdescription` | `customername`, `billtopartycode` |
| **Project name** | "project", "for project", "Project XYZ" | `customername`, `personresponsiblename` | `projectdescription` on `zvprj_overview` |
| **SAP code / ID** | Short alphanumeric codes (e.g., "E0010", "1000", "10005") | Text search with ILIKE | Exact match with single quotes: `= '10005'` |

**Rule**: A human name (first + last name, e.g., "Sumit Kumar Chowdhary", "Rajesh Sharma") is a PERSON, not a project or customer. Map it to person-type columns, NOT to `projectdescription` or `customername`.

---

## Person Columns on `zvsdinvdetail` (all available WITHOUT joining `zvprj_overview`)

**CRITICAL**: `zvsdinvdetail` does NOT have `personresponsiblename` or `applicantname` columns. Those exist on `zvprj_overview`. Use the project-prefixed columns below when querying `zvsdinvdetail`.

| Column | Meaning | Use When |
|--------|---------|----------|
| `projectpersonresponsiblename` | Project-level person responsible | "sales by [person]", "revenue of [person]", "invoices from [person]" |
| `projectapplicantname` | Project applicant (project-level) | "projects applied by [person]", "initiated by [person]" |
| `wbspersonresponsiblename` | WBS-level person responsible | "WBS owned by [person]" |
| `wbsapplicantname` | WBS-level applicant | "WBS applied by [person]" |

**DEFAULT for "sales by [person]" / "revenue by [person]"**: Use `projectpersonresponsiblename` on `zvsdinvdetail`. No join to `zvprj_overview` required.

---

## Intent Mapping (Synonyms)

| User Intent | Table | Column | Filter |
|------------|-------|--------|--------|
| "Revenue" / "Invoice amount" / "Total invoices" / "Billed amount" | `zvsdinvdetail` | `totalinvoiceamountdc` | None |
| "Invoices for year X" / "Invoices in 2025" | `zvsdinvdetail` | `totalinvoiceamountdc` | `EXTRACT(YEAR FROM "invoicedate") = X` |
| "Invoices greater than X" / "Large invoices" | `zvsdinvdetail` | `totalinvoiceamountdc` | `"totalinvoiceamountdc" > X` |
| "Invoice count" / "How many invoices" | `zvsdinvdetail` | `COUNT(*)` | None |
| "Outstanding" / "Unpaid" / "Open invoices" / "Overdue" | `zv_ar_invc_det` | `totalinvoiceamountdc` | `clearingdocument IS NULL` |
| "Collected" / "Received" / "Payments" | `zv_pay_coll_sum` | `receivedamtbank_dc` | None |
| "Contract value" | `zv_contract` | `totalcontractamount` | None |
| "Quoted value" / "Quotation amount" | `zvquotationdet` | `totalquotationamount` | None |
| "Billing milestone" | `zvbillplandet` | `billingplannetvalue` | None |
| "Sales by [person]" / "Revenue of [person]" / "Total sales of [person]" | `zvsdinvdetail` | `projectpersonresponsiblename` | `"projectpersonresponsiblename" ILIKE '%name%'` |
| "Projects managed by [person]" / "Projects responsible by [person]" | `zvprj_overview` | `personresponsiblename` | `"personresponsiblename" ILIKE '%name%'` |
| "Projects applied by [person]" / "Applications from [person]" | `zvprj_overview` | `applicantname` | `"applicantname" ILIKE '%name%'` |
| **"Customer projects"** | `zvprj_overview` | `projectprofile` | `= 'C000002'` |
| **"Capex projects"** / "DC and SP Built Capex" | `zvprj_overview` | `projectprofile` | `= 'C000001'` |
| **"Opex projects"** | `zvprj_overview` | `projectprofile` | `= 'C000003'` |
| **"Other capex projects"** | `zvprj_overview` | `projectprofile` | `= 'C000004'` |
| "Active projects" | `zvprj_overview` | `userstatuscode` | `= 'E0010'` |
| "Completed projects" | `zvprj_overview` | `userstatuscode` | `= 'E0018'` |
| "Projects in [Sales Org name]" e.g. "Cloud4C Services" | `zvprj_overview` | `salesorg` | Use value map (e.g., '2010' = Cloud4C Services Pvt) |

**CRITICAL**: "Customer projects" means `projectprofile = 'C000002'` on `zvprj_overview`. It does NOT mean searching `customername` on `zvsdinvdetail`. Always use `projectprofile` for project type queries.

---

## SQL Rules for O2C

1. **Identifier quoting**: Always double-quote schema, tables, columns:
   `"1WAVDY30JV"."zvsdinvdetail"."totalinvoiceamountdc"`
2. **All column names are lowercase** — never use UPPERCASE in identifiers
3. **String search**: Always use `ILIKE '%value%'` for text fields
4. **Project name search**: Use `"zvprj_overview"."projectdescription" ILIKE '%Phoenix%'`
5. **SAP IDs are TEXT**: Wrap in single quotes even if numeric-looking: `'10005'`
6. **Numeric casting**: Fields like `totalinvoiceamountdc` are already `numeric(25,2)` — no cast needed for aggregation
7. **Text fields that look like numbers**: Cast with `::NUMERIC` only if the column type is `text`
8. **Minimal joins**: Do NOT join tables unless you need columns from them. If all needed columns exist on one table, query only that table. For example, `customername`, `billtopartycode`, `totalinvoiceamountdc`, `invoicedate` are all on `zvsdinvdetail` — no need to join `zvprj_overview` unless you need project-specific columns like `projectdescription`.

## CRITICAL: Columns Available Directly on `zvsdinvdetail` (NO JOIN NEEDED)

The following columns exist directly on `zvsdinvdetail`. **NEVER join to `zvprj_overview` just to get these columns** — doing so uses INNER JOIN which silently drops invoice rows that have no matching project, producing incorrect totals:

| Column | Purpose |
|--------|---------|
| `customername` | Customer / company name (use ILIKE for search) |
| `billtopartycode` | Customer code |
| `totalinvoiceamountdc` | Invoice amount |
| `invoicedate` | Invoice date |
| `projectdefinition` | Project ID |
| `invoicenumber` | Invoice number |
| `contractnumber` | Contract reference |
| `projectpersonresponsiblename` | **Person** responsible for the project (human name, e.g., "Sumit Kumar Chowdhary") — DEFAULT for "sales by [person]" queries |
| `projectapplicantname` | **Person** applicant at project level |
| `wbspersonresponsiblename` | **Person** responsible at WBS level |
| `wbsapplicantname` | **Person** applicant at WBS level |

**Rule**: When the question asks about customers, invoice amounts, invoice dates, or a PERSON — query `zvsdinvdetail` alone. Only join `zvprj_overview` when you need columns that are EXCLUSIVELY on `zvprj_overview` (e.g., `projectdescription`, `userstatuscode`, `profitcenter`, `salesorg`).

---

## Example Queries (using correct actual column names)

### 1. Total revenue for a project
```sql
SELECT SUM(s."totalinvoiceamountdc") AS total_revenue
FROM "1WAVDY30JV"."zvsdinvdetail" s
JOIN "1WAVDY30JV"."zvprj_overview" p
  ON s."projectdefinition" = p."projectdefinition"
WHERE p."projectdescription" ILIKE '%Phoenix%';
```

### 2. Total invoice amount for a customer (NO JOIN needed — customername is on zvsdinvdetail)
```sql
SELECT SUM(s."totalinvoiceamountdc") AS total_invoice_amount
FROM "1WAVDY30JV"."zvsdinvdetail" s
WHERE s."customername" ILIKE '%Alibaba Cloud%';
```

### 3. Total invoice amount for a customer in a specific year (NO JOIN needed)
```sql
SELECT SUM(s."totalinvoiceamountdc") AS total_invoice_amount
FROM "1WAVDY30JV"."zvsdinvdetail" s
WHERE s."customername" ILIKE '%Alibaba Cloud%'
  AND EXTRACT(YEAR FROM s."invoicedate") = 2025;
```

### 4. Total sales by a person responsible (NO JOIN needed — person columns are on zvsdinvdetail)
"Sumit Kumar Chowdhary" is a PERSON NAME → use `projectpersonresponsiblename` on `zvsdinvdetail`. NEVER use `personresponsiblename` here (that column does NOT exist on `zvsdinvdetail` — it is on `zvprj_overview`). NEVER use `projectdescription` or `customername` for a human name.
```sql
SELECT SUM(s."totalinvoiceamountdc") AS total_sales
FROM "1WAVDY30JV"."zvsdinvdetail" s
WHERE s."projectpersonresponsiblename" ILIKE '%Sumit Kumar Chowdhary%';
```

### 5. Total invoice amount for a specific year (IMPORTANT: use EXTRACT on invoicedate)
```sql
SELECT SUM(s."totalinvoiceamountdc") AS total_invoice_amount
FROM "1WAVDY30JV"."zvsdinvdetail" s
WHERE EXTRACT(YEAR FROM s."invoicedate") = 2025;
```

### 6. Invoices greater than a threshold
```sql
SELECT
    s."invoicenumber",
    s."customername",
    s."invoicedate",
    s."totalinvoiceamountdc"
FROM "1WAVDY30JV"."zvsdinvdetail" s
WHERE s."totalinvoiceamountdc" > 10000000
ORDER BY s."totalinvoiceamountdc" DESC
LIMIT 100;
```

### 7. Outstanding (unpaid) invoices by customer
```sql
SELECT
    ar."customername",
    COUNT(*) AS open_invoices,
    SUM(ar."totalinvoiceamountdc") AS outstanding_amount
FROM "1WAVDY30JV"."zv_ar_invc_det" ar
WHERE ar."clearingdocument" IS NULL
GROUP BY ar."customername"
ORDER BY outstanding_amount DESC
LIMIT 10;
```

### 8. Full lifecycle: Invoice → AR → Payment status
```sql
SELECT
    s."invoicenumber",
    s."totalinvoiceamountdc" AS invoiced_amount,
    ar."clearingdocument",
    ar."clearingdate",
    p."receivedamtbank_dc" AS amount_paid
FROM "1WAVDY30JV"."zvsdinvdetail" s
JOIN "1WAVDY30JV"."zv_ar_invc_det" ar
  ON s."invoicenumber" = ar."invoicenumber"
LEFT JOIN "1WAVDY30JV"."zv_pay_coll_sum" p
  ON p."refdocument" = ar."accountinginvoicenumber"
WHERE s."projectdefinition" ILIKE '%Phoenix%'
LIMIT 100;
```

### 9. WBS elements for a project (correct columns)
```sql
-- Use projectexternalid to filter by project (NOT projectdefinition)
SELECT w."wbselement", w."wbselementexternalid", w."wbsdescription",
       w."userstatustext", w."cdd"
FROM "1WAVDY30JV"."zvwbs_overview" w
WHERE w."projectexternalid" = 'PRJ001'
LIMIT 1000;
```

### 9b. WBS elements for a project with project name (join to zvprj_overview)
```sql
SELECT w."wbselement", w."wbselementexternalid", w."wbsdescription",
       p."projectdescription"
FROM "1WAVDY30JV"."zvwbs_overview" w
JOIN "1WAVDY30JV"."zvprj_overview" p
  ON w."projectexternalid" = p."projectdefinition"
WHERE p."projectdescription" ILIKE '%P-202%'
LIMIT 1000;
```

### 9c. WBS elements by person (applicant or responsible)
```sql
SELECT w."wbselement", w."wbselementexternalid", w."wbsdescription",
       w."applicantname", w."cdd"
FROM "1WAVDY30JV"."zvwbs_overview" w
WHERE w."applicantname" ILIKE '%Sandipan Mukherjee%'
LIMIT 1000;
```

### 9d. WBS elements for CUSTOMER PROJECTS filtered by project type (CRITICAL PATTERN)
-- "Customer projects" means projectprofile = 'C000002' on zvprj_overview
-- MUST JOIN zvwbs_overview to zvprj_overview to access projectprofile
-- NEVER put projectprofile filter on zvwbs_overview (that column only exists on zvprj_overview!)
```sql
SELECT w."wbselementexternalid", w."wbsdescription",
       p."projectdefinition", p."projectdescription",
       w."cdd", w."userstatustext"
FROM "1WAVDY30JV"."zvwbs_overview" w
JOIN "1WAVDY30JV"."zvprj_overview" p
  ON w."projectexternalid" = p."projectdefinition"
WHERE p."projectprofile" = 'C000002'
ORDER BY w."cdd" ASC NULLS LAST;
```

### 10. Billing plan milestones not yet invoiced
```sql
SELECT
    bp."billingplanno",
    bp."projectdescription",
    bp."billingdate",
    bp."billingplannetvalue"
FROM "1WAVDY30JV"."zvbillplandet" bp
LEFT JOIN "1WAVDY30JV"."zvsdinvdetail" s
  ON bp."documentnumber" = s."contractnumber"
  AND bp."projectdefinition" = s."projectdefinition"
WHERE s."invoicenumber" IS NULL
  AND bp."projectdescription" ILIKE '%Phoenix%';
```

### 10. Quote-to-contract variance
```sql
SELECT
    q."projectdescription",
    q."quotationnumber",
    SUM(q."totalquotationamount") AS quoted_amount,
    SUM(c."totalcontractamount") AS contract_amount,
    SUM(c."totalcontractamount") - SUM(q."totalquotationamount") AS variance
FROM "1WAVDY30JV"."zvquotationdet" q
JOIN "1WAVDY30JV"."zv_contract" c
  ON q."quotationnumber" = c."quotationnumber"
GROUP BY q."projectdescription", q."quotationnumber"
HAVING SUM(c."totalcontractamount") != SUM(q."totalquotationamount");
```

### 11. Projects with their total invoiced vs collected
```sql
SELECT
    p."projectdefinition",
    p."projectdescription",
    SUM(s."totalinvoiceamountdc") AS total_invoiced,
    SUM(pay."receivedamtbank_dc") AS total_collected
FROM "1WAVDY30JV"."zvprj_overview" p
LEFT JOIN "1WAVDY30JV"."zvsdinvdetail" s
  ON p."projectdefinition" = s."projectdefinition"
LEFT JOIN "1WAVDY30JV"."zv_ar_invc_det" ar
  ON s."invoicenumber" = ar."invoicenumber"
LEFT JOIN "1WAVDY30JV"."zv_pay_coll_sum" pay
  ON pay."refdocument" = ar."accountinginvoicenumber"
GROUP BY p."projectdefinition", p."projectdescription"
ORDER BY total_invoiced DESC NULLS LAST;
```

### 12. Pareto analysis: Customers contributing to 80% of invoice value (IMPORTANT analytical pattern)
Uses CTE + window functions. No join needed — all columns are on `zvsdinvdetail`.
**IMPORTANT**: Do NOT add date/year filters unless the user explicitly requests a time period. The example below shows the structural pattern only — adapt filters to match the user's actual question.
```sql
WITH customer_totals AS (
    SELECT
        "billtopartycode",
        "customername",
        SUM("totalinvoiceamountdc") AS total_value
    FROM "1WAVDY30JV"."zvsdinvdetail"
    -- Add WHERE clause ONLY if the user specifies a time period
    GROUP BY "billtopartycode", "customername"
),
customer_ranked AS (
    SELECT
        "billtopartycode",
        "customername",
        total_value,
        SUM(total_value) OVER (ORDER BY total_value DESC) / SUM(total_value) OVER () * 100 AS cumulative_pct
    FROM customer_totals
)
SELECT "billtopartycode", "customername", total_value, cumulative_pct::NUMERIC(5,2)
FROM customer_ranked
WHERE cumulative_pct <= 80
   OR "billtopartycode" = (SELECT "billtopartycode" FROM customer_ranked WHERE cumulative_pct > 80 ORDER BY cumulative_pct LIMIT 1)
ORDER BY total_value DESC;
```
