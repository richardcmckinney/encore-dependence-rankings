"""Reconcile FY2025 segment sales and compute the disclosed shipbuilding-segment revenue share."""
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def calculate(receipt):
    segments = receipt["segments"]
    external = {}
    for row in segments:
        total = row["product_sales"] + row["service_revenue"]
        assert total + row["intersegment"] == row["reported_total"]
        external[row["name"]] = total
    assert sum(r["intersegment"] for r in segments) + receipt["intersegment_eliminations"] == 0
    for column, field in (("product_sales", "consolidated_product_sales"),
                          ("service_revenue", "consolidated_service_revenue")):
        assert sum(r[column] for r in segments) == receipt[field]
    denominator = sum(external.values())
    assert denominator == receipt["consolidated_sales_and_service_revenue"]
    numerator = external["Ingalls"] + external["Newport News"]
    percentage = Decimal(100 * numerator) / Decimal(denominator)
    return {"external_segment_revenue_usd_million": external,
            "two_shipbuilding_segments_external_revenue_usd_million": numerator,
            "consolidated_external_revenue_usd_million": denominator,
            "share_percent_rounded_to_one_decimal": str(percentage.quantize(Decimal("0.1")))}


if __name__ == "__main__":
    data = json.loads((ROOT / "data" / "hii_fy2025_segment_receipt.json").read_text())
    print(json.dumps(calculate(data), indent=2, sort_keys=True))
