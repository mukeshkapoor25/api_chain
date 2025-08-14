from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import asyncio
import os
from datetime import datetime

from .framework import ApiChainFramework
from .storage import InMemoryApiStorage
from .model import ApiDefinition, ApiParameter, ApiMethod

app = FastAPI(
    title="API Chain Framework",
    description="Orchestrate API calls through natural language intents",
    version="1.0.0"
)

# Initialize framework with in-memory storage for demo
storage = InMemoryApiStorage()
framework = None

# In-memory API registry (will be replaced with framework storage)
api_registry: List[Dict[str, Any]] = []

@app.on_event("startup")
async def startup_event():
    """Initialize the framework on startup"""
    global framework
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        print("Warning: OPENAI_API_KEY not found. Using mock responses.")
    
    framework = ApiChainFramework(
        openai_api_key=openai_key or "mock-key",
        storage=storage,
        use_mock_executor=not bool(openai_key)
    )
    await framework.initialize()
    
    # Register some sample APIs for demonstration
    await _register_sample_apis()

async def _register_sample_apis():
    """Register sample APIs for demonstration"""
    sample_apis = [
        ApiDefinition(
            id="create_order",
            name="Create Order",
            description="Create a new order in the e-commerce system",
            endpoint="https://api.example.com/orders",
            method=ApiMethod.POST,
            parameters=[
                ApiParameter(name="user_id", type="string", required=True, description="User ID"),
                ApiParameter(name="product_id", type="string", required=True, description="Product ID"),
                ApiParameter(name="quantity", type="integer", required=False, default=1, description="Quantity"),
                ApiParameter(name="notes", type="string", required=False, description="Order notes")
            ],
            headers={"Content-Type": CONTENT_TYPE_JSON},
            capabilities=["create_order", "place_order", "buy"],
            dependencies=[],
            auth_required=True,
            rate_limit=100,
            tags=["ecommerce", "orders"]
        ),
        ApiDefinition(
            id="send_notification",
            name="Send Notification",
            description="Send notification to user via email or SMS",
            endpoint="https://api.example.com/notifications",
            method=ApiMethod.POST,
            parameters=[
                ApiParameter(name="user_id", type="string", required=True, description="Target user ID"),
                ApiParameter(name="message", type="string", required=True, description="Notification message"),
                ApiParameter(name="type", type="string", required=False, default="email", description="Notification type: email or sms"),
                ApiParameter(name="urgent", type="boolean", required=False, default=False, description="Mark as urgent")
            ],
            headers={"Content-Type": CONTENT_TYPE_JSON},
            capabilities=["send_notification", "notify", "alert", "message"],
            dependencies=[],
            auth_required=True,
            rate_limit=500,
            tags=["communication", "notifications"]
        ),
        ApiDefinition(
            id="get_user",
            name="Get User Details",
            description="Retrieve user information by ID",
            endpoint="https://api.example.com/users/{user_id}",
            method=ApiMethod.GET,
            parameters=[
                ApiParameter(name="user_id", type="string", required=True, description="User ID")
            ],
            headers={"Content-Type": CONTENT_TYPE_JSON},
            capabilities=["get_user", "find_user", "user_info"],
            dependencies=[],
            auth_required=True,
            rate_limit=1000,
            tags=["users", "profile"]
        ),
        ApiDefinition(
            id="process_payment",
            name="Process Payment",
            description="Process payment for an order",
            endpoint="https://api.example.com/payments",
            method=ApiMethod.POST,
            parameters=[
                ApiParameter(name="order_id", type="string", required=True, description="Order ID"),
                ApiParameter(name="amount", type="number", required=True, description="Payment amount"),
                ApiParameter(name="payment_method", type="string", required=True, description="Payment method"),
                ApiParameter(name="customer_id", type="string", required=True, description="Customer ID")
            ],
            headers={"Content-Type": CONTENT_TYPE_JSON},
            capabilities=["process_payment", "pay", "payment", "charge"],
            dependencies=["create_order"],
            auth_required=True,
            rate_limit=200,
            tags=["payments", "billing"]
        )
    ]
    
    for api in sample_apis:
        await framework.register_api(api)

class ApiDefinitionModel(BaseModel):
    id: str
    name: str
    description: str
    endpoint: str
    method: str
    parameters: Optional[List[Dict[str, Any]]] = []
    headers: Optional[Dict[str, Any]] = {}
    capabilities: List[str]
    tags: Optional[List[str]] = []
    auth_required: Optional[bool] = False
    rate_limit: Optional[int] = 60

class IntentRequest(BaseModel):
    intent: str
    context: Optional[Dict[str, Any]] = {}

class IntentResponse(BaseModel):
    success: bool
    result: Optional[Any] = None
    plan_description: Optional[str] = None
    execution_time: Optional[float] = None
    step_count: Optional[int] = None
    error: Optional[str] = None
    context_variables: Optional[Dict[str, Any]] = {}
    execution_log: Optional[List[Dict[str, Any]]] = []

class AnalyzeIntentRequest(BaseModel):
    intent: str

class AnalyzeIntentResponse(BaseModel):
    intent: str
    confidence: float
    parameters: Dict[str, Any]
    entities: Dict[str, str]
    context: Dict[str, str]

class CreatePlanRequest(BaseModel):
    intent: str
    analysis: Dict[str, Any]
    context: Optional[Dict[str, Any]] = {}

class CreatePlanResponse(BaseModel):
    plan_id: str
    description: str
    steps: List[Dict[str, Any]]
    expected_output: str
    confidence: float
    estimated_duration: float

# Constants
CONTENT_TYPE_JSON = "application/json"
FRAMEWORK_NOT_INITIALIZED = "Framework not initialized"

@app.get("/apis", response_model=List[ApiDefinitionModel])
async def list_apis():
    """
    Get all registered APIs from the framework.
    Returns a list of all APIs that have been registered with the system.
    """
    if not framework:
        raise HTTPException(status_code=500, detail=FRAMEWORK_NOT_INITIALIZED)
    
    try:
        # Get all APIs from the framework's storage
        apis = await framework.api_registry.get_all_apis()
        
        # Convert ApiDefinition objects to ApiDefinitionModel for response
        api_models = []
        for api in apis:
            api_model = ApiDefinitionModel(
                id=api.id,
                name=api.name,
                description=api.description,
                endpoint=api.endpoint,
                method=api.method.value,  # Convert enum to string
                parameters=[{
                    "name": param.name,
                    "type": param.type,
                    "required": param.required,
                    "default": param.default,
                    "description": param.description
                } for param in api.parameters],
                headers=api.headers,
                capabilities=api.capabilities,
                tags=api.tags,
                auth_required=api.auth_required,
                rate_limit=api.rate_limit
            )
            api_models.append(api_model)
        
        return api_models
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve APIs: {str(e)}")

@app.post("/apis", response_model=ApiDefinitionModel)
def register_api(api: ApiDefinitionModel):
    if any(a['id'] == api.id for a in api_registry):
        raise HTTPException(status_code=400, detail="API with this ID already exists.")
    api_registry.append(api.dict())
    return api

@app.get("/apis/{api_id}", response_model=ApiDefinitionModel)
def get_api(api_id: str):
    for api in api_registry:
        if api['id'] == api_id:
            return api
    raise HTTPException(status_code=404, detail="API not found.")

@app.delete("/apis/{api_id}")
def delete_api(api_id: str):
    global api_registry
    api_registry = [api for api in api_registry if api['id'] != api_id]
    return {"detail": "API deleted."}

# ====== INTENT PROCESSING ENDPOINTS ======

@app.post("/intent/execute", response_model=IntentResponse)
async def execute_intent(request: IntentRequest):
    """
    Execute a user intent through the API chain framework.
    This is the main endpoint that processes natural language intents.
    
    Example:
    POST /intent/execute
    {
        "intent": "Create order for product ABC123 and notify customer",
        "context": {
            "user_id": "12345",
            "customer_email": "user@example.com"
        }
    }
    """
    if not framework:
        raise HTTPException(status_code=500, detail=FRAMEWORK_NOT_INITIALIZED)
    
    try:
        result = await framework.execute(
            user_intent=request.intent,
            initial_context=request.context
        )
        
        return IntentResponse(
            success=result.success,
            result=result.result,
            plan_description=result.plan.description if result.plan else None,
            execution_time=result.execution_time,
            step_count=result.step_count,
            error=result.error,
            context_variables=result.context.variables if result.context else {},
            execution_log=result.context.execution_log if result.context else []
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Intent execution failed: {str(e)}")

@app.post("/intent/analyze", response_model=AnalyzeIntentResponse)
async def analyze_intent(request: AnalyzeIntentRequest):
    """
    Analyze user intent without executing it.
    Returns the intent analysis including confidence, parameters, and entities.
    
    Example:
    POST /intent/analyze
    {
        "intent": "Create order for product ABC123 and notify customer"
    }
    """
    if not framework:
        raise HTTPException(status_code=500, detail=FRAMEWORK_NOT_INITIALIZED)
    
    try:
        capabilities = await framework.get_capabilities()
        analysis = await framework.intent_analyzer.analyze_intent(
            request.intent, 
            capabilities
        )
        
        return AnalyzeIntentResponse(
            intent=analysis.intent,
            confidence=analysis.confidence,
            parameters=analysis.parameters,
            entities=analysis.entities,
            context=analysis.context
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Intent analysis failed: {str(e)}")

@app.post("/intent/plan", response_model=CreatePlanResponse)
async def create_execution_plan(request: CreatePlanRequest):
    """
    Create an execution plan for a given intent analysis.
    This endpoint shows what APIs would be called and in what order.
    
    Example:
    POST /intent/plan
    {
        "intent": "Create order for product ABC123 and notify customer",
        "analysis": {
            "intent": "create_order",
            "confidence": 0.9,
            "parameters": {"product_id": "ABC123"},
            "entities": {"product": "ABC123"},
            "context": {"urgency": "medium"}
        },
        "context": {"user_id": "12345"}
    }
    """
    if not framework:
        raise HTTPException(status_code=500, detail=FRAMEWORK_NOT_INITIALIZED)
    
    try:
        # Convert analysis dict to IntentAnalysis object
        from .model import IntentAnalysis, ChainContext
        
        intent_analysis = IntentAnalysis(
            intent=request.analysis["intent"],
            confidence=request.analysis["confidence"],
            parameters=request.analysis.get("parameters", {}),
            entities=request.analysis.get("entities", {}),
            context=request.analysis.get("context", {})
        )
        
        chain_context = ChainContext(
            user_intent=request.intent,
            variables=request.context
        )
        
        # Get relevant APIs
        relevant_apis = await framework.api_registry.get_apis_by_capability(
            intent_analysis.intent
        )
        
        if not relevant_apis:
            raise HTTPException(
                status_code=404, 
                detail=f"No APIs found for capability: {intent_analysis.intent}"
            )
        
        # Create execution plan
        plan = await framework.chain_planner.create_chain_plan(
            intent_analysis, chain_context, relevant_apis
        )
        
        return CreatePlanResponse(
            plan_id=plan.id,
            description=plan.description,
            steps=[step.to_dict() for step in plan.steps],
            expected_output=plan.expected_output,
            confidence=plan.confidence,
            estimated_duration=plan.estimated_duration
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Plan creation failed: {str(e)}")

@app.get("/capabilities")
async def get_capabilities():
    """
    Get all available capabilities from registered APIs.
    This shows what kinds of intents the system can handle.
    """
    if not framework:
        raise HTTPException(status_code=500, detail=FRAMEWORK_NOT_INITIALIZED)
    
    try:
        capabilities = await framework.get_capabilities()
        return {"capabilities": capabilities}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get capabilities: {str(e)}")

@app.get("/framework/info")
async def get_framework_info():
    """
    Get framework information and status.
    """
    if not framework:
        return {"error": FRAMEWORK_NOT_INITIALIZED}
    
    return framework.get_framework_info()

@app.get("/framework/stats")
async def get_framework_stats():
    """
    Get API registry statistics.
    """
    if not framework:
        raise HTTPException(status_code=500, detail=FRAMEWORK_NOT_INITIALIZED)
    
    try:
        stats = await framework.get_api_stats()
        return stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")

# ====== SAMPLE INTENT EXAMPLES ======

@app.get("/examples/intents")
async def get_intent_examples():
    """
    Get example intents that can be processed by the system.
    """
    return {
        "examples": [
            {
                "intent": "Create order for product ABC123 and notify customer",
                "description": "Creates an order and sends a notification",
                "expected_capabilities": ["create_order", "send_notification"],
                "context_example": {
                    "user_id": "12345",
                    "customer_email": "user@example.com",
                    "product_id": "ABC123",
                    "quantity": 1
                }
            },
            {
                "intent": "Find user john@example.com and process payment for $99.99",
                "description": "Looks up user and processes payment",
                "expected_capabilities": ["get_user", "process_payment"],
                "context_example": {
                    "email": "john@example.com",
                    "amount": 99.99,
                    "payment_method": "credit_card"
                }
            },
            {
                "intent": "Send urgent notification to user 12345 about order confirmation",
                "description": "Sends an urgent notification to a specific user",
                "expected_capabilities": ["send_notification"],
                "context_example": {
                    "user_id": "12345",
                    "message": "Your order has been confirmed!",
                    "urgent": True
                }
            },
            {
                "intent": "Create order and process payment",
                "description": "Creates an order and immediately processes payment",
                "expected_capabilities": ["create_order", "process_payment"],
                "context_example": {
                    "user_id": "12345",
                    "product_id": "ABC123",
                    "amount": 29.99,
                    "payment_method": "paypal"
                }
            }
        ]
    }