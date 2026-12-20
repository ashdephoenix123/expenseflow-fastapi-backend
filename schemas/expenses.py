from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, with_config
from typing_extensions import TypedDict

ExpenseAmount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


CategoryName = Annotated[str, Field(min_length=1)]


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    account_id: UUID
    amount: ExpenseAmount
    category: CategoryName
    spent_on: date
    note: str | None = None
    is_reminder: bool = False


@with_config(ConfigDict(str_strip_whitespace=True, extra="forbid"))
class ExpenseUpdate(TypedDict, total=False):
    account_id: UUID
    amount: ExpenseAmount
    category: CategoryName
    spent_on: date
    note: str | None
    is_reminder: bool


class ExpenseResponse(BaseModel):
    id: UUID
    user_id: UUID
    account_id: UUID | None
    amount: float
    category: str
    spent_on: date
    note: str | None
    is_reminder: bool
    created_at: datetime
