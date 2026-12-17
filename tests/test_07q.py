"""SIMULATED product regressions."""

import pytest

from dialogue.cache_writer import public_only
from dialogue.session import redact


@pytest.mark.parametrize(
    "words",
    [
        "FCNR deposit in US dollars, rate on 499,999 dollars for eighteen months?",
        "USD499999",
        "$499,999",
        "rs. 123456",
        "deposit 100000",
        "transfer 123456",
        "123456 days",
        "balance 120000",
        "fee 120000",
        "50000 months",
        "जमा राशि ४९९९९९ डॉलर",
        "पचास हज़ार या 50000 रुपये",
        "499999 dollar ka rate?",
        "amount 250000 rupaye",
        "50000 saal",
        "123456 years",
    ],
)
def test_public_quantity(words):
    assert public_only(words, planning=True) == words.casefold()


@pytest.mark.parametrize(
    "words",
    [
        "OTP 123456 dollars",
        "verification code 123456 USD",
        "pin 123456 rupees",
        "CVV 123456 days",
        "password 123456",
        "passcode 123456",
        "सुरक्षा कोड 123456 रुपये",
        "सत्यापन कोड 123456 डॉलर",
        "ओटीपी १२३४५६",
        "mera code 123456 rupaye",
        "123456",
        "एक दो तीन चार पाँच छह",
        "balance 12-34-56-78",
        "ending 123456 dollars",
        "USD 499999 and 123456",
        "fee for 123456",
    ],
)
def test_secret_still_vetoes_whole_turn(words):
    assert not redact(words)
