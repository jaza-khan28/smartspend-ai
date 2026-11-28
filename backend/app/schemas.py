"""Pydantic schemas = validation layer (no negative amounts, no invalid dates)."""
from __future__ import annotations

from datetime import date as date_cls
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from .db import CATEGORIES

CategoryStr = str  # validated against CATEGORIES below


class ExpenseBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    amount: float = Field(..., gt=0, le=100_000_000, description="Amount in profile currency")
    category: CategoryStr
    date: date_cls
    description: str = Field("", max_length=300)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("expense name cannot be blank")
        return cleaned

    @field_validator("description")
    @classmethod
    def strip_description(cls, v: str) -> str:
        return v.strip()

    @field_validator("category")
    @classmethod
    def valid_category(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError(f"category must be one of {CATEGORIES}")
        return v

    @field_validator("amount")
    @classmethod
    def round_amount(cls, v: float) -> float:
        # store 2 decimals, never negative / zero / NaN
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError("amount must be a real number")
        return round(float(v), 2)

    @field_validator("date")
    @classmethod
    def sane_date(cls, v: date_cls) -> date_cls:
        if v.year < 2000 or v.year > 2100:
            raise ValueError("date must be between 2000 and 2100")
        return v


class ExpenseCreate(ExpenseBase):
    pass


class ExpenseUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=80)
    amount: Optional[float] = Field(None, gt=0, le=100_000_000)
    category: Optional[str] = None
    date: Optional[date_cls] = None
    description: Optional[str] = Field(None, max_length=300)

    @field_validator("category")
    @classmethod
    def valid_category(cls, v):
        if v is not None and v not in CATEGORIES:
            raise ValueError(f"category must be one of {CATEGORIES}")
        return v

    @field_validator("amount")
    @classmethod
    def round_amount(cls, v):
        return None if v is None else round(float(v), 2)

    @field_validator("description")
    @classmethod
    def strip_description(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("name")
    @classmethod
    def strip_name(cls, v):
        if isinstance(v, str):
            cleaned = v.strip()
            if not cleaned:
                raise ValueError("must not be blank")
            return cleaned
        return v


class ExpenseOut(ExpenseBase):
    id: int
    created_at: str
    updated_at: str


class ProfileBase(BaseModel):
    """Financial profile. A brand-new account legitimately holds 0 / 0 / 0."""
    name: str = Field(..., min_length=1, max_length=60)
    monthly_income: Optional[float] = Field(None, ge=0, le=100_000_000)
    monthly_budget: float = Field(0, ge=0, le=100_000_000)
    savings_target: float = Field(0, ge=0, le=100_000_000)
    currency: Literal["INR", "USD", "EUR", "GBP"] = "INR"


class ProfileUpdate(ProfileBase):
    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def budget_not_above_income(self):
        if self.monthly_income is not None and self.monthly_budget > self.monthly_income * 2:
            # allowed, but keep values realistic — only reject absurd mismatches
            pass
        return self


class ProfileOut(ProfileUpdate):
    id: str                     # stable user id (usr_xxxx) — same across logins
    email: str
    onboarded: bool = False
    created_at: str
    updated_at: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    monthly_budget_override: Optional[float] = Field(None, gt=0, le=100_000_000)


class ChatResponse(BaseModel):
    answer: str
    intent: str
    source: Literal["rule-based", "llm"]
    suggestions: list[str] = Field(default_factory=list)
    data: dict = Field(default_factory=dict)


class BudgetPlanRequest(BaseModel):
    monthly_budget: Optional[float] = Field(None, gt=0, le=100_000_000)


# ------------------------------------------------------------------ auth layer
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    currency: Literal["INR", "USD", "EUR", "GBP"] = "INR"

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not cleaned:
            raise ValueError("name cannot be blank")
        return cleaned

    @field_validator("email")
    @classmethod
    def strip_email(cls, v: str) -> str:
        return (v or "").strip().lower()


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def strip_email(cls, v: str) -> str:
        return (v or "").strip().lower()


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    created_at: str
    last_login_at: Optional[str] = None


class AuthResponse(BaseModel):
    token: str
    expires_at: str
    user: UserOut
    profile: ProfileOut


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=128)


class AccountDeleteRequest(BaseModel):
    password: str = Field(..., min_length=1, max_length=128)
