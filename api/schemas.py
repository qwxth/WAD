from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime


# ========== USER ==========
class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6)


class UserLoginRequest(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    created_at: datetime

    class Config:
        from_attributes = True


# ========== PATTERN ==========
class PatternAttributeChange(BaseModel):
    attribute_id: int = Field(gt=0)
    value: str | None = Field(max_length=500)


class PatternPublishRequest(BaseModel):
    pattern_name: Optional[str] = None
    requests_per_second: int = Field(..., gt=0)
    peak_multiplier: float = Field(..., gt=0)
    duration_hours: int = Field(..., gt=0)
    request_count_stddev: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    description: Optional[str] = ""
    use_case: Optional[str] = None
    base_cpu_cores: Optional[int] = None
    base_ram_gb: Optional[int] = None
    attributes: list[PatternAttributeChange] | None = None


class PatternResponse(BaseModel):
    id: int
    pattern_name: str
    pattern_code: str
    status: str
    expected_request_count: Optional[int]
    request_count_stddev: float | None = None
    average_request_count: Optional[int]
    requests_per_second: Optional[int]
    peak_multiplier: Optional[float]
    duration_hours: Optional[int]
    description: Optional[str]
    use_case: Optional[str]
    image_url: Optional[str]
    video_url: Optional[str]
    base_cpu_cores: Optional[int]
    base_ram_gb: Optional[int]
    created_at: datetime
    published_at: datetime | None = None
    creator_id: int
    likes_count: int = 0
    is_owner: int = 0
    is_liked: int = 0

    class Config:
        from_attributes = True


class PatternListResponse(BaseModel):
    items: List[PatternResponse]
    total: int


class PatternAttributeResponse(BaseModel):
    attribute_id: int
    name: str
    value: str | None


class LikeRequest(BaseModel):
    value: int = Field(..., ge=0, le=1)


class MessageResponse(BaseModel):
    message: str
