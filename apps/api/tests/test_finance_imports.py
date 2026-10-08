"""API tests for staged CSV imports, deterministic summaries, and tenant boundaries."""

from collections.abc import Iterator
from datetime import date
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from finpilot.config import Settings
from finpilot.finance_schemas import SourceType
from finpilot.main import create_app
from finpilot.models import Base
from finpilot.services.imports import parse_csv_rows

ORIGIN = "http://localhost:3000"


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    app = create_app(
        Settings(database_url="sqlite+pysqlite:///:memory:", cookie_secure=False), engine=engine
    )
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def create_account(client: TestClient, email: str, workspace: str) -> tuple[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        headers={"Origin": ORIGIN},
        json={"email": email, "password": "correct-horse-battery", "organization_name": workspace},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload["memberships"][0]["organization"]["id"], payload["csrf_token"]


def make_sample_xlsx() -> bytes:
    """Create a minimal workbook fixture with a formatted Excel date cell."""

    serial_date = (date(2026, 2, 1) - date(1899, 12, 30)).days
    worksheet = f"""<?xml version="1.0" encoding="UTF-8"?>
    <worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
      <sheetData>
        <row r="1">
          <c r="A1" t="inlineStr"><is><t>date</t></is></c>
          <c r="B1" t="inlineStr"><is><t>description</t></is></c>
          <c r="C1" t="inlineStr"><is><t>amount</t></is></c>
          <c r="D1" t="inlineStr"><is><t>direction</t></is></c>
          <c r="E1" t="inlineStr"><is><t>reference</t></is></c>
        </row>
        <row r="2">
          <c r="A2" s="1"><v>{serial_date}</v></c>
          <c r="B2" t="inlineStr"><is><t>Sample deposit</t></is></c>
          <c r="C2"><v>1234.50</v></c>
          <c r="D2" t="inlineStr"><is><t>credit</t></is></c>
          <c r="E2" t="inlineStr"><is><t>XLSX-1</t></is></c>
        </row>
      </sheetData>
    </worksheet>"""
    content_types = """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
      <Default Extension="xml" ContentType="application/xml"/>
      <Override PartName="/xl/workbook.xml"
        ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
    </Types>"""
    workbook = """<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
      xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
      <sheets><sheet name="Transactions" sheetId="1" r:id="rId1"/></sheets>
    </workbook>"""
    relationships = """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
      <Relationship Id="rId1"
        Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
        Target="worksheets/sheet1.xml"/>
    </Relationships>"""
    styles = """<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
      <numFmts count="0"/><fonts count="1"><font/></fonts><fills count="1"><fill/></fills>
      <borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>
      <cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs>
    </styleSheet>"""
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", relationships)
        archive.writestr("xl/worksheets/sheet1.xml", worksheet)
        archive.writestr("xl/styles.xml", styles)
    return output.getvalue()


def test_csv_validation_import_dashboard_and_source_trace(client: TestClient) -> None:
    organization_id, csrf = create_account(client, "owner@example.com", "Pilot workspace")
    csv_content = (
        "date,description,amount,direction,reference,counterparty\n"
        "2026-01-02,Client payment,1000.00,credit,INV-1,Acme\n"
        "bad-date,Invalid row,0,debit,,\n"
    )
    validation = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": csrf, "X-File-Name": "bank.csv"},
        content=csv_content,
    )
    assert validation.status_code == 201, validation.text
    preview = validation.json()
    assert preview["row_count"] == 2
    assert preview["valid_row_count"] == 1
    assert preview["invalid_row_count"] == 1
    assert {issue["field"] for issue in preview["issues"]} == {"date", "amount"}

    processed = client.post(
        f"/api/v1/organizations/{organization_id}/imports/{preview['source_file_id']}/process",
        headers={"X-CSRF-Token": csrf},
    )
    assert processed.status_code == 200, processed.text
    assert processed.json()["imported_record_count"] == 1
    assert processed.json()["skipped_invalid_rows"] == 1

    dashboard = client.get(f"/api/v1/organizations/{organization_id}/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["bank_inflows"] == {
        "amount": "1000.00",
        "currency": "INR",
        "record_count": 1,
    }
    records = client.get(f"/api/v1/organizations/{organization_id}/records")
    assert records.status_code == 200
    assert records.json()[0]["source_file_id"] == preview["source_file_id"]
    assert records.json()[0]["source_row_number"] == 2
    currency_change = client.patch(
        f"/api/v1/organizations/{organization_id}",
        headers={"X-CSRF-Token": csrf},
        json={"currency": "USD"},
    )
    assert currency_change.status_code == 409

    duplicate = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": csrf, "X-File-Name": "bank.csv"},
        content=csv_content,
    )
    assert duplicate.status_code == 409


def test_non_member_cannot_read_workspace_financial_data(client: TestClient) -> None:
    organization_id, _ = create_account(client, "owner@example.com", "Private workspace")
    client.cookies.clear()
    create_account(client, "outsider@example.com", "Other workspace")
    assert client.get(f"/api/v1/organizations/{organization_id}/dashboard").status_code == 404
    assert client.get(f"/api/v1/organizations/{organization_id}/records").status_code == 404


def test_workspace_profile_update_is_persisted(client: TestClient) -> None:
    organization_id, csrf = create_account(client, "owner@example.com", "Pilot workspace")
    response = client.patch(
        f"/api/v1/organizations/{organization_id}",
        headers={"X-CSRF-Token": csrf},
        json={
            "industry": "Professional services",
            "financial_year_start_month": 4,
            "currency": "INR",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["industry"] == "Professional services"
    assert response.json()["financial_year_start_month"] == 4


def test_dashboard_and_records_accept_inclusive_date_filters(client: TestClient) -> None:
    organization_id, csrf = create_account(client, "period@example.com", "Period workspace")
    content = (
        "date,description,amount,direction,reference\n"
        "2026-01-31,January deposit,100,credit,JAN-1\n"
        "2026-02-01,February deposit,200,credit,FEB-1\n"
    )
    validation = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": csrf, "X-File-Name": "period.csv"},
        content=content,
    )
    assert validation.status_code == 201
    source_id = validation.json()["source_file_id"]
    processed = client.post(
        f"/api/v1/organizations/{organization_id}/imports/{source_id}/process",
        headers={"X-CSRF-Token": csrf},
    )
    assert processed.status_code == 200

    for record_type, filename, period_content in (
        (
            "sales_invoice",
            "sales-period.csv",
            "date,description,amount,reference\n"
            "2026-01-30,Previous sales,100,SALES-PREV\n"
            "2026-01-31,Current sales,200,SALES-CURRENT\n",
        ),
        (
            "expense",
            "expenses-period.csv",
            "date,description,amount,reference\n"
            "2026-01-30,Previous expense,40,EXP-PREV\n"
            "2026-01-31,Current expense,80,EXP-CURRENT\n",
        ),
    ):
        upload = client.put(
            f"/api/v1/organizations/{organization_id}/imports",
            params={"source_type": record_type},
            headers={"X-CSRF-Token": csrf, "X-File-Name": filename},
            content=period_content,
        )
        imported_source_id = upload.json()["source_file_id"]
        process = client.post(
            f"/api/v1/organizations/{organization_id}/imports/{imported_source_id}/process",
            headers={"X-CSRF-Token": csrf},
        )
        assert process.status_code == 200

    params = {"start_date": "2026-01-31", "end_date": "2026-01-31"}
    dashboard = client.get(f"/api/v1/organizations/{organization_id}/dashboard", params=params)
    assert dashboard.status_code == 200
    assert dashboard.json()["bank_inflows"]["amount"] == "100.00"
    assert dashboard.json()["imported_record_count"] == 3
    assert dashboard.json()["indicative_profit"] == "120.00"
    comparison = dashboard.json()["previous_period"]
    assert comparison["previous_start_date"] == "2026-01-30"
    assert comparison["previous_end_date"] == "2026-01-30"
    assert comparison["sales_change_amount"] == "100.00"
    assert comparison["sales_change_percent"] == "100.00"
    assert comparison["expenses_change_amount"] == "40.00"
    assert comparison["indicative_profit_change_amount"] == "60.00"
    brief = client.get(
        f"/api/v1/organizations/{organization_id}/brief",
        params=params,
    )
    assert brief.status_code == 200, brief.text
    assert brief.json()["dashboard"]["indicative_profit"] == "120.00"
    assert "not an accounting profit calculation" in brief.json()["summary"]
    assert brief.json()["action_items"] == [
        "No open evidence-linked findings were found for this period."
    ]
    records = client.get(
        f"/api/v1/organizations/{organization_id}/records",
        params={**params, "record_type": "bank_transaction"},
    )
    assert [row["reference"] for row in records.json()] == ["JAN-1"]

    invalid_range = client.get(
        f"/api/v1/organizations/{organization_id}/dashboard",
        params={"start_date": "2026-02-01", "end_date": "2026-01-01"},
    )
    assert invalid_range.status_code == 422


def test_xlsx_import_preserves_worksheet_row_and_evidence(client: TestClient) -> None:
    organization_id, csrf = create_account(client, "xlsx@example.com", "Spreadsheet workspace")
    upload = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": csrf, "X-File-Name": "bank.xlsx"},
        content=make_sample_xlsx(),
    )
    assert upload.status_code == 201, upload.text
    preview = upload.json()
    assert preview["source_format"] == "xlsx"
    assert preview["source_sheet"] == "Transactions"
    assert preview["valid_row_count"] == 1

    processed = client.post(
        f"/api/v1/organizations/{organization_id}/imports/{preview['source_file_id']}/process",
        headers={"X-CSRF-Token": csrf},
    )
    assert processed.status_code == 200, processed.text
    record = client.get(f"/api/v1/organizations/{organization_id}/records").json()[0]
    assert record["record_date"] == "2026-02-01"
    evidence = client.get(
        f"/api/v1/organizations/{organization_id}/records/{record['id']}/evidence"
    )
    assert evidence.status_code == 200, evidence.text
    assert evidence.json()["source_sheet"] == "Transactions"
    assert evidence.json()["source_row"]["reference"] == "XLSX-1"

    for record_type, filename, content in (
        (
            "sales_invoice",
            "sales.csv",
            "date,due_date,description,amount,reference\n"
            "2026-02-01,2026-03-01,Services,2000,INV-X1\n",
        ),
        (
            "expense",
            "expenses.csv",
            "date,description,amount,reference\n2026-02-01,Hosting,500,EXP-X1\n",
        ),
        (
            "purchase_bill",
            "bills.csv",
            "date,due_date,description,amount,reference\n"
            "2026-02-02,2026-03-15,Software subscription,300,BILL-X1\n",
        ),
    ):
        response = client.put(
            f"/api/v1/organizations/{organization_id}/imports",
            params={"source_type": record_type},
            headers={"X-CSRF-Token": csrf, "X-File-Name": filename},
            content=content,
        )
        source_id = response.json()["source_file_id"]
        processed = client.post(
            f"/api/v1/organizations/{organization_id}/imports/{source_id}/process",
            headers={"X-CSRF-Token": csrf},
        )
        assert processed.status_code == 200
    dashboard = client.get(
        f"/api/v1/organizations/{organization_id}/dashboard",
        params={"end_date": "2026-04-30"},
    ).json()
    assert dashboard["indicative_profit"] == "1500.00"
    assert "purchase bills are shown separately" in dashboard["indicative_profit_basis"]
    assert dashboard["unmatched_receivables"]["amount"] == "2000.00"
    assert dashboard["overdue_receivables"]["amount"] == "2000.00"
    assert dashboard["unmatched_payables"]["amount"] == "300.00"
    assert dashboard["overdue_payables"]["amount"] == "300.00"

    invalid_workbook = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": csrf, "X-File-Name": "broken.xlsx"},
        content=b"this is not an xlsx archive",
    )
    assert invalid_workbook.status_code == 422


def test_csv_upload_cors_preflight_allows_method_and_filename_header(client: TestClient) -> None:
    response = client.options(
        "/api/v1/organizations/00000000-0000-0000-0000-000000000000/imports",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type,x-csrf-token,x-file-name",
        },
    )
    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]
    assert "x-file-name" in response.headers["access-control-allow-headers"].casefold()


def test_parser_normalizes_signed_bank_amounts_and_preserves_expense_refunds() -> None:
    bank_rows, _ = parse_csv_rows(
        'date,description,amount,direction\n2026-03-01,Transfer,"-₹1,25,000",debit\n'.encode(),
        SourceType.BANK_TRANSACTION,
    )
    assert bank_rows[0][1]["amount"] == "125000.00"
    assert bank_rows[0][1]["direction"] == "debit"
    assert bank_rows[0][2] == []

    expense_rows, _ = parse_csv_rows(
        b"date,description,amount\n2026-03-01,Refund,-250.25\n",
        SourceType.EXPENSE,
    )
    assert expense_rows[0][1]["amount"] == "-250.25"
    assert expense_rows[0][2] == []

    malformed_rows, _ = parse_csv_rows(
        b'date,description,amount\n2026-03-01,Malformed,"1,2,34"\n',
        SourceType.EXPENSE,
    )
    assert malformed_rows[0][2][0]["field"] == "amount"


def test_reconciliation_suggestion_requires_human_confirmation_and_keeps_evidence(
    client: TestClient,
) -> None:
    organization_id, csrf = create_account(client, "owner@example.com", "Matching workspace")
    bank_csv = (
        "date,description,amount,direction,reference,counterparty\n"
        "2026-01-03,Acme payment,1250,credit,INV-1,Acme Ltd\n"
    )
    invoice_csv = (
        "date,due_date,description,amount,reference,counterparty\n"
        "2026-01-01,2026-01-31,Consulting,1250,INV-1,Acme Ltd\n"
    )

    for record_type, filename, content in (
        ("bank_transaction", "bank.csv", bank_csv),
        ("sales_invoice", "invoices.csv", invoice_csv),
    ):
        validation = client.put(
            f"/api/v1/organizations/{organization_id}/imports",
            params={"source_type": record_type},
            headers={"X-CSRF-Token": csrf, "X-File-Name": filename},
            content=content,
        )
        assert validation.status_code == 201, validation.text
        processed = client.post(
            f"/api/v1/organizations/{organization_id}/imports/{validation.json()['source_file_id']}/process",
            headers={"X-CSRF-Token": csrf},
        )
        assert processed.status_code == 200, processed.text

    run = client.post(
        f"/api/v1/organizations/{organization_id}/reconciliation/run",
        headers={"X-CSRF-Token": csrf},
    )
    assert run.status_code == 200, run.text
    assert run.json()["suggested_match_count"] == 1

    matches = client.get(f"/api/v1/organizations/{organization_id}/reconciliation/matches")
    assert matches.status_code == 200
    match = matches.json()[0]
    assert match["status"] == "suggested"
    assert "reference number exactly matched" in match["reasons"]
    confirmed = client.patch(
        f"/api/v1/organizations/{organization_id}/reconciliation/matches/{match['id']}",
        headers={"X-CSRF-Token": csrf},
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    dashboard = client.get(
        f"/api/v1/organizations/{organization_id}/dashboard",
        params={"end_date": "2026-12-31"},
    )
    assert dashboard.json()["unmatched_receivables"]["amount"] == "0.00"

    evidence = client.get(
        f"/api/v1/organizations/{organization_id}/records/{match['matched_record']['id']}/evidence"
    )
    assert evidence.status_code == 200
    assert evidence.json()["source_row"]["reference"] == "INV-1"
    assert evidence.json()["record"]["source_row_number"] == 2

    rerun = client.post(
        f"/api/v1/organizations/{organization_id}/reconciliation/run",
        headers={"X-CSRF-Token": csrf},
    )
    assert rerun.status_code == 200
    assert rerun.json()["suggested_match_count"] == 0
    assert client.get(f"/api/v1/organizations/{organization_id}/findings").json() == []


def test_reconciliation_creates_unmatched_finding_with_record_evidence(client: TestClient) -> None:
    organization_id, csrf = create_account(client, "owner@example.com", "Review workspace")
    bank_csv = (
        "date,description,amount,direction,reference,counterparty\n"
        "2026-02-10,Unknown credit,450,credit,REF-9,Unknown\n"
    )
    validation = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": csrf, "X-File-Name": "unmatched.csv"},
        content=bank_csv,
    )
    source_id = validation.json()["source_file_id"]
    client.post(
        f"/api/v1/organizations/{organization_id}/imports/{source_id}/process",
        headers={"X-CSRF-Token": csrf},
    )
    run = client.post(
        f"/api/v1/organizations/{organization_id}/reconciliation/run",
        headers={"X-CSRF-Token": csrf},
    )
    assert run.json()["unmatched_bank_transaction_count"] == 1
    findings = client.get(f"/api/v1/organizations/{organization_id}/findings")
    assert findings.status_code == 200
    finding = findings.json()[0]
    assert finding["finding_type"] == "UNMATCHED_BANK_TRANSACTION"
    assert len(finding["evidence_record_ids"]) == 1
    brief = client.get(
        f"/api/v1/organizations/{organization_id}/brief",
        params={"start_date": "2026-02-10", "end_date": "2026-02-10"},
    )
    assert brief.status_code == 200
    assert [item["id"] for item in brief.json()["findings"]] == [finding["id"]]
    assert brief.json()["action_items"] == [f"Review finding: {finding['title']}"]


def test_confirmed_match_cannot_reuse_either_financial_record(client: TestClient) -> None:
    organization_id, csrf = create_account(client, "one-to-one@example.com", "Match workspace")
    for source_type, filename, content in (
        (
            "bank_transaction",
            "bank-one.csv",
            "date,description,amount,direction,reference,counterparty\n"
            "2026-05-01,Acme receipt,100,credit,INV-MULTI,Acme\n",
        ),
        (
            "sales_invoice",
            "sales-one.csv",
            "date,description,amount,reference,counterparty\n"
            "2026-05-01,Invoice A,100,INV-MULTI,Acme\n"
            "2026-05-01,Invoice B,100,INV-MULTI,Acme\n",
        ),
    ):
        upload = client.put(
            f"/api/v1/organizations/{organization_id}/imports",
            params={"source_type": source_type},
            headers={"X-CSRF-Token": csrf, "X-File-Name": filename},
            content=content,
        )
        source_id = upload.json()["source_file_id"]
        imported = client.post(
            f"/api/v1/organizations/{organization_id}/imports/{source_id}/process",
            headers={"X-CSRF-Token": csrf},
        )
        assert imported.status_code == 200

    run = client.post(
        f"/api/v1/organizations/{organization_id}/reconciliation/run",
        headers={"X-CSRF-Token": csrf},
    )
    assert run.status_code == 200
    matches = client.get(f"/api/v1/organizations/{organization_id}/reconciliation/matches").json()
    assert len(matches) == 2
    first = client.patch(
        f"/api/v1/organizations/{organization_id}/reconciliation/matches/{matches[0]['id']}",
        headers={"X-CSRF-Token": csrf},
        json={"status": "confirmed"},
    )
    assert first.status_code == 200
    second = client.patch(
        f"/api/v1/organizations/{organization_id}/reconciliation/matches/{matches[1]['id']}",
        headers={"X-CSRF-Token": csrf},
        json={"status": "confirmed"},
    )
    assert second.status_code == 409
    dashboard = client.get(
        f"/api/v1/organizations/{organization_id}/dashboard",
        params={"end_date": "2026-12-31"},
    )
    assert dashboard.json()["unmatched_receivables"]["amount"] == "100.00"


def test_viewer_cannot_upload_financial_data(client: TestClient) -> None:
    organization_id, _ = create_account(client, "owner@example.com", "Shared workspace")
    client.cookies.clear()
    create_account(client, "viewer@example.com", "Viewer workspace")
    client.cookies.clear()
    owner_login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "owner@example.com", "password": "correct-horse-battery"},
    )
    owner_csrf = owner_login.json()["csrf_token"]
    client.cookies.clear()
    viewer_login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "viewer@example.com", "password": "correct-horse-battery"},
    )
    viewer_id = viewer_login.json()["user"]["id"]
    client.cookies.clear()
    owner_login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "owner@example.com", "password": "correct-horse-battery"},
    )
    owner_csrf = owner_login.json()["csrf_token"]
    added = client.post(
        f"/api/v1/organizations/{organization_id}/members",
        headers={"X-CSRF-Token": owner_csrf},
        json={"email": "viewer@example.com", "role": "viewer"},
    )
    assert added.status_code == 201
    assert added.json()["user_id"] == viewer_id
    client.cookies.clear()
    viewer_login = client.post(
        "/api/v1/auth/login",
        headers={"Origin": ORIGIN},
        json={"email": "viewer@example.com", "password": "correct-horse-battery"},
    )
    viewer_csrf = viewer_login.json()["csrf_token"]
    response = client.put(
        f"/api/v1/organizations/{organization_id}/imports",
        params={"source_type": "bank_transaction"},
        headers={"X-CSRF-Token": viewer_csrf, "X-File-Name": "bank.csv"},
        content="date,description,amount,direction\n2026-01-01,Transfer,10,debit\n",
    )
    assert response.status_code == 403
