import pytest

from garage_ebay.services.items import is_valid_barcode, same_product_codes


@pytest.mark.parametrize(
    "code",
    [
        "012345678905",
        "036000291452",
        "4006381333931",
        "0012345678905",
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
        (
            "\uff10\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19\uff10\uff15",
            "full-width digits",
        ),
    ],
)
def test_invalid_barcodes(code: str, reason: str) -> None:
    assert not is_valid_barcode(code), reason


def test_upc_a_and_its_ean_13_form_are_the_same_product() -> None:
    assert set(same_product_codes("012345678905")) == {"012345678905", "0012345678905"}
    assert set(same_product_codes("0012345678905")) == {"0012345678905", "012345678905"}


def test_ean_13_without_leading_zero_has_one_form() -> None:
    assert same_product_codes("4006381333931") == ("4006381333931",)
