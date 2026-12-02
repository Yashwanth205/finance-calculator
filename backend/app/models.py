from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


RoleLiteral = Literal["admin", "analyst", "vp_finance"]


class ScenarioInput(BaseModel):
    eu_price_change_pct: float = Field(
        default=15.0,
        ge=-25.0,
        le=40.0,
        description="European price adjustment percentage (-25% to +40%)",
    )
    eu_price_elasticity: float = Field(
        default=-1.35,
        ge=-4.0,
        le=0.0,
        description="Price elasticity of demand/churn response in EU (-4.0 to 0.0)",
    )
    referral_bounty_usd: float = Field(
        default=45.0,
        ge=0.0,
        le=200.0,
        description="Partner payout per new referred workspace in USD",
    )
    referral_min_paid_days: int = Field(
        default=0,
        ge=0,
        le=90,
        description="Minimum paid tenure days required before partner payout qualifies",
    )
    onboarding_rollout_pct: float = Field(
        default=100.0,
        ge=0.0,
        le=100.0,
        description="Percentage of sign-ups receiving the new onboarding flow",
    )
    payment_retry_recovery_pct: float = Field(
        default=0.0,
        ge=0.0,
        le=80.0,
        description="Share of payment failures recovered via smart dunning",
    )


class DecisionCreateUpdate(BaseModel):
    initiative_key: Literal[
        "onboarding_flow", "eu_price_increase", "partner_referral", "custom"
    ]
    initiative_name: str = Field(min_length=3, max_length=120)
    recommended_action: Literal["KEEP", "CHANGE", "STOP"]
    decision_status: Literal["PROPOSED", "APPROVED", "IN_REVIEW", "OVERRIDDEN"] = "PROPOSED"
    owner: Optional[str] = Field(default=None, min_length=2, max_length=80)
    rationale: str = Field(min_length=10, max_length=2000)

    @field_validator("owner", "rationale", "initiative_name")
    @classmethod
    def strip_non_empty(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class DecisionStatusUpdate(BaseModel):
    decision_status: Literal["PROPOSED", "APPROVED", "IN_REVIEW", "OVERRIDDEN"]
    recommended_action: Optional[Literal["KEEP", "CHANGE", "STOP"]] = None
    owner: Optional[str] = Field(default=None, min_length=2, max_length=80)
    rationale: Optional[str] = Field(default=None, min_length=10, max_length=2000)


class UserRegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)
    full_name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[1]:
            raise ValueError("Enter a valid email address")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return cleaned


class UserLoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class AdminUserRoleUpdate(BaseModel):
    role: RoleLiteral


class AdminUserStatusUpdate(BaseModel):
    is_active: bool


ModuleLiteral = Literal[
    "executive",
    "forensics",
    "customers",
    "initiatives",
    "simulator",
    "evidence",
    "admin",
]


class AssistantMessageItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    active_module: ModuleLiteral = "executive"
    history: list[AssistantMessageItem] = Field(default_factory=list, max_length=20)
    scenario_params: Optional[ScenarioInput] = None

    @field_validator("message")
    @classmethod
    def validate_message_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned
