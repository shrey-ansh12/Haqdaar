"""Pydantic models for YojanaMitra user profiles, family members, and schemes."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class SocialCategory(str, Enum):
    GENERAL = "general"
    OBC = "obc"
    SC = "sc"
    ST = "st"
    MINORITY = "minority"
    EWS = "ews"


class EducationLevel(str, Enum):
    NONE = "none"
    PRIMARY = "primary"
    MIDDLE = "middle"
    SECONDARY = "secondary"  # 10th
    HIGHER_SECONDARY = "higher_secondary"  # 12th
    DIPLOMA = "diploma"
    GRADUATE = "graduate"
    POSTGRADUATE = "postgraduate"


class AreaType(str, Enum):
    RURAL = "rural"
    URBAN = "urban"


class Operator(str, Enum):
    EQ = "=="
    NEQ = "!="
    LT = "<"
    LTE = "<="
    GT = ">"
    GTE = ">="
    IN = "in"
    NOT_IN = "not_in"


class EligibilityStatus(str, Enum):
    ELIGIBLE = "eligible"
    MAYBE = "maybe"
    NOT_ELIGIBLE = "not_eligible"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class UserProfile(BaseModel):
    """Structured citizen profile extracted from conversation.

    All fields are optional so partial intake works smoothly and the
    eligibility engine can identify exactly which missing fields matter.
    """

    model_config = ConfigDict(use_enum_values=True, str_strip_whitespace=True)

    name: Optional[str] = Field(default=None, description="Full name (used only for draft PDF)")
    age: Optional[int] = Field(default=None, ge=0, le=120, description="Age in years")
    gender: Optional[Literal["male", "female", "other"]] = Field(default=None)
    state: Optional[str] = Field(default=None, description="Indian state or UT name")
    area_type: Optional[Literal["rural", "urban"]] = Field(default=None)
    annual_income: Optional[float] = Field(
        default=None, ge=0, description="Annual household income in INR"
    )
    category: Optional[Literal["general", "obc", "sc", "st", "minority", "ews"]] = Field(
        default=None
    )
    occupation: Optional[str] = Field(
        default=None,
        description="Normalized occupation e.g. farmer, student, unemployed, salaried, self_employed, labourer, homemaker, retired, artisan",
    )
    education: Optional[
        Literal[
            "none",
            "primary",
            "middle",
            "secondary",
            "higher_secondary",
            "diploma",
            "graduate",
            "postgraduate",
        ]
    ] = Field(default=None)
    is_student: Optional[bool] = Field(default=None)
    has_disability: Optional[bool] = Field(default=None)
    disability_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    is_bpl: Optional[bool] = Field(default=None, description="Below Poverty Line card holder")
    owns_pucca_house: Optional[bool] = Field(default=None)
    owns_agricultural_land: Optional[bool] = Field(default=None)
    has_bank_account: Optional[bool] = Field(default=None)
    has_lpg_connection: Optional[bool] = Field(default=None)
    marital_status: Optional[Literal["single", "married", "widowed", "divorced"]] = Field(
        default=None
    )
    has_girl_child_under_10: Optional[bool] = Field(default=None)
    family_size: Optional[int] = Field(default=None, ge=1, le=30)
    is_income_tax_payer: Optional[bool] = Field(default=None)

    @field_validator("occupation", mode="before")
    @classmethod
    def _normalize_occupation(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower().replace(" ", "_")
        return value

    @field_validator("state", mode="before")
    @classmethod
    def _normalize_state(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().title()
        return value

    def merge_updates(self, updates: dict[str, Any]) -> "UserProfile":
        """Return a new UserProfile with non-None updates merged in."""
        current = self.model_dump()
        for key, value in updates.items():
            if key in current and value is not None:
                current[key] = value
        return UserProfile.model_validate(current)

    def known_fields(self) -> list[str]:
        """List field names that currently have non-None values."""
        return [k for k, v in self.model_dump().items() if v is not None]


class FamilyMember(BaseModel):
    """A family member entry for Family Mode."""

    id: str = Field(..., min_length=1)
    relation: str = Field(..., description="e.g. self, father, mother, spouse, daughter, son")
    label: str = Field(..., description="Display name or label")
    profile: UserProfile = Field(default_factory=UserProfile)


class EligibilityRule(BaseModel):
    """A single deterministic eligibility rule inside a scheme."""

    field: str = Field(..., description="Attribute name on UserProfile")
    operator: Operator
    value: Any
    label_en: str = Field(..., description="Human-readable rule description in English")
    label_hi: str = Field(..., description="Human-readable rule description in Hindi")
    needs_verification: bool = Field(
        default=False, description="True if the exact threshold/value needs official portal check"
    )


class BenefitType(str, Enum):
    CASH = "cash"
    IN_KIND = "in_kind"
    INSURANCE = "insurance"
    LOAN = "loan"
    SUBSIDY = "subsidy"


class ConflictRef(BaseModel):
    """Documented conflict / mutual-exclusivity reference to another scheme."""

    scheme_id: str = Field(..., min_length=1)
    reason_en: str
    reason_hi: str


class DocumentItem(BaseModel):
    """A required document for a scheme application."""

    name_en: str
    name_hi: str


class Scheme(BaseModel):
    """Structured government scheme definition loaded from data/schemes.json."""

    id: str = Field(..., min_length=1)
    name_en: str
    name_hi: str
    category: str
    description_en: str
    description_hi: str
    benefits: str
    benefit_type: Optional[Literal["cash", "in_kind", "insurance", "loan", "subsidy"]] = Field(
        default=None, description="Type of benefit for stacking optimization"
    )
    estimated_annual_value: Optional[float] = Field(
        default=None,
        ge=0,
        description="Documented estimated annual monetary value in INR, or null if not quantifiable",
    )
    conflicts_with: list[ConflictRef] = Field(
        default_factory=list,
        description="Schemes that generally cannot be taken simultaneously with this scheme",
    )
    stackable_notes: Optional[str] = Field(
        default=None, description="Short honest note about stacking / overlap"
    )
    eligibility_rules: list[EligibilityRule] = Field(default_factory=list)
    required_documents: list[DocumentItem] = Field(default_factory=list)
    how_to_apply: list[str] = Field(default_factory=list)
    apply_url: str
    source_url: str
    last_verified: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    form_fields: list[str] = Field(default_factory=list)
    needs_verification: bool = Field(default=False)


class RuleResult(BaseModel):
    """Outcome of evaluating a single EligibilityRule against a profile."""

    field: str
    operator: str
    expected_value: Any
    actual_value: Any
    status: Literal["pass", "fail", "missing"]
    label_en: str
    label_hi: str
    reason_en: str
    reason_hi: str
    change_hint_en: Optional[str] = None
    change_hint_hi: Optional[str] = None
    gap: Optional[float] = Field(
        default=None,
        description="Numeric difference between user value and required threshold for failed numeric rules",
    )
    gap_direction: Optional[Literal["over", "under"]] = Field(
        default=None,
        description="'over' if user value exceeds upper limit, 'under' if below minimum requirement",
    )
    needs_verification: bool = Field(
        default=False,
        description="True if this specific rule threshold should be verified against the official portal",
    )


class SchemeEvaluation(BaseModel):
    """Complete deterministic evaluation result for one scheme."""

    scheme_id: str
    scheme_name_en: str
    scheme_name_hi: str
    category: str
    status: EligibilityStatus
    confidence: ConfidenceLevel
    matched_rules: list[RuleResult] = Field(default_factory=list)
    failed_rules: list[RuleResult] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    missing_rules: list[RuleResult] = Field(default_factory=list)
    reasons_en: list[str] = Field(default_factory=list)
    reasons_hi: list[str] = Field(default_factory=list)
    what_to_change_en: list[str] = Field(default_factory=list)
    what_to_change_hi: list[str] = Field(default_factory=list)
    source_url: str
    apply_url: str
    last_verified: str
    needs_verification: bool = False
