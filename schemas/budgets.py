from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class BudgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class BudgetResponse(BaseModel):
    id: UUID
    user_id: UUID
    month_key: str
    amount: float
    created_at: datetime
    updated_at: datetime
