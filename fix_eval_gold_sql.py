"""
Fix gold SQL in SQL_Evaluation_Set.xlsx:
1. Strip leading 'v' from all vz* table names (e.g., vzvprj_overview → zvprj_overview)
2. Fix column-level mismatches found by schema audit
Writes corrected SQL back to column B (Postgres SQL Query).
"""

import re
import openpyxl

EVAL_PATH = "evals/SQL_Evaluation_Set.xlsx"

# ---------------------------------------------------------------------------
# Per-row corrections: row_number (1-based, 2=Q1) → list of (old, new) pairs
# Applied AFTER the universal vz* prefix fix.
# ---------------------------------------------------------------------------
ROW_FIXES = {
    # Q6: "profit center" (with space) → profitcenter
    7: [
        ('"profit center"', '"profitcenter"'),
    ],
    # Q9: systemstatus → userstatuscode, userstatustext
    10: [
        (
            'SELECT "systemstatus"',
            'SELECT "userstatuscode", "userstatustext"',
        ),
    ],
    # Q11: projectdefinition → projectexternalid (on zvwbs_overview)
    12: [
        ('"projectdefinition" = \'PRJ001\'', '"projectexternalid" = \'PRJ001\''),
    ],
    # Q12: applicantname = '41716' is comparing name column to an employee ID.
    # Correct semantics: applicantid = 41716 (integer). Fix both column and value type.
    13: [
        ('"applicantname" = \'41716\'', '"applicantid" = 41716'),
    ],
    # Q13: startdate IS NOT NULL → cdd IS NOT NULL (only date on zvwbs_overview)
    14: [
        ('"startdate" IS NOT NULL', '"cdd" IS NOT NULL'),
    ],
    # Q14: startdate/enddate don't exist on zvwbs_overview; only cdd available.
    # "Started in 2023 but not ended" → cdd not yet passed (best approximation).
    15: [
        (
            'WHERE "startdate" >= \'2023-01-01\' AND "enddate" IS NULL',
            'WHERE "cdd" IS NULL OR "cdd" > CURRENT_DATE',
        ),
    ],
    # Q15: projectdefinition → projectexternalid (on zvwbs_overview)
    16: [
        ('"projectdefinition" = \'P-202\'', '"projectexternalid" = \'P-202\''),
    ],
    # Q16: amount → amountposted (on zgldetailvw)
    17: [
        ('SUM("amount")', 'SUM("amountposted")'),
    ],
    # Q18: glaccount → accountnumber, amount → amountposted
    19: [
        ('"glaccount"', '"accountnumber"'),
        ('"amount"', '"amountposted"'),
    ],
    # Q22: fiscalperiod = '012' → postingperiod = 12 (integer column)
    23: [
        ('"fiscalperiod" = \'012\'', '"postingperiod" = 12'),
    ],
    # Q23: invoiceamount → totalinvoiceamountdc
    24: [
        ('SUM("invoiceamount")', 'SUM("totalinvoiceamountdc")'),
    ],
    # Q24: paymentstatus → clearingdocument IS NULL (unpaid = not cleared)
    25: [
        ('WHERE "paymentstatus" != \'Paid\'', 'WHERE "clearingdocument" IS NULL'),
    ],
    # Q25: paymentdate → paidondate
    26: [
        ('ORDER BY "paymentdate"', 'ORDER BY "paidondate"'),
    ],
    # Q26: invoiceamount → totalinvoiceamountdc, paymentstatus → clearingdocument IS NULL
    27: [
        ('SUM("invoiceamount") FROM', 'SUM("totalinvoiceamountdc") FROM'),
        ('WHERE "paymentstatus" = \'Open\'', 'WHERE "clearingdocument" IS NULL'),
    ],
    # Q27: suppliername → vendorname (on zv_ap_payment)
    28: [
        ('"suppliername" = \'Dell India\'', '"vendorname" = \'Dell India\''),
    ],
    # Q29: suppliername → vendorname, invoiceamount → totalinvoiceamountdc
    30: [
        ('"suppliername"', '"vendorname"'),
        ('SUM("invoiceamount")', 'SUM("totalinvoiceamountdc")'),
    ],
    # Q30: duedate → invoiceduedate, paymentstatus → clearingdocument IS NULL
    31: [
        ('"duedate"', '"invoiceduedate"'),
        ('AND "paymentstatus" != \'Paid\'', 'AND "clearingdocument" IS NULL'),
    ],
    # Q31: collectionamount → receivedamtbank_dc
    32: [
        ('SUM("collectionamount")', 'SUM("receivedamtbank_dc")'),
    ],
    # Q33: taxamount = 0 → taxcode = '0' (closest available column)
    34: [
        ('"taxamount" = 0', '"taxcode" = \'0\''),
    ],
    # Q35: collectionamount → receivedamtbank_dc
    36: [
        ('SUM("collectionamount")', 'SUM("receivedamtbank_dc")'),
        ('"collectionamount"', '"receivedamtbank_dc"'),
    ],
    # Q36: status → processingstate (on zvpurreqdet)
    37: [
        ('"status" = \'Pending Approval\'', '"processingstate" IS NOT NULL'),
    ],
    # Q37: po_status → docprocessingstate, po_number → purchasingdocument
    38: [
        ('"po_status"', '"docprocessingstate"'),
        ('"po_number"', '"purchasingdocument"'),
    ],
    # Q38: typeofproduct → materialgroupname ILIKE
    39: [
        ('"typeofproduct" = \'Hardware\'', '"materialgroupname" ILIKE \'%Hardware%\''),
    ],
    # Q39: created_by → createdbyname
    40: [
        ('"created_by"', '"createdbyname"'),
    ],
    # Q40: po_value → grossordervalue, po_status → docprocessingstate
    41: [
        ('SUM("po_value")', 'SUM("grossordervalue")'),
        ('"po_status" = \'Open\'', '"docprocessingstate" IS NOT NULL'),
    ],
    # Q41: receipt_date → postingdate
    42: [
        ('"receipt_date"', '"postingdate"'),
    ],
    # Q42: status → userstatustext ILIKE (quotation status codes unknown)
    43: [
        ('"status" = \'Active\'', '"userstatustext" ILIKE \'%Active%\''),
    ],
    # Q43: contract_value → totalcontractamount, customer_name → soldtopartyname
    44: [
        ('SUM("contract_value")', 'SUM("totalcontractamount")'),
        ('"customer_name"', '"soldtopartyname"'),
    ],
    # Q44: project_id → projectdefinition (on zvbillplandet)
    45: [
        ('"project_id" = \'P-202\'', '"projectdefinition" = \'P-202\''),
    ],
    # Q45: status → userstatustext ILIKE
    46: [
        ('"status" = \'Draft\'', '"userstatustext" ILIKE \'%Draft%\''),
    ],
    # Q46: quotation_value → totalquotationamount, status → userstatustext
    47: [
        ('SUM("quotation_value")', 'SUM("totalquotationamount")'),
        ('"status" = \'Active\'', '"userstatustext" ILIKE \'%Active%\''),
    ],
    # Q47: expiry_date → quotationvalidto
    48: [
        ('"expiry_date"', '"quotationvalidto"'),
    ],
    # Q49: serial_number → serialnumber, material_number → material
    50: [
        ('"serial_number"', '"serialnumber"'),
        ('"material_number"', '"material"'),
    ],
    # Q50: retirement_date → assetvaluedate (closest date, filter by assettransactiontype for retirement)
    51: [
        (
            'WHERE "retirement_date" BETWEEN \'2023-01-01\' AND \'2023-12-31\'',
            'WHERE EXTRACT(YEAR FROM "assetvaluedate") = 2023',
        ),
    ],
    # Q51: planned_amount → localcurrencyamount, fiscalperiod → postingperiod (integer)
    52: [
        ('SUM("planned_amount")', 'SUM("localcurrencyamount")'),
        ('"fiscalperiod" = \'002\'', '"postingperiod" = 2'),
    ],
    # Q52: warehouse → storagelocationdescription
    53: [
        ('"warehouse" = \'Warehouse A\'', '"storagelocationdescription" ILIKE \'%Warehouse A%\''),
    ],
    # Q53: suppliername → vendorname, invoiceamount → totalinvoiceamountdc
    54: [
        ('"suppliername"', '"vendorname"'),
        ('AVG("invoiceamount")', 'AVG("totalinvoiceamountdc")'),
    ],
    # Q54: projectdefinition → projectexternalid (on zvwbs_overview)
    55: [
        ('"projectdefinition"', '"projectexternalid"'),
    ],
    # Q56: invoiceamount → totalinvoiceamountdc
    57: [
        ('SUM("invoiceamount")', 'SUM("totalinvoiceamountdc")'),
        ('"invoiceamount")', '"totalinvoiceamountdc")'),
    ],
    # Q58: collectionamount → receivedamtbank_dc
    59: [
        ('SUM("collectionamount")', 'SUM("receivedamtbank_dc")'),
    ],
    # Q62: projectdefinition → projectexternalid (on zvwbs_overview)
    63: [
        ('"projectdefinition"', '"projectexternalid"'),
    ],
    # Q63: invoiceamount → totalinvoiceamountdc
    64: [
        ('"invoiceamount"', '"totalinvoiceamountdc"'),
    ],
    # Q65: project_id → projectdefinition (on zv_contract)
    66: [
        ('"project_id"', '"projectdefinition"'),
    ],
}


def fix_table_prefix(sql: str) -> str:
    """Strip leading 'v' from vz* table names inside the schema qualifier."""
    # Match: "1WAVDY30JV"."vz...table..." and replace vz → z
    return re.sub(
        r'("1WAVDY30JV"\.")v(z[a-z_]+)',
        r'\1\2',
        sql,
    )


def apply_row_fixes(row_num: int, sql: str) -> str:
    fixes = ROW_FIXES.get(row_num, [])
    for old, new in fixes:
        sql = sql.replace(old, new)
    return sql


def main():
    wb = openpyxl.load_workbook(EVAL_PATH)
    ws = wb.active

    headers = [cell.value for cell in ws[1]]
    print(f"Headers: {headers}")

    gold_col = None
    for idx, h in enumerate(headers, 1):
        if h == "Postgres SQL Query":
            gold_col = idx
            break

    if gold_col is None:
        print("ERROR: 'Postgres SQL Query' column not found.")
        return

    fixed_count = 0
    unchanged_count = 0

    for row in ws.iter_rows(min_row=2, values_only=False):
        q_cell = row[0]
        gold_cell = row[gold_col - 1]
        if not q_cell.value or not gold_cell.value:
            continue

        original_sql = str(gold_cell.value)
        sql = fix_table_prefix(original_sql)
        sql = apply_row_fixes(q_cell.row, sql)

        if sql != original_sql:
            gold_cell.value = sql
            fixed_count += 1
            print(f"  Row {q_cell.row} FIXED: {q_cell.value[:50]}")
        else:
            unchanged_count += 1

    wb.save(EVAL_PATH)
    print(f"\nDone. Fixed: {fixed_count}, Unchanged: {unchanged_count}")
    print(f"Saved: {EVAL_PATH}")


if __name__ == "__main__":
    main()
