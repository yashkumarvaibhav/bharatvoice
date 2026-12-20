"""Closed vocabulary shared by the internal SIMULATED services."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StrictInt,
    field_validator,
    model_validator,
)

Last4 = Annotated[str, Field(pattern=r"^[0-9]{4}$", max_length=4)]
Action = Literal[
    "temporary_block",
    "permanent_block",
    "unblock",
    "enable_ecom",
    "disable_ecom",
    "enable_pos",
    "disable_pos",
    "enable_atm",
    "disable_atm",
]
Intent = Literal[
    "personal_gap",
    "balance",
    "balances",
    "secondary_balance",
    "available_difference",
    "minimum",
    "benefits",
    "salary_account",
    "maintenance",
    "account_type",
    "account_opened",
    "fee_debit",
    "salary_card",
    "account_choices",
    "salary_labels",
    "salary_selection",
    "fd_summary",
    "fd_active",
    "fd_list",
    "fd_first",
    "fd_payout",
    "fd_rate",
    "fd_renewal",
    "fd_break",
    "fd_maturity",
    "loan_outstanding",
    "emi_paid",
    "loan_split",
    "emi_due",
    "emi_counts",
    "emi_remaining",
    "emi_change",
    "emi_failure",
    "loan_charges",
    "loan_offer",
    "foreclosure",
    "closure_quote",
    "emi_funding",
    "cc_summary",
    "cc_payment",
    "cc_dues",
    "cc_posting",
    "cc_available",
    "cc_international",
    "lounge_left",
    "annual_fee",
    "statement",
    "due_first",
    "cc_dates",
    "cc_bill_date",
    "cc_target",
    "pos_status",
    "switches",
    "debit_status",
    "debit_products",
    "debit_abroad",
    "declines",
    "merchant_status",
    "beneficiary",
    "large_transactions",
    "salary_credit",
    "refund",
    "sender",
    "upi_total",
    "last_debit",
    "transactions",
    "history_details",
    "unclear_debit",
    "salary_latest",
    "products",
    "deposits",
    "deposits_loans",
    "inactive",
    "largest",
    "upcoming",
    "masked_summary",
    "card_labels",
    "pause_block",
    "cancel",
    "correction",
    "block",
    "retained_block",
    "debit_action",
    "BlockCard",
    "ReadFullPan",
]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class Entities(Closed):
    single_account: Literal[True] | None = None
    card_kind: Literal["debit", "credit"] | None = None
    last4: Last4 | None = None
    slot: StrictInt | None = Field(None, ge=1, le=3)
    channels: tuple[Literal["pos", "atm", "ecom"], ...] | None = Field(
        None, min_length=1, max_length=3
    )
    direction: Literal["Credit", "Debit"] | None = None
    start: date | None = None
    end: date | None = None
    amount: StrictInt | None = Field(None, ge=0, le=99999999)
    category: (
        Literal[
            "charge",
            "refund",
            "upi",
            "atm",
            "imps",
            "neft",
            "interest",
            "dividend",
            "purchase",
            "cash",
            "merchant",
            "cheque",
            "bill",
            "recharge",
            "salary",
            "emi",
        ]
        | None
    ) = None
    latest: Literal[True] | None = None
    count: StrictInt | None = Field(None, ge=5, le=5)
    above: StrictInt | None = Field(None, ge=0, le=99999999)

    @field_validator("start", "end", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if (
            value is not None
            and not isinstance(value, date)
            and not (
                isinstance(value, str)
                and len(value) == 10
                and value[4] == value[7] == "-"
            )
        ):
            raise ValueError("expected calendar date")
        return value

    @model_validator(mode="after")
    def valid_range(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("invalid range")
        return self


class Call(Closed):
    call_id: UUID
    customer_id: UUID


class Proposal(Call):
    intent: Intent
    entities: Entities = Entities()
    action: Action | None = None


class Keypad(Call):
    code: SecretStr = Field(min_length=6, max_length=8, repr=False)

    @field_validator("code")
    @classmethod
    def digits(cls, value):
        raw = value.get_secret_value()
        if not (len(raw) in (6, 8) and raw.isascii() and raw.isdigit()):
            raise ValueError("invalid keypad input")
        return value


class Confirmation(Call):
    request_id: UUID
    action: Action
    last4: Last4


class Decision(Closed):
    bank: Literal["SIMULATED"] = "SIMULATED"
    code: str
    fields: dict = Field(default_factory=dict, repr=False)
    gaps: tuple[str, ...] = ()


def result(code, **fields):
    return Decision(code=code, fields=fields)


def facts(*gaps, **fields):
    code = "OK" if not gaps else ("PARTIAL" if fields else "DATA_GAP")
    return Decision(code=code, fields=fields, gaps=gaps)
