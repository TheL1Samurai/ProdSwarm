from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

class LifecycleBase(BaseModel):
    """Pydantic model corresponding to the LifecycleMixin."""
    id: Optional[int] = Field(default=None, exclude=True)
    created_at: Optional[datetime] = Field(default=None, exclude=True)
    updated_at: Optional[datetime] = Field(default=None, exclude=True)
    lifecycle_state: str = Field(default='Draft', exclude=True)
    revision: int = Field(default=1, exclude=True)
    name: str
    description: Optional[str] = None
    
    model_config = ConfigDict(from_attributes=True)

class TestCaseBase(LifecycleBase):
    """Pydantic model corresponding to the TestCaseMixin."""
    test_type: str = Field(default='Manual', exclude=True)
    steps: Optional[str] = None
    expected_results: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    actual_results: Optional[str] = Field(default=None, exclude=True)
    status: str = Field(default='Not Run', exclude=True)

class ProjectSchema(LifecycleBase):
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    budget: Optional[float] = None
    project_status: str = 'Draft' # Draft, Initial Design, Design Iteration, Validation, Release
    iteration_number: int = 0

from typing import Optional, List

class RequirementSchema(LifecycleBase):
    req_type: Optional[str] = None
    priority: str = 'Medium'
    source: Optional[str] = None
    rationale: Optional[str] = None
    verification_method: Optional[str] = None
    project_id: int

class RequirementListSchema(BaseModel):
    requirements: List[RequirementSchema]

class AcceptanceTestCaseSchema(TestCaseBase):
    requirement_id: int

class AcceptanceTestCaseListSchema(BaseModel):
    test_cases: List[AcceptanceTestCaseSchema]

class SystemArchitectureSchema(LifecycleBase):
    architecture_type: Optional[str] = None
    diagram_url: Optional[str] = None
    complexity_score: Optional[int] = None
    project_id: int

class SystemTestCaseSchema(TestCaseBase):
    architecture_id: int

class SystemModuleSchema(LifecycleBase):
    module_type: Optional[str] = None
    interface_specifications: Optional[str] = None
    weight_estimate: Optional[float] = None
    power_estimate: Optional[float] = None
    architecture_id: int

class IntegrationTestCaseSchema(TestCaseBase):
    module_id: int

class CADModelSchema(LifecycleBase):
    file_format: Optional[str] = None
    storage_url: Optional[str] = None
    material: Optional[str] = None
    mass: Optional[float] = None
    volume: Optional[float] = None
    pycatia_code: Optional[str] = None
    module_id: int

class UnitTestCaseSchema(TestCaseBase):
    cad_model_id: int

class SimulationSchema(LifecycleBase):
    sim_type: Optional[str] = None
    boundary_conditions: Optional[str] = None
    solver_settings: Optional[str] = None
    results_url: Optional[str] = None
    cad_model_id: int
