"""
API Chain Framework - Data Models
Contains all data structures and models used throughout the framework.
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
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
    """Represents an API parameter definition"""
    name: str
    type: str
    required: bool
    description: str
    default: Any = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "name": self.name,
            "type": self.type,
            "required": self.required,
            "description": self.description,
            "default": self.default
        }

@dataclass
class ApiDefinition:
    """Complete API definition with metadata"""
    id: str
    name: str
    description: str
    endpoint: str
    method: ApiMethod
    parameters: List[ApiParameter]
    headers: Dict[str, str]
    capabilities: List[str]
    dependencies: List[str] = field(default_factory=list)
    auth_required: bool = False
    rate_limit: int = 60  # requests per minute
    tags: List[str] = field(default_factory=list)
    version: str = "1.0"
    active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "endpoint": self.endpoint,
            "method": self.method.value,
            "parameters": [param.to_dict() for param in self.parameters],
            "headers": self.headers,
            "capabilities": self.capabilities,
            "dependencies": self.dependencies,
            "auth_required": self.auth_required,
            "rate_limit": self.rate_limit,
            "tags": self.tags,
            "version": self.version,
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

@dataclass
class ChainStep:
    def __init__(self,
                 step_id=None,
                 api_id=None,
                 parameters=None,
                 output_mapping=None,
                 condition=None,
                 error_handling="stop",
                 retry_count=0,
                 timeout=30,
                 description=None,
                 expected_output=None,
                 dependencies=None,
                 action=None,
                 inputs=None):
        self.step_id = step_id
        self.api_id = api_id
        self.parameters = parameters or {}
        self.output_mapping = output_mapping or {}
        self.condition = condition
        self.error_handling = error_handling
        self.retry_count = retry_count
        self.timeout = timeout
        self.description = description
        self.expected_output = expected_output
        self.dependencies = dependencies or []
        self.action = action
        self.inputs = inputs or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_id": self.step_id,
            "api_id": self.api_id,
            "parameters": self.parameters,
            "output_mapping": self.output_mapping,
            "condition": self.condition,
            "error_handling": self.error_handling,
            "retry_count": self.retry_count,
            "timeout": self.timeout,
            "description": self.description,
            "expected_output": self.expected_output,
            "dependencies": self.dependencies,
            "action": self.action,
            "inputs": self.inputs
        }

@dataclass
class ChainContext:
    """Execution context for API chains"""
    user_intent: str
    variables: Dict[str, Any] = field(default_factory=dict)
    step_results: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_log: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_log_entry(self, entry_type: str, **kwargs):
        """Add an entry to the execution log"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "type": entry_type,
            **kwargs
        }
        self.execution_log.append(entry)
    
    def set_variable(self, name: str, value: Any):
        """Set a context variable"""
        self.variables[name] = value
        self.add_log_entry("variable_set", name=name, value=str(value)[:100])
    
    def get_variable(self, name: str, default: Any = None) -> Any:
        """Get a context variable"""
        return self.variables.get(name, default)

@dataclass
class ChainPlan:
    """Complete execution plan for API chain"""
    id: str
    description: str
    steps: List[ChainStep]
    expected_output: str
    confidence: float
    estimated_duration: float = 0.0  # seconds
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "id": self.id,
            "description": self.description,
            "steps": [step.to_dict() for step in self.steps],
            "expected_output": self.expected_output,
            "confidence": self.confidence,
            "estimated_duration": self.estimated_duration,
            "created_at": self.created_at.isoformat()
        }

@dataclass
class ExecutionResult:
    """Result of API chain execution"""
    success: bool
    result: Any = None
    plan: Optional[ChainPlan] = None
    context: Optional[ChainContext] = None
    execution_time: float = 0.0
    error: Optional[str] = None
    step_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "success": self.success,
            "result": self.result,
            "plan": self.plan.to_dict() if self.plan else None,
            "execution_time": self.execution_time,
            "error": self.error,
            "step_count": self.step_count,
            "context_variables": self.context.variables if self.context else {},
            "execution_log": self.context.execution_log if self.context else []
        }

@dataclass
class IntentAnalysis:
    """Result of intent analysis"""
    intent: str
    confidence: float
    parameters: Dict[str, Any]
    entities: Dict[str, str]
    context: Dict[str, str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "intent": self.intent,
            "confidence": self.confidence,
            "parameters": self.parameters,
            "entities": self.entities,
            "context": self.context
        }

@dataclass
class ApiStats:
    """API registry statistics"""
    total_apis: int
    active_apis: int
    inactive_apis: int
    total_capabilities: int
    top_tags: List[tuple]
    cache_size: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "total_apis": self.total_apis,
            "active_apis": self.active_apis,
            "inactive_apis": self.inactive_apis,
            "total_capabilities": self.total_capabilities,
            "top_tags": self.top_tags,
            "cache_size": self.cache_size
        }

# Error classes
class ApiChainError(Exception):
    """Base exception for API chain framework"""
    pass

class ApiNotFoundError(ApiChainError):
    """Raised when an API is not found"""
    pass

class IntentAnalysisError(ApiChainError):
    """Raised when intent analysis fails"""
    pass

class PlanCreationError(ApiChainError):
    """Raised when plan creation fails"""
    pass

class ExecutionError(ApiChainError):
    """Raised when execution fails"""
    pass

class StorageError(ApiChainError):
    """Raised when storage operations fail"""
    pass