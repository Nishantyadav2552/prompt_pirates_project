import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.routers.metrics import get_db_path
from main import app


@pytest.fixture()
def temp_db(tmp_path: Path):
    db_file = tmp_path / "test_metrics.db"
    app.dependency_overrides[get_db_path] = lambda: db_file
    yield db_file
    app.dependency_overrides.clear()


@pytest.fixture()
def client(temp_db: Path):
    return TestClient(app)


SAMPLE_PAYLOAD = {
    "extraction_metadata": {"pipeline": "zoned-pdf-v2", "fy": "FY25"},
    "documents": [
        {
            "company": "Tata Consultancy Services",
            "source_file": "TCS_AR_FY25.pdf",
            "page_number": 42,
            "raw_text": (
                "Consolidated Revenue from operations stood at ₹255,324 crore.\n"
                "Operating Margin (Reported): 24.1%\n"
                "Operating Margin (Adjusted, excluding one-off labour code impact): 24.6%\n"
                "IT Services Attrition (LTM): 13.3%\n"
                "R&D Expenditure: ₹2,840 crore"
            ),
            "tables": [
                {
                    "metric": "Operating Margin (Standalone)",
                    "value": "25.8%",
                    "page_number": 112,
                    "exact_quote": "Standalone Operating Margin: 25.8%",
                    "variant": "standalone",
                }
            ],
        },
        {
            "company": "Infosys Limited",
            "source_file": "Infosys_AR_FY25.pdf",
            "page_number": 35,
            "raw_text": (
                "Consolidated Revenue: $19.28 billion.\n"
                "EBIT Margin: 21.1%\n"
                "Voluntary Attrition: 14.1%"
            ),
            "tables": [
                {
                    "headers": ["Metric", "FY25"],
                    "rows": [
                        ["AI Revenue", "$1.5 billion"],
                    ],
                }
            ],
        },
        {
            "company": "HCLTech",
            "source_file": "HCLTech_AR_FY25.pdf",
            "page_number": 28,
            "raw_text": (
                "Revenue from operations: $13.84 billion.\n"
                "Operating Margin: 18.3%\n"
                "LTM Attrition: 13.0%"
            ),
            "tables": [
                [
                    ["Metric", "FY25"],
                    ["Generative AI Revenue", "$950 million"],
                ]
            ],
        },
    ],
}


def test_build_matrix_disambiguation_and_backfill(client: TestClient, temp_db: Path):
    response = client.post("/api/v1/metrics/build-matrix", json=SAMPLE_PAYLOAD)
    assert response.status_code == 200
    body = response.json()

    assert body["total_metrics"] == 5
    assert body["counts"] == {"common": 3, "partial": 1, "unique": 1}

    by_key = {row["canonical_key"]: row for row in body["matrix"]}

    # Common (3/3): operating_margin -> TCS must pick Consolidated + Adjusted (24.6%) over Standalone (25.8%) & Reported (24.1%)
    op_margin = by_key["operating_margin"]
    assert op_margin["category"] == "Common (3/3)"
    tcs_op = op_margin["companies"]["TCS"]
    assert tcs_op["value"] == 24.6
    assert tcs_op["unit"] == "%"
    assert tcs_op["status"] == "verified"
    assert tcs_op["variant_tag"] == "adjusted"
    assert tcs_op["page_number"] == 42

    # Partial (2/3): ai_revenue -> Infosys & HCLTech verified; TCS explicitly Not found in reports
    ai_rev = by_key["ai_revenue"]
    assert ai_rev["category"] == "Partial (2/3)"
    assert ai_rev["companies"]["Infosys"]["value"] == 1.5
    assert ai_rev["companies"]["Infosys"]["unit"] == "USD Billion"
    assert ai_rev["companies"]["HCLTech"]["value"] == 950.0
    assert ai_rev["companies"]["HCLTech"]["unit"] == "USD Million"

    tcs_ai = ai_rev["companies"]["TCS"]
    assert tcs_ai["value"] is None
    assert tcs_ai["unit"] is None
    assert tcs_ai["page_number"] is None
    assert tcs_ai["exact_quote"] is None
    assert tcs_ai["status"] == "not_found"
    assert tcs_ai["display_value"] == "Not found in reports"

    # Unique (1/3): dynamic slug for unlisted metric "R&D Expenditure"
    rd = by_key["r_d_expenditure"]
    assert rd["category"] == "Unique (1/3)"
    assert rd["companies"]["TCS"]["value"] == 2840.0
    assert rd["companies"]["Infosys"]["status"] == "not_found"
    assert rd["companies"]["HCLTech"]["status"] == "not_found"

    # Verify non-primary variants are also persisted in SQLite
    conn = sqlite3.connect(str(temp_db))
    rows = conn.execute(
        "SELECT variant_tag, value, is_primary FROM company_metrics "
        "WHERE canonical_key = 'operating_margin' AND company = 'TCS'"
    ).fetchall()
    conn.close()
    assert len(rows) == 3
    primary_rows = [r for r in rows if r[2] == 1]
    assert len(primary_rows) == 1
    assert primary_rows[0][1] == 24.6


def test_build_matrix_is_idempotent(client: TestClient, temp_db: Path):
    res1 = client.post("/api/v1/metrics/build-matrix", json=SAMPLE_PAYLOAD)
    res2 = client.post("/api/v1/metrics/build-matrix", json=SAMPLE_PAYLOAD)
    assert res1.status_code == 200
    assert res2.status_code == 200

    conn = sqlite3.connect(str(temp_db))
    count = conn.execute("SELECT COUNT(*) FROM company_metrics").fetchone()[0]
    conn.close()
    # 5 metrics * 3 companies = 15 primary rows + 2 extra TCS operating_margin variants = 17
    assert count == 17


def test_get_matrix_with_category_filters(client: TestClient):
    client.post("/api/v1/metrics/build-matrix", json=SAMPLE_PAYLOAD)

    all_res = client.get("/api/v1/metrics/matrix")
    assert all_res.status_code == 200
    assert all_res.json()["total_metrics"] == 5

    common_res = client.get("/api/v1/metrics/matrix?category=common")
    assert common_res.status_code == 200
    assert common_res.json()["total_metrics"] == 3
    assert all(r["category"] == "Common (3/3)" for r in common_res.json()["matrix"])

    partial_res = client.get("/api/v1/metrics/matrix?category=partial")
    assert partial_res.status_code == 200
    assert partial_res.json()["total_metrics"] == 1
    assert partial_res.json()["matrix"][0]["canonical_key"] == "ai_revenue"

    unique_res = client.get("/api/v1/metrics/matrix?category=unique")
    assert unique_res.status_code == 200
    assert unique_res.json()["total_metrics"] == 1
    assert unique_res.json()["matrix"][0]["canonical_key"] == "r_d_expenditure"


def test_get_comparison_plotly_format(client: TestClient):
    client.post("/api/v1/metrics/build-matrix", json=SAMPLE_PAYLOAD)

    res = client.get("/api/v1/metrics/comparison/ai_revenue")
    assert res.status_code == 200
    data = res.json()
    assert data["canonical_key"] == "ai_revenue"
    assert len(data["data"]) == 3

    by_comp = {pt["company"]: pt for pt in data["data"]}
    assert by_comp["TCS"]["status"] == "not_found"
    assert by_comp["TCS"]["display_label"] == "Not found in reports"
    assert by_comp["TCS"]["value"] is None
    assert by_comp["Infosys"]["page_num"] == 35
    assert by_comp["Infosys"]["exact_quote"] is not None


def test_get_comparison_not_found_returns_404(client: TestClient):
    res = client.get("/api/v1/metrics/comparison/non_existent_metric")
    assert res.status_code == 404


def test_build_matrix_empty_extract_returns_400(client: TestClient):
    bad_payload = {
        "extraction_metadata": {},
        "documents": [
            {
                "company": "Unknown Corp",
                "raw_text": "Nothing useful here.",
                "tables": [],
            }
        ],
    }
    res = client.post("/api/v1/metrics/build-matrix", json=bad_payload)
    assert res.status_code == 400
