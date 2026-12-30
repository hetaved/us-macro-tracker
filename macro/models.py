"""What is saved for each release."""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["fed", "cpi", "pce", "jobs", "gdp", "auction"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Figure(Strict):
    name: str
    value: Optional[float]  # Empty when the agency did not publish it.
    previous: Optional[float] = None
    quote: Optional[str] = None  # The official sentence or table row the value came from.
    remark: Optional[str] = None


class Buyers(Strict):
    """Who bought the bonds in an auction, in dollars, from Treasury's results sheet."""

    dealers: float
    direct: float
    indirect: float
    total: float


class Sheet(Strict):
    """Other figures on Treasury's results sheet, used to recalculate the ones on the page."""

    interest_rate: float  # 4-7/8 is 4.875.
    price: float  # Per $100.
    issued: date
    matures: date
    recognized: float  # Total Par Recognized and Awarded, in dollars, without the SOMA row.
    awarded: float


class Release(Strict):
    id: str
    kind: Kind
    period: str = Field(min_length=1)  # What the figures cover, such as "November 2026" or "10-year note"
    released: date
    url: str
    figures: list[Figure] = Field(min_length=1)
    details: list[str] = []  # Extra points, such as how Fed members voted.
    documents: dict[str, str] = {}  # Other official pages the details came from: name -> address.
    buyers: Optional[Buyers] = None  # Auctions only.
    sheet: Optional[Sheet] = None  # Auctions only.
    entered: Literal["assistant", "by_hand", "ai_read"]
    checked: bool = False  # True once a person has compared it with the source.
    note: str = ""  # One line in your own words.
