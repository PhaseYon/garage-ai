"""Barcode check-digit rules. Pure functions: no database needed.

DEVELOPER NOTICE: the big-picture ideas behind this file
--------------------------------------------------------
Pure function. Its output depends only on its input, with no database or network:
is_valid_barcode("012345678905") is always True. The easiest tests to write and the
fastest to run.

Parametrize. @pytest.mark.parametrize runs one test once per listed value, so each
barcode below is its own test case (and its own line in the results if it fails). The
second value, `reason`, is only there to explain a failure.

Syntax: @pytest.mark.parametrize("code", ["a", "b"]) -> the test runs twice, with code="a"
then code="b". `assert x, reason` -> if x is false, the failure message shows reason.
"""

import pytest
# What: the test framework.
# Used for: @pytest.mark.parametrize below.
# Why: one test function covers many barcodes, each reported separately.

from garage_ebay.services.items import is_valid_barcode, same_product_codes
# What: the barcode functions under test.
# Used for: called directly, with no API or database.
# Why: pure functions are fastest to test in isolation.


@pytest.mark.parametrize(
    "code",
    [
        "012345678905",  # UPC-A
        "036000291452",  # UPC-A
        "4006381333931",  # EAN-13
        "0012345678905",  # the first UPC-A written as an EAN-13
    ],
)
def test_valid_barcodes(code: str) -> None:
    assert is_valid_barcode(code)


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        ("012345678904", "wrong check digit"),
        ("4006381333932", "wrong check digit"),
        ("01234567890", "11 digits"),
        ("01234567890512", "14 digits"),
        ("", "empty"),
        ("01234567890A", "letter"),
        ("012345 78905", "space inside"),
        ("-12345678905", "sign"),
        ("０１２３４５６７８９０５", "full-width digits"),  # noqa: RUF001  # deliberately non-ASCII
    ],
)
def test_invalid_barcodes(code: str, reason: str) -> None:
    assert not is_valid_barcode(code), reason


def test_upc_a_and_its_ean_13_form_are_the_same_product() -> None:
    assert set(same_product_codes("012345678905")) == {"012345678905", "0012345678905"}
    assert set(same_product_codes("0012345678905")) == {"0012345678905", "012345678905"}


def test_ean_13_without_leading_zero_has_one_form() -> None:
    assert same_product_codes("4006381333931") == ("4006381333931",)
