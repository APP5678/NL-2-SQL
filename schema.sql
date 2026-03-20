
 
SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;
 
SET default_tablespace = '';
 
SET default_table_access_method = heap;
CREATE SCHEMA IF NOT EXISTS "1WAVDY30JV"
    AUTHORIZATION sap_21;
--
-- TOC entry 283 (class 1259 OID 1457552)
-- Name: esh_sr_ltxt; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".esh_sr_ltxt (
    mandt text,
    tdid text NOT NULL,
    tdname text NOT NULL,
    tdobject text NOT NULL,
    tdspras text NOT NULL,
    utimestamp numeric(25,2),
    longtext text
);
 
 
ALTER TABLE "1WAVDY30JV".esh_sr_ltxt OWNER TO postgres;
 
--
-- TOC entry 273 (class 1259 OID 1455531)
-- Name: zassest_det_rep; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zassest_det_rep (
    accountdetermination text,
    accountid text,
    accountnumber text,
    accounttype text,
    amountincompanycodecurrency numeric(25,2),
    amountintransactioncurrency numeric(25,2),
    asset text,
    assetclass text,
    assettransactiontype text,
    assetvaluedate date,
    baseunitofmeasure text,
    businesstransactioncategory text,
    businesstransactiontype text,
    capitalizationdtae date,
    clearingdate date,
    clearingdocument text,
    clearingfiscalyear integer,
    commitmentitem text,
    companycode text NOT NULL,
    companycodecurrency text,
    createddate text,
    createdtimestamp numeric(25,2),
    customer text,
    debitcreditindicator text,
    depreciationperiod integer,
    documentdate date,
    documentnumber text NOT NULL,
    documenttype text,
    fiscalyear integer NOT NULL,
    fiscalyear_invoice integer,
    fmarea text,
    fundedprogram text,
    fundscenter text,
    glaccounttype text,
    glfiscalyear integer,
    gllineitem text NOT NULL,
    gltransactiontype text,
    housebank text,
    invoicereference text,
    itemcategory text,
    legacyassestnumber text,
    mandt text,
    material text,
    offsettingaccount text,
    offsettingaccounttype text,
    ordinarydepreciationstartdate date,
    periodyear integer,
    plant text,
    postingdate date,
    postingkey text,
    postingperiod integer,
    profitcenter text,
    projectdefinition integer,
    refdocitemgroup integer,
    refdoclineitem integer,
    referencedocument text,
    referenceorgunit text,
    referenceprocedure text,
    slalineitemtype integer,
    specialglindicator text,
    subtransaction integer,
    supplier text,
    taxcode text,
    transactioncurrency text,
    transactiontype text,
    transactiontypecategory text,
    transactiontype_pn text,
    transaction_code text,
    translationdate date,
    usefullifeyears integer,
    username text,
    valuedate date,
    wbselement integer,
    wbselementexternal text
);
 
 
ALTER TABLE "1WAVDY30JV".zassest_det_rep OWNER TO postgres;
 
--
-- TOC entry 263 (class 1259 OID 1015966)
-- Name: zbudgavalrpt; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zbudgavalrpt (
    amountlc text,
    amounttc text,
    amounttype text NOT NULL,
    cobjnr text NOT NULL,
    commitmentitem text NOT NULL,
    drcrk text NOT NULL,
    fiscalyear integer NOT NULL,
    fmarea text,
    fundedprogram text NOT NULL,
    fundscenter text NOT NULL,
    ledger text NOT NULL,
    mandt text NOT NULL,
    recordtype text NOT NULL,
    robjnr text NOT NULL,
    rpmax character varying(255) NOT NULL,
    sobjnr text NOT NULL,
    transactioncurrency text NOT NULL,
    version text NOT NULL,
    workflowstatus text NOT NULL
);
 
 
ALTER TABLE "1WAVDY30JV".zbudgavalrpt OWNER TO postgres;
 
--
-- TOC entry 275 (class 1259 OID 1455710)
-- Name: zbudgtplnrpt; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zbudgtplnrpt (
    accountnumber text NOT NULL,
    companycode text NOT NULL,
    controllingarea text,
    co_drcrindicator text,
    glfiscalyear integer NOT NULL,
    itemcategory text,
    mandt text,
    material text NOT NULL,
    network text,
    networkactivity text,
    objectnumber text NOT NULL,
    periodyear integer,
    plancategory text,
    plannedamountcompcurrency numeric(25,2),
    plannedamounttranscurrency numeric(25,2),
    plant text NOT NULL,
    postingdate date,
    pricecompanycurrency numeric(25,2),
    pricetransactioncurrency numeric(25,2),
    profitcenter text NOT NULL,
    projectdefinition integer,
    recordnumber text NOT NULL,
    sendercostcenter text,
    strategy text,
    text text,
    transactioncurrency text,
    username text,
    valuationquantity numeric(25,2),
    valuationunit text,
    wbselement integer
);
 
 
ALTER TABLE "1WAVDY30JV".zbudgtplnrpt OWNER TO postgres;
 
--
-- TOC entry 272 (class 1259 OID 1455466)
-- Name: zfaatpvalview; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zfaatpvalview (
    accountdetermination text,
    assetclass text,
    assetnumber text NOT NULL,
    companycode text NOT NULL,
    datamigrationstatus text,
    depreciationarea integer NOT NULL,
    fiscalyear integer NOT NULL,
    globalcurrency text,
    globalcurrencyamount numeric(25,2),
    isposted text,
    ledger text,
    ledgergroup text,
    lineitemtype integer,
    localcurrency text,
    localcurrencyamount numeric(25,2),
    mandt text,
    movementcategory text,
    postingperiod integer NOT NULL,
    shiftedpostingperiod integer,
    subassetnumber text NOT NULL
);
 
 
ALTER TABLE "1WAVDY30JV".zfaatpvalview OWNER TO postgres;
 
--
-- TOC entry 274 (class 1259 OID 1455591)
-- Name: zgldetailvw; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zgldetailvw (
    accountdetermination text,
    accountid text,
    accountnumber text,
    accounttype text,
    amountincompanycodecurrency numeric(25,2),
    amountintransactioncurrency numeric(25,2),
    amountposted numeric(25,2),
    asset text,
    assetclass text,
    assetvaluedate date,
    assetvaluedate_pn date,
    assignment text,
    baseunitofmeasure text,
    businessplace text,
    businessplacedescription text,
    businesstransactioncategory text,
    businesstransactiontype text,
    chartofaccounts text,
    clearingdate date,
    clearingdocument text,
    clearingfiscalyear integer,
    closingstep integer,
    commitmentitem text,
    companycode text NOT NULL,
    companycodecurrency text,
    completeretirement text,
    controllingarea text,
    costcenter text,
    createddate text,
    createdtimestamp numeric(25,2),
    customer text,
    debitcreditindicator text,
    documentdate date,
    documentnumber text NOT NULL,
    documenttype text,
    fiscalyear integer NOT NULL,
    fiscalyearvariant text,
    fiscalyear_invoice integer,
    fmarea text,
    functionalarea text,
    fundedprogram text,
    fundscenter text,
    glaccounttype text,
    glfiscalyear integer,
    gllineitem text NOT NULL,
    gltransactiontype text,
    housebank text,
    invoicereference text,
    invoicerefitem integer,
    isreversed text,
    isreversing text,
    istruereversal text,
    itemcategory text,
    mandt text,
    material text,
    network text,
    networkactivity text,
    offsettingaccount text,
    offsettingaccounttype text,
    openitemmanagement text,
    operatingconcern text,
    partnerasset text,
    partnersubnumber text,
    percentagerate numeric(25,2),
    periodyear integer,
    plant text,
    postingdate date,
    postingkey text,
    postingperiod integer,
    profitabilitysegment text,
    profitcenter text,
    profitcenterdescription text,
    profitsegtype text,
    projectdefinition integer,
    purchasingdocument text,
    purchasingitem integer,
    quantity numeric(25,2),
    refdoclineitem integer,
    referencedocument text,
    referenceorgunit text,
    referenceprocedure text,
    reversalrefitem integer,
    reversalrefno text,
    reversalreftrans text,
    salesorder text,
    salesorderitem integer,
    slalineitemtype integer,
    specialglindicator text,
    subnumber text,
    supplier text,
    taxcode text,
    taxcountry text,
    text text,
    transactioncurrency text,
    transactiontype text,
    translationdate date,
    username text,
    valuedate date,
    wbselement integer
);
 
 
ALTER TABLE "1WAVDY30JV".zgldetailvw OWNER TO postgres;
 
--
-- TOC entry 279 (class 1259 OID 1457424)
-- Name: zmm_invc_det; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zmm_invc_det (
    amount numeric(25,2),
    baselinepaymentdate date,
    businessplace text,
    companycode text,
    companycodedescription text,
    createdbyname text,
    currency text,
    debitcreditindicator text,
    documentdate date,
    documenttype text,
    entrydate date,
    fiscalyear integer,
    hsnsaccode text,
    invoicedocumentno text NOT NULL,
    invoiceitem integer NOT NULL,
    invoicepartyaccountgroup text,
    invoicepartyname text,
    invoicingparty text,
    item integer,
    mandt text,
    orderunit text,
    plant text,
    plantdescription text,
    postingdate date,
    purchasingdocument text,
    quantity numeric(25,2),
    reference text,
    taxcode text,
    timeofentry time without time zone,
    username text,
    valueaddedtaxamount numeric(25,2)
);
 
 
ALTER TABLE "1WAVDY30JV".zmm_invc_det OWNER TO postgres;
 
--
-- TOC entry 356 (class 1259 OID 5160485)
-- Name: zvbillplandet; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zvbillplandet (
    billingdate date,
    billingfrom date,
    billingplanfrequency text,
    billingplanfrequencydesc text,
    billingplanitemno integer NOT NULL,
    billingplannetvalue numeric(25,2),
    billingplanno text NOT NULL,
    billingplantypecode text,
    billingplantypedescription text,
    billingto date,
    billing_invccreationinadvance text,
    contractenddate date,
    contractstartdate date,
    createdondate date,
    createdontime time without time zone,
    documentitemno integer NOT NULL,
    documentnumber text NOT NULL,
    documenttype text,
    itemcategorycode text,
    itemcategorytext text,
    mandt text,
    materialdescription text,
    materialnumber text,
    plant text,
    plantdescription text,
    projectdefinition text,
    projectdescription text,
    service text,
    soldtopartyid text,
    soldtopartyname text
);
 
 
ALTER TABLE "1WAVDY30JV".zvbillplandet OWNER TO postgres;
 
--
-- TOC entry 289 (class 1259 OID 1458013)
-- Name: zvprj_overview; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zvprj_overview (
    accountingcontactpersonname text,
    accountingcontactpersonnumber text,
    applicantid integer,
    applicantname text,
    companycode text,
    controllingarea text,
    craeditteamapproveddate date,
    creaditteamapprovedtime time without time zone,
    createdby text,
    createdon date,
    customergruopcode text,
    customergruopdescription text,
    customername text,
    customernumber text,
    distributionchannel text,
    division text,
    enddate date,
    functionalarea text,
    functionalareadescription text,
    mandt text,
    masterproject text,
    personresponsibleid integer,
    personresponsiblename text,
    plant text,
    plantdescription text,
    profitcenter text,
    profitcenterdescription text,
    projectcurrency text,
    projectdefinition text NOT NULL,
    projectdescription text,
    projectinternalnumber integer,
    projectprofile text,
    projectprofiletext text,
    regionalmanagernumber text,
    salesorg text,
    startdate date NOT NULL,
    technicalcontactpersonname text,
    technicalcontactpersonnumber text,
    updatedon date,
    updatedtimestamp numeric(25,2) NOT NULL,
    userstatuscode text,
    userstatustext text,
    zohocrmid text
);
 
 
ALTER TABLE "1WAVDY30JV".zvprj_overview OWNER TO postgres;
 
--
-- TOC entry 281 (class 1259 OID 1457525)
-- Name: zvpurreqdet; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zvpurreqdet (
    acctassignmentcat text,
    batch text,
    changedon date,
    closed text,
    createdby text,
    createdbyname text,
    currency text,
    deliverydate date,
    desiredvendor text,
    desiredvendoraccountgroup text,
    desiredvendorname text,
    documenttype text,
    fixedvendor text,
    fixedvendoraccountgroup text,
    fixedvendorname text,
    itemcategory text,
    itemlongtext text,
    mandt text,
    material text,
    materialdescription text,
    materialgroup text,
    materialgroupname text,
    materiallongtext text,
    materialtype text,
    orderunit text,
    plant text,
    plantdescription text,
    priceunit numeric(25,2),
    processingstate text,
    purchasegroupdescription text,
    purchaseorder text,
    purchaseorderitem integer,
    purchaseorg text,
    purchaseorgdescription text,
    purchaserequisition text NOT NULL,
    purchasinggroup text,
    quantityordered numeric(25,2),
    quantityrequested numeric(25,2),
    releasedate date,
    requisitiondate date,
    requisitionitem integer NOT NULL,
    storagelocation text,
    storagelocationdesc text,
    unitofmeasure text,
    valuationprice numeric(25,2),
    wbselementid text
);
 
 
ALTER TABLE "1WAVDY30JV".zvpurreqdet OWNER TO postgres;
 
--
-- TOC entry 285 (class 1259 OID 1457925)
-- Name: zvquotationdet; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zvquotationdet (
    acceptancedate date,
    billingtoparty text,
    contractenddate date,
    contractstartdate date,
    createdby text,
    createdon date,
    createdondate date,
    createdontime time without time zone,
    customergroupcode text,
    customergroupdescrption text,
    customername text,
    customernumber text,
    customerreference text,
    customerreferencedate date,
    description text,
    documentcurrency text,
    functionalarea text,
    functionalareadescription text,
    grossvalue numeric(25,2),
    installationdate date,
    itemcategory text,
    itemcategorydescription text,
    mandt text,
    material text,
    materialgroup1 text,
    materialgroup1text text,
    materialgroup2 text,
    materialgroup2text text,
    materialgroup3 text,
    materialgroup3text text,
    materialgroup4 text,
    materialgroup4text text,
    materialgroupcode text,
    materialgroupdescription text,
    materialtype text,
    materialtypecode text,
    materialtypedescription text,
    myshiftticketid text,
    payer text,
    pnlprofitmargin integer,
    profitcenter text,
    profitcenterdescrption text,
    projectapplicantid integer,
    projectapplicantname text,
    projectcreatedby text,
    projectcreatedon date,
    projectdefinition text,
    projectdescription text,
    projectpersonresponsibleid integer,
    projectpersonresponsiblename text,
    quantity numeric(25,2),
    quotationapproveddate date,
    quotationitem integer NOT NULL,
    quotationnumber text NOT NULL,
    quotationvalidfrom date,
    quotationvalidto date,
    salesgroup text,
    salesgroupdescription text,
    salesoffice text,
    salesofficedescription text,
    totalquotationamount numeric(25,2),
    userstatuscode text,
    userstatustext text,
    wbsapplicantid integer,
    wbsapplicantname text,
    wbscdd date,
    wbsdescription text,
    wbselement integer,
    wbselementexternal text,
    wbspersonresponsibleid integer,
    wbspersonresponsiblename text,
    wbsuserstatuscode text,
    wbsuserstatustext text,
    rejectionreason text,
    rejectionreasontext text,
    billtopartyfullname text
);
 
 
ALTER TABLE "1WAVDY30JV".zvquotationdet OWNER TO postgres;
 
--
-- TOC entry 284 (class 1259 OID 1457856)
-- Name: zvsdinvdetail; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zvsdinvdetail (
    accountingdocumentnumber text,
    accountingdocumenttype text,
    accountinglineitem text,
    assignment text,
    baselinedate date,
    billingplanfrequency text,
    billingplanfrequencydesc text,
    billingstatus text,
    billingstatusdescription text,
    billingtype text,
    billingtypedescription text,
    billtopartycode text,
    billtopartyfullname text,
    businessplace text,
    contractitem integer,
    contractnumber text,
    createdby text,
    createdondate date,
    createdontime time without time zone,
    creditnotenumber text,
    creditperiod numeric(25,2),
    customergroup2 text,
    customername text,
    customernumber text,
    customerreferencenumber text,
    debitnotenumber text,
    documentcurrency text,
    firstcreditnotenumber text,
    firstinvoicedate text,
    invoiceamount numeric(25,2),
    invoicedate date,
    invoiceduedate date,
    invoicefrom date,
    invoiceitemno integer NOT NULL,
    invoicenumber text NOT NULL,
    invoicereference text,
    invoiceto text,
    irnnumber text,
    itemcategory text,
    itemcategorydescription text,
    mandt text,
    material text,
    materialdescription text,
    pannumber text,
    paymentterm text,
    paymenttermsdescription text,
    plant text,
    plantdescription text,
    profitcenter text,
    profitcenterdescription text,
    projectapplicantid integer,
    projectapplicantname text,
    projectcreatedon date,
    projectdefinition text,
    projectdescription text,
    projectfunctionalarea text,
    projectfunctionalareadesc text,
    projectpersonresponsibleid integer,
    projectpersonresponsiblename text,
    quantity numeric(25,2),
    reference text,
    text text,
    totalinvoiceamountdc numeric(25,2),
    totaltaxamountdc numeric(25,2),
    wbsapplicantid integer,
    wbsapplicantname text,
    wbspersonresponsibleid integer,
    wbspersonresponsiblename text,
    wbsuserstatuscode text,
    wbsuserstatustext text,
    creditmemo_from date,
    creditmemo_to date,
    invoice_to date,
    invoice_from date
);
 
 
ALTER TABLE "1WAVDY30JV".zvsdinvdetail OWNER TO postgres;
 
--
-- TOC entry 286 (class 1259 OID 1457970)
-- Name: zvwbs_overview; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zvwbs_overview (
    applicantid integer,
    applicantname text,
    cdd date,
    mandt text,
    myshiftticketid text,
    personresponsibleid integer,
    personresponsiblename text,
    priority text,
    prioritytext text,
    projectexternalid text,
    projectinternalid integer,
    projecttype text,
    projecttypetext text,
    userstatuscode text,
    userstatustext text,
    wbsdescription text,
    wbselement integer NOT NULL,
    wbselementexternalid text NOT NULL
);
 
 
ALTER TABLE "1WAVDY30JV".zvwbs_overview OWNER TO postgres;
 
--
-- TOC entry 280 (class 1259 OID 1457475)
-- Name: zv_ap_invc_det; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_ap_invc_det (
    account text,
    accountinginvoicenumber text NOT NULL,
    accounttype text,
    assignment text,
    bankaccountnumber text,
    baselinedate date,
    businessplace text,
    businessplacedescription text,
    clearingdate date,
    clearingdocument text,
    companycode text NOT NULL,
    createdby text,
    createddate text,
    creditdays numeric(25,2),
    creditperiod text,
    debitcreditindicator text,
    documentcurrency text,
    documentdate date,
    documentyear integer NOT NULL,
    emailid text,
    exchangerate numeric(25,2),
    functionalarea text,
    glaccountdescription text,
    glaccounttype text,
    gstnumber text,
    hsnsac text,
    ifsccode text,
    invoicedate date,
    invoicedocumenttype text,
    invoiceduedate date,
    itemcategory text,
    itemno text NOT NULL,
    legalentity text,
    legalform text,
    longtext text,
    lv_textname text,
    mandt text,
    mobilenumber text,
    offsettingaccount text,
    pannumber text,
    plant text,
    plantdescription text,
    postingkey text,
    profitcenter text,
    profitcenterdescription text,
    purchasedocumentnumbe text,
    purchasingdocumentdate date,
    reference text,
    referencedocument text,
    referencedocumentitem integer,
    referenceprocedure text,
    specialglindicator text,
    taxcode text,
    taxcodedescription text,
    text text,
    "timestamp" numeric(25,2),
    totalinvoiceamountdc numeric(25,2),
    totalinvoiceamountlc numeric(25,2),
    transactionn text,
    translationdate date,
    vendorname text,
    vendornumber text,
    wbselement text,
    wbselementinternal integer,
    withholdingtaxcode text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_ap_invc_det OWNER TO postgres;
 
--
-- TOC entry 276 (class 1259 OID 1456107)
-- Name: zv_ap_payment; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_ap_payment (
    accountnumber text,
    accounttype text,
    assignment text,
    bankaccountid text,
    bankaccountnumber text,
    bankname text,
    clearingdate date,
    clearingdocumentnumber text,
    clearingfiscalyear integer,
    companycode text NOT NULL,
    companycodecurrency text,
    createddate text,
    currencyconversionrate numeric(25,2),
    documentcurrency text,
    documentdate date,
    documentnumber text NOT NULL,
    documenttype text,
    documentyear integer NOT NULL,
    fiscalyearvariant text,
    functionalarea text,
    glaccttype text,
    housebank text,
    invoicereference text,
    invoicereferenceitem integer,
    invoicerefyear integer,
    itemcategory text,
    itemno text NOT NULL,
    mandt text,
    netduedate date,
    offsettingaccount text,
    offsettingaccounttype text,
    paidondate date,
    paymentmode text,
    paymentmode1 text,
    postingkey text,
    postingperiod integer,
    profitcenter text,
    profitcenterdescription text,
    receivedamtbank_dc numeric(25,2),
    receivedamtbank_lc numeric(25,2),
    reference text,
    referencedoclineitem integer,
    referencedocument text,
    referenceprocedure text,
    specialglindicator text,
    taxcode text,
    taxcodedescription text,
    text text,
    "timestamp" numeric(25,2),
    transactionkey text,
    translationdate date,
    username text,
    valuedate date,
    vendorname text,
    vendorno text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_ap_payment OWNER TO postgres;
 
--
-- TOC entry 349 (class 1259 OID 4454534)
-- Name: zv_ar_invc_det; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_ar_invc_det (
    account text,
    accountinginvoicenumber text NOT NULL,
    accountmanagerid integer,
    accountmanagername text,
    accounttype text,
    assignment text,
    baselinedate date,
    billingplanfrequency text,
    billingplanfrequencydesc text,
    billingstatus text,
    billingstatusdescription text,
    billingtype text,
    billingtypedescription text,
    billing_invccreationinadvance text,
    billitopartystatecode text,
    billtopartycode text,
    billtopartyfullname text,
    billtopartystatename text,
    businessplace text,
    businessplacedescription text,
    clearingdate date,
    clearingdocument text,
    companycode text NOT NULL,
    contractcustomerreference text,
    contractcustomerreferencedate date,
    contractitemnumber integer,
    contractnumber text,
    createdby text,
    createddate date,
    createdtimestamp numeric(25,2),
    creditdays numeric(25,2),
    creditmemo_from date,
    creditmemo_to date,
    creditnotetext text,
    creditperiod text,
    currencyaspercontract text,
    customer text,
    customername text,
    customerprojectid text,
    customerreference text,
    debitcredit text,
    documentcurrency text,
    documentdate date,
    documentyear integer NOT NULL,
    exchangerate numeric(25,2),
    firstcreditnotenumber text,
    functionalarea text,
    glaccounttype text,
    gllineitem text NOT NULL,
    gstnumber text,
    invoicedate date,
    invoicedocumenttype text,
    invoiceduedate date,
    invoicefrom date,
    invoiceitemno integer,
    invoicenumber text,
    invoicereference text,
    invoiceto text,
    invoice_from date,
    invoice_to date,
    irnnumber text,
    itemcategory text,
    itemcategorydescription text,
    lastchangedatetime numeric(25,2),
    mandt text,
    material text,
    materialdescription text,
    offsettingaccount text,
    pannumber text,
    plant text,
    plantdescription text,
    postingdate date,
    postingkey text,
    profitcenter text,
    profitcenterdescription text,
    projectdefinition text,
    projectdescription text,
    quotationitem integer,
    quotationnumber text,
    reasonforcreditnotecode text,
    refdoclineitem integer,
    reference text,
    referencedocument text,
    referenceprocedure text,
    salesrmid integer,
    salesrmname text,
    specialglindicator text,
    taxcode text,
    taxcodedescription text,
    text text,
    "timestamp" numeric(25,2),
    totalcontractamount numeric(25,2),
    totalinvoiceamountdc numeric(25,2),
    totalinvoiceamountlc numeric(25,2),
    transactiontype text,
    translationdate date,
    typeofcontract text,
    wbselement text,
    wbselementexternalid text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_ar_invc_det OWNER TO postgres;
 
--
-- TOC entry 287 (class 1259 OID 1457990)
-- Name: zv_contract; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_contract (
    acceptancedate date,
    billtoparty text,
    billtopartyfullname text,
    cdd date,
    contractcustomerreference text,
    contractcustomerreferencedate date,
    contractenddate date,
    contractitemnumber integer NOT NULL,
    contractnumber text NOT NULL,
    contractsigneddate date,
    contractstartdate date,
    createdondate date,
    createdontime time without time zone,
    currencyconversionamount text,
    currencyconversionrate numeric(25,2),
    customeracceptancedate date,
    customerrefdate date,
    dateofcancdocument date,
    deactivationdate date,
    documentcurrency text,
    documenttype text,
    effectivedeactivationdate date,
    firstinvoiceamount numeric(25,2),
    firstinvoicedate text,
    firstinvoicenumber text,
    functionalarea text,
    functionalareatext text,
    implticketid text,
    installationdate date,
    itemcategorydescription text,
    mandt text,
    materialdescription text,
    plant text,
    plantdescription text,
    pnlprofitmargin integer,
    priorityid text,
    prioritytext text,
    profitcenter text,
    profitcenterdescription text,
    projectapplicantid integer,
    projectapplicantname text,
    projectcreatedby text,
    projectcreatedon date,
    projectcurrency text,
    projectdefinition text,
    projectdescription text,
    projectpersonresponsibleid integer,
    projectpersonresponsiblename text,
    projecttype text,
    projecttypetext text,
    projectuserstatuscode text,
    projectuserstatustext text,
    quotationcreatedby text,
    quotationcreatedon date,
    quotationcustomerreference text,
    quotationitem integer,
    quotationnumber text,
    quotationuserstatuscode text,
    quotationuserstatustext text,
    reasonfordeactivation text,
    referencemastercontractnum text,
    reqcancellatdate date,
    salesgroupid text,
    salesgroupname text,
    salesofficedescription text,
    salesofficeid text,
    salesorganization text,
    service text,
    servicedelevireddate date,
    soldtopartyid text,
    soldtopartyname text,
    totalbillingactual text,
    totalbillingplan text,
    totalcontractamount numeric(25,2),
    typeofcontract text,
    userstatuscode text,
    userstatustext text,
    wbsapplicantid integer,
    wbsapplicantname text,
    wbsdescription text,
    wbselement integer,
    wbselementexternal text,
    wbspersonrespid integer,
    wbspersonresponsiblename text,
    wbsuserstatuscode text,
    wbsuserstatustext text,
    reasonfordeactivationtext text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_contract OWNER TO postgres;
 
--
-- TOC entry 282 (class 1259 OID 1457532)
-- Name: zv_goods_receipt; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_goods_receipt (
    amountinlocalcurrency numeric(25,2),
    baseuom text,
    batch text,
    companycode text,
    companycodedescription text,
    controllingarea text,
    costcenter text,
    createdbyname text,
    currency text,
    customer text,
    customeraccountgroup text,
    customername text,
    debitcreditindicator text,
    deliverycompleted text,
    deliverynote text,
    destinationwbs integer,
    documentheadertext text,
    entrydate date,
    entrytime time without time zone,
    invoicedate date,
    invoicenumber text,
    item integer,
    mandt text,
    matdoc2 text,
    matdocitem2 integer,
    matdocyear2 integer,
    material text,
    materialdescription text,
    materialdocitem integer NOT NULL,
    materialdocument text NOT NULL,
    materialdocyear integer NOT NULL,
    materiallongtext text,
    materialtype text,
    movementtype text,
    network text,
    plant text,
    plantdescription text,
    postingdate date,
    profitcenter text,
    purchaseorder text,
    purchaseorderitem integer,
    quantity numeric(25,2),
    refdocitem integer,
    refdocument text,
    salesorder text,
    salesorderitem integer,
    storagelocation text,
    storagelocationdescription text,
    supplier text,
    supplieraccgrpdesc text,
    supplieraccountgroup text,
    suppliername text,
    unitmaterialprice text,
    unloadingpoint text,
    username text,
    wbselement text,
    wbselement2 text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_goods_receipt OWNER TO postgres;
 
--
-- TOC entry 278 (class 1259 OID 1457416)
-- Name: zv_matdoc_ser; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_matdoc_ser (
    createddate date,
    equipment text,
    mandt text,
    material text,
    materialdescrption text,
    materialdocitem integer NOT NULL,
    materialdocument text NOT NULL,
    materialdocyear integer NOT NULL,
    objectcounters text NOT NULL,
    objectlist text,
    serialnumber text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_matdoc_ser OWNER TO postgres;
 
--
-- TOC entry 288 (class 1259 OID 1458005)
-- Name: zv_pay_coll_sum; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_pay_coll_sum (
    account text,
    accountassignment text,
    accounttype text,
    assignment text,
    bankaccountid text,
    bankaccountnumber text,
    bankname text,
    chartofaccounts text,
    clearingdate date,
    clearingdocumentnumber text,
    clearingyear integer,
    companycode text NOT NULL,
    companycodecurrency text,
    costcenter text,
    createddate text,
    createdtimestamp numeric(25,2),
    currencyconversionrate numeric(25,2),
    customerfullname text,
    customername text,
    customerno text,
    debitcreditind text,
    documentcurrency text,
    documentdate date,
    documentitemnumber text NOT NULL,
    documentnumber text NOT NULL,
    documenttype text,
    documentyear integer NOT NULL,
    fiscalyearvariant text,
    functionalarea text,
    glaccttype text,
    gltransactiontype text,
    housebank text,
    invoicereference text,
    invoicerefitem integer,
    invoicerefyear integer,
    isreversed text,
    isreversing text,
    istruereversal text,
    lastchangedatetime numeric(25,2),
    lineitemtype text,
    mandt text,
    netduedate date,
    objectclass text,
    offsettingaccount text,
    offsettingaccttype text,
    paidondate date,
    paymentmode text,
    paymentmode1 text,
    postingkey text,
    postingperiod integer,
    profitcenter text,
    receivedamtbank_dc numeric(25,2),
    receivedamtbank_lc numeric(25,2),
    refdocitem integer,
    refdocument text,
    reference text,
    refprocedure text,
    reversalrefdoc text,
    reversalrefitem integer,
    specialglind text,
    taxcode text,
    taxcountry text,
    text text,
    transactiontype text,
    translationdate date,
    username text,
    valuedate date
);
 
 
ALTER TABLE "1WAVDY30JV".zv_pay_coll_sum OWNER TO postgres;
 
--
-- TOC entry 277 (class 1259 OID 1457315)
-- Name: zv_purch_order; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".zv_purch_order (
    acctassignmentcat text,
    changedon date,
    companycode text,
    companycodedescription text,
    createdby text,
    createdbyname text,
    createdon date,
    currency text,
    deletionindicator text,
    deliverycompleted text,
    docprocessingstate text,
    documentdate date,
    grossordervalue numeric(25,2),
    item integer NOT NULL,
    mandt text,
    material text,
    materialdescription text,
    materialgroup text,
    materialgroupname text,
    materialtypecode text,
    netorderprice numeric(25,2),
    netordervalue numeric(25,2),
    orderquantity numeric(25,2),
    orderunit text,
    plant text,
    plantdescription text,
    poitemdeliverydate date,
    priceunit numeric(25,2),
    purchaseorganization text,
    purchaseorgdescription text,
    purchaserequisition text,
    purchasingdoctype text,
    purchasingdocument text NOT NULL,
    purchasinggroup text,
    purchasinggroupdescription text,
    requisitionitem integer,
    storagelocation text,
    storagelocationdescription text,
    supplier text,
    supplieraccountgroup text,
    suppliername text,
    taxcode text,
    wbselementid text
);
 
 
ALTER TABLE "1WAVDY30JV".zv_purch_order OWNER TO postgres;
 
--
-- TOC entry 260 (class 1259 OID 1006676)
-- Name: businessplace; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".businessplace (
    "business place" text,
    description text
);
 
 
ALTER TABLE "1WAVDY30JV".businessplace OWNER TO postgres;
 
--
-- TOC entry 261 (class 1259 OID 1006702)
-- Name: functionalarea; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".functionalarea (
    "functional area" text,
    description text
);
 
 
ALTER TABLE "1WAVDY30JV".functionalarea OWNER TO postgres;
 
--
-- TOC entry 270 (class 1259 OID 1430289)
-- Name: matdoc; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
CREATE EXTENSION IF NOT EXISTS citext SCHEMA public;
CREATE TABLE "1WAVDY30JV".matdoc (
    mjahr character varying(255) NOT NULL,
    mandt text NOT NULL,
    matnr text NOT NULL,
    mblnr text,
    lgort text,
    werks text,
    cpudt public.citext,
    cputm time without time zone,
    gjahr character varying(255)
);
 
 
ALTER TABLE "1WAVDY30JV".matdoc OWNER TO postgres;
 
--
-- TOC entry 262 (class 1259 OID 1006769)
-- Name: plant100cc; Type: TABLE; Schema: 1WAVDY30JV; Owner: postgres
--
 
CREATE TABLE "1WAVDY30JV".plant100cc (
    plant text,
    "name 1" text
);
 
 
ALTER TABLE "1WAVDY30JV".plant100cc OWNER TO sap_21;
 
--
-- TOC entry 3825 (class 2606 OID 1457558)
-- Name: esh_sr_ltxt esh_sr_ltxt_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".esh_sr_ltxt
    ADD CONSTRAINT esh_sr_ltxt_pkey PRIMARY KEY (tdid, tdname, tdobject, tdspras);
 
 
--
-- TOC entry 3801 (class 2606 OID 1430295)
-- Name: matdoc matdoc_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".matdoc
    ADD CONSTRAINT matdoc_pkey PRIMARY KEY (mjahr, mandt, matnr);
 
 
--
-- TOC entry 3805 (class 2606 OID 2176891)
-- Name: zassest_det_rep zassest_det_rep_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zassest_det_rep
    ADD CONSTRAINT zassest_det_rep_pkey PRIMARY KEY (documentnumber, fiscalyear, gllineitem);
 
 
--
-- TOC entry 3799 (class 2606 OID 3279859)
-- Name: zbudgavalrpt zbudgavalrpt_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zbudgavalrpt
    ADD CONSTRAINT zbudgavalrpt_pkey PRIMARY KEY (amounttype, cobjnr, commitmentitem, drcrk, fiscalyear, fundedprogram, fundscenter, ledger, mandt, recordtype, robjnr, rpmax, sobjnr, transactioncurrency, version, workflowstatus);
 
 
--
-- TOC entry 3809 (class 2606 OID 3279336)
-- Name: zbudgtplnrpt zbudgtplnrpt_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zbudgtplnrpt
    ADD CONSTRAINT zbudgtplnrpt_pkey PRIMARY KEY (accountnumber, companycode, glfiscalyear, material, objectnumber, plant, profitcenter, recordnumber);
 
 
--
-- TOC entry 3803 (class 2606 OID 1455472)
-- Name: zfaatpvalview zfaatpvalview_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zfaatpvalview
    ADD CONSTRAINT zfaatpvalview_pkey PRIMARY KEY (assetnumber, companycode, depreciationarea, fiscalyear, postingperiod, subassetnumber);
 
 
--
-- TOC entry 3807 (class 2606 OID 1455597)
-- Name: zgldetailvw zgldetailvw_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zgldetailvw
    ADD CONSTRAINT zgldetailvw_pkey PRIMARY KEY (companycode, documentnumber, fiscalyear, gllineitem);
 
 
--
-- TOC entry 3817 (class 2606 OID 1457430)
-- Name: zmm_invc_det zmm_invc_det_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zmm_invc_det
    ADD CONSTRAINT zmm_invc_det_pkey PRIMARY KEY (invoicedocumentno, invoiceitem);
 
 
--
-- TOC entry 3819 (class 2606 OID 1457485)
-- Name: zv_ap_invc_det zv_ap_invc_det_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_ap_invc_det
    ADD CONSTRAINT zv_ap_invc_det_pkey PRIMARY KEY (accountinginvoicenumber, companycode, documentyear, itemno);
 
 
--
-- TOC entry 3811 (class 2606 OID 1456113)
-- Name: zv_ap_payment zv_ap_payment_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_ap_payment
    ADD CONSTRAINT zv_ap_payment_pkey PRIMARY KEY (companycode, documentnumber, documentyear, itemno);
 
 
--
-- TOC entry 3839 (class 2606 OID 4454540)
-- Name: zv_ar_invc_det zv_ar_invc_det_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_ar_invc_det
    ADD CONSTRAINT zv_ar_invc_det_pkey PRIMARY KEY (accountinginvoicenumber, companycode, documentyear, gllineitem);
 
 
--
-- TOC entry 3833 (class 2606 OID 1457996)
-- Name: zv_contract zv_contract_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_contract
    ADD CONSTRAINT zv_contract_pkey PRIMARY KEY (contractitemnumber, contractnumber);
 
 
--
-- TOC entry 3823 (class 2606 OID 1457538)
-- Name: zv_goods_receipt zv_goods_receipt_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_goods_receipt
    ADD CONSTRAINT zv_goods_receipt_pkey PRIMARY KEY (materialdocitem, materialdocument, materialdocyear);
 
 
--
-- TOC entry 3815 (class 2606 OID 1457422)
-- Name: zv_matdoc_ser zv_matdoc_ser_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_matdoc_ser
    ADD CONSTRAINT zv_matdoc_ser_pkey PRIMARY KEY (materialdocitem, materialdocument, materialdocyear, objectcounters);
 
 
--
-- TOC entry 3835 (class 2606 OID 1458011)
-- Name: zv_pay_coll_sum zv_pay_coll_sum_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_pay_coll_sum
    ADD CONSTRAINT zv_pay_coll_sum_pkey PRIMARY KEY (companycode, documentitemnumber, documentnumber, documentyear);
 
 
--
-- TOC entry 3813 (class 2606 OID 1457321)
-- Name: zv_purch_order zv_purch_order_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zv_purch_order
    ADD CONSTRAINT zv_purch_order_pkey PRIMARY KEY (item, purchasingdocument);
 
 
--
-- TOC entry 3841 (class 2606 OID 5160491)
-- Name: zvbillplandet zvbillplandet_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zvbillplandet
    ADD CONSTRAINT zvbillplandet_pkey PRIMARY KEY (billingplanitemno, billingplanno, documentitemno, documentnumber);
 
 
--
-- TOC entry 3837 (class 2606 OID 2182731)
-- Name: zvprj_overview zvprj_overview_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zvprj_overview
    ADD CONSTRAINT zvprj_overview_pkey PRIMARY KEY (projectdefinition);
 
 
--
-- TOC entry 3821 (class 2606 OID 1457531)
-- Name: zvpurreqdet zvpurreqdet_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zvpurreqdet
    ADD CONSTRAINT zvpurreqdet_pkey PRIMARY KEY (purchaserequisition, requisitionitem);
 
 
--
-- TOC entry 3829 (class 2606 OID 1457931)
-- Name: zvquotationdet zvquotationdet_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zvquotationdet
    ADD CONSTRAINT zvquotationdet_pkey PRIMARY KEY (quotationitem, quotationnumber);
 
 
--
-- TOC entry 3827 (class 2606 OID 1457862)
-- Name: zvsdinvdetail zvsdinvdetail_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zvsdinvdetail
    ADD CONSTRAINT zvsdinvdetail_pkey PRIMARY KEY (invoiceitemno, invoicenumber);
 
 
--
-- TOC entry 3831 (class 2606 OID 1457976)
-- Name: zvwbs_overview zvwbs_overview_pkey; Type: CONSTRAINT; Schema: 1WAVDY30JV; Owner: postgres
--
 
ALTER TABLE ONLY "1WAVDY30JV".zvwbs_overview
    ADD CONSTRAINT zvwbs_overview_pkey PRIMARY KEY (wbselement, wbselementexternalid);
 