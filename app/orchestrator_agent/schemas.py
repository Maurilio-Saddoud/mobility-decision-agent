from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from fastapi import Form, File, UploadFile

class ChatRequest(BaseModel):
    input: str = Form(...)
    model: str = Form(default="o4-mini")
    previous_response_id: Optional[str] = Form(None)
    file_ids: Optional[str] = Form("[]")
    tools: Optional[str] = Form("[]")
    include: Optional[str] = Form("[]")
    files: Optional[List[UploadFile]] = File(None)

# Mobility Decision Schemas
class MobilityScenario(BaseModel):
    """Schema for mobility scenario analysis."""
    scenario: str = Field(..., description="The mobility scenario being analyzed")
    location: str = Field(..., description="Target location for the scenario")
    role_level: str = Field(..., description="Experience level of the role")
    total_cost_estimate: str = Field(..., description="Estimated total cost")
    deployment_timeline: str = Field(..., description="Estimated deployment timeline")
    break_even_months: int = Field(..., description="Months to break even")
    brand_brag_score: int = Field(ge=1, le=10, description="Brand impact score (1-10)")
    pe_risk_flag: str = Field(..., description="PE risk assessment")
     