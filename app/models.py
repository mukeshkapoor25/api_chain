"""
API Chain Framework - Data Models
Core data models for API definitions and framework operations.
"""

from enum import Enum
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime


class ApiMethod(Enum):
    """HTTP methods supported by APIs"""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"


@dataclass
class ApiParameter:
    """API parameter definition"""
    name: str
    type: str
    required: bool = False
    description: str = ""
    default: Any = None


@dataclass
class ApiDefinition:
    """Complete API definition"""
    id: str
    name: str
    description: str
    endpoint: str
    method: ApiMethod
    parameters: List[ApiParameter]
    headers: Dict[str, str]
    capabilities: List[str]
    dependencies: List[str]
    auth_required: bool = False
    rate_limit: int = 60
    tags: List[str] = None
    version: str = "1.0"
    active: bool = True
    created_at: Optional[datetime] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.created_at is None:
            self.created_at = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "endpoint": self.endpoint,
            "method": self.method.value,
            "parameters": [
                {
                    "name": p.name,
                    "type": p.type,
                    "required": p.required,
                    "description": p.description,
                    "default": p.default
                } for p in self.parameters
            ],
            "headers": self.headers,
            "capabilities": self.capabilities,
            "dependencies": self.dependencies,
            "auth_required": self.auth_required,
            "rate_limit": self.rate_limit,
            "tags": self.tags,
            "version": self.version,
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


@dataclass
class ApiStats:
    """API registry statistics"""
    total_apis: int
    active_apis: int
    inactive_apis: int
    total_capabilities: int
    cache_size: int
    top_tags: List[tuple]


@dataclass
class ExecutionStep:
    """Single execution step in an API chain"""
    api_id: str
    parameters: Dict[str, Any]
    output_mapping: Optional[Dict[str, str]] = None
    condition: Optional[str] = None
    error_handling: str = "continue"


@dataclass
class ExecutionPlan:
    """Complete execution plan for an intent"""
    description: str
    steps: List[ExecutionStep]
    confidence: float
    expected_output: str


@dataclass
class ExecutionContext:
    """Runtime context for execution"""
    variables: Dict[str, Any]
    execution_log: List[Dict[str, Any]]
    
    def __post_init__(self):
        if self.variables is None:
            self.variables = {}
        if self.execution_log is None:
            self.execution_log = []


@dataclass
class ExecutionResult:
    """Result of intent execution"""
    success: bool
    result: Any = None
    error: Optional[str] = None
    execution_time: float = 0.0
    step_count: int = 0
    plan: Optional[ExecutionPlan] = None
    context: Optional[ExecutionContext] = None
