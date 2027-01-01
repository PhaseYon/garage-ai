import gzip
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import garage_ebay
from evals.prices import report
from garage_ebay.services.claude import Listing
from garage_ebay.services.research import complete_fields, complete_listing
from garage_ebay.services.specifics import CategoryRules, as_rules, fit_specifics

DATA_FILE = Path(garage_ebay.__file__).parent / "data/category-fields.json.gz"
FIELD_CASES: list[dict[str, Any]] = [
    {
        "name": "Fields: HP roller kit",
        "product_name": "HP J8J70-67906 Tray 2 X Roller Kit",
        "category_id": "11197",
        "fields": {"Compatible Brand": "For HP"},
    },
    {
        "name": "Fields: HP fuser",
        "product_name": "HP RM2-5425 Fuser Assembly LaserJet Pro M402 110V",
        "category_id": "175686",
        "fields": {"Compatible Brand": "For HP"},
    },
    {
        "name": "Fields: HPE battery that needs a part number",
        "product_name": "HPE 875241-B21 96W Smart Storage Battery",
        "category_id": "56092",
        "fields": {"MPN": "875241-B21"},
    },
    {
        "name": "Fields: HP hard drive",
        "product_name": "HP 653957-001 600GB 10K RPM SAS 2.5in Hard Drive",
        "category_id": "56083",
        "fields": {"Storage Capacity": "600 GB", "Form Factor": "2.5 in"},
    },
    {
        "name": "Fields: a fuser that doesn't say what it fits",
        "product_name": "Laser Printer Fuser Unit 110V",
        "category_id": "175686",
        "fields": {"Compatible Brand": None},
    },
    {
        "name": "Fields: an HP plotter belt that names no brand",
        "product_name": "7QR88-67083 Belt with Pulley SVC (service part)",
        "category_id": "170599",
        "brand": "HP",
        "fields": {"MPN": "7QR88-67083"},
    },
]


@lru_cache
def all_rules() -> dict[str, CategoryRules]:
    rows = json.loads(gzip.decompress(DATA_FILE.read_bytes()))
    return {row["category_id"]: as_rules(row["required"], row["suggestions"]) for row in rows}


async def fill_in(listing: Listing, category_id: str | None) -> dict[str, str | None]:
    rules = all_rules().get(category_id or "", as_rules([], {}))
    return fit_specifics(rules, await complete_fields(listing, rules))


async def check_fields(case: dict[str, Any]) -> bool:
    facts: dict[str, str | None] = {"product_name": case["product_name"], "condition": "new"}
    listing, category_id = await complete_listing(facts)
    filled = await fill_in(listing, case["category_id"])
    results = {name: filled.get(name) == value for name, value in case["fields"].items()}
    if brand := case.get("brand"):
        results |= {"brand": listing.brand == brand, "category": category_id == case["category_id"]}
    return report(
        case["name"], results, f"Category: {listing.category_path}", f"Filled in: {filled}"
    )
