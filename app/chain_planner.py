"""
API Chain Framework - Chain Planner
Creates execution plans using OpenAI based on intent analysis and available APIs.
"""

import json
import logging
import time
from typing import List, Dict, Any
from dataclasses import asdict
from openai import OpenAI

from .model import (
    ChainPlan, ChainStep, ChainContext, 
    IntentAnalysis, ApiDefinition, PlanCreationError
)

logger = logging.getLogger(__name__)

class ChainPlanner:
    """Creates execution plans using OpenAI"""
    
    def __init__(self, openai_api_key: str, model: str = "gpt-4", temperature: float = 0.1, use_mock: bool = False):
        self.use_mock = use_mock or openai_api_key == "mock-key"
        self.model = model
        self.temperature = temperature
        
        if not self.use_mock:
            self.client = OpenAI(api_key=openai_api_key)
        else:
            self.client = None
            logger.info("ChainPlanner initialized in mock mode")
        
    async def create_chain_plan(
        self, 
        intent_analysis: IntentAnalysis, 
        context: ChainContext,
        relevant_apis: List[ApiDefinition]
    ) -> ChainPlan:
        """Create an execution plan using OpenAI or mock planning"""
        
        if not relevant_apis:
            raise PlanCreationError(f"No APIs found for capability: {intent_analysis.intent}")
        
        if self.use_mock:
            return self._mock_create_chain_plan(intent_analysis, context, relevant_apis)
        
        # Prepare API descriptions for OpenAI
        api_descriptions = self._prepare_api_descriptions(relevant_apis)
        
        # Build the planning prompt
        system_prompt = self._build_planning_prompt(
            intent_analysis, context, api_descriptions
        )
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Create execution plan for: {context.user_intent}"}
                ],
                temperature=self.temperature,
                response_format={"type": "json_object"}
            )
            
            plan_data = json.loads(response.choices[0].message.content)
            
            # Convert to ChainPlan object
            plan = self._create_plan_from_data(plan_data, intent_analysis.confidence)
            
            logger.info(f"Created execution plan: {plan.description}")
            return plan
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse plan JSON: {e}")
            raise PlanCreationError(f"Invalid JSON response from OpenAI: {e}")
        except Exception as e:
            logger.error(f"Plan creation failed: {e}")
            raise PlanCreationError(f"Plan creation failed: {e}")
    
    def _mock_create_chain_plan(
        self, 
        intent_analysis: IntentAnalysis, 
        context: ChainContext,
        relevant_apis: List[ApiDefinition]
    ) -> ChainPlan:
        """Create a mock execution plan for testing/demo purposes"""
        
        # Use the first relevant API for simplicity
        api = relevant_apis[0]
        
        # Create a simple single-step plan
        step = ChainStep(
            step_id="step_1",
            api_id=api.id,
            description=f"Execute {api.name}",
            parameters=intent_analysis.parameters.copy(),
            expected_output=f"Result from {api.name}",
            dependencies=[],
            retry_count=0,
            timeout=30
        )
        
        # Add any missing required parameters with mock values
        for param in api.parameters:
            if param.required and param.name not in step.parameters:
                if param.type == "string":
                    step.parameters[param.name] = f"mock_{param.name}"
                elif param.type == "integer":
                    step.parameters[param.name] = 1
                elif param.type == "number":
                    step.parameters[param.name] = 1.0
                elif param.type == "boolean":
                    step.parameters[param.name] = False
        
        plan = ChainPlan(
            id=f"mock_plan_{int(time.time())}",
            description=f"Mock execution plan for {intent_analysis.intent}",
            steps=[step],
            expected_output=f"Successfully executed {api.name}",
            confidence=intent_analysis.confidence,
            estimated_duration=2.0
        )
        
        logger.info(f"Created mock execution plan: {plan.description}")
        return plan
    
    def _prepare_api_descriptions(self, apis: List[ApiDefinition]) -> List[Dict[str, Any]]:
        """Prepare API descriptions for OpenAI"""
        descriptions = []
        
        for api in apis:
            description = {
                "id": api.id,
                "name": api.name,
                "description": api.description,
                "method": api.method.value,
                "endpoint": api.endpoint,
                "parameters": [asdict(param) for param in api.parameters],
                "capabilities": api.capabilities,
                "dependencies": api.dependencies,
                "auth_required": api.auth_required,
                "rate_limit": api.rate_limit,
                "tags": api.tags
            }
            descriptions.append(description)
        
        return descriptions
    
    def _build_planning_prompt(
        self, 
        intent_analysis: IntentAnalysis, 
        context: ChainContext,
        api_descriptions: List[Dict[str, Any]]
    ) -> str:
        """Build the system prompt for plan creation"""
        
        return f"""
You are an expert API orchestration planner. Create an optimal execution plan for the given intent.

User Intent: {intent_analysis.intent}
Confidence: {intent_analysis.confidence}
Extracted Parameters: {json.dumps(intent_analysis.parameters)}
Extracted Entities: {json.dumps(intent_analysis.entities)}
Context: {json.dumps(intent_analysis.context)}
Current Variables: {json.dumps(context.variables)}

Available APIs:
{json.dumps(api_descriptions, indent=2)}

Planning Guidelines:
1. DEPENDENCIES: Execute dependency APIs first (check the dependencies field)
2. PARAMETER MAPPING: Map extracted parameters and entities to API parameters
3. OUTPUT MAPPING: Capture important response fields for subsequent steps
4. ERROR HANDLING: Choose appropriate error handling strategy for each step
5. CONDITIONS: Add conditions for steps that should only run under certain circumstances
6. VARIABLE REFERENCES: Use {{variable_name}} syntax for dynamic values

Error Handling Options:
- "stop": Stop execution if this step fails (default for critical steps)
- "skip": Continue execution even if this step fails
- "retry": Retry the step once before continuing

Variable Reference Examples:
- Use {{user_id}} to reference a user_id from context or previous steps
- Use {{email}} to reference an extracted email address
- Use {{order_id}} to reference an order ID from a previous API call

Respond with JSON in this exact format:
{{
    "description": "Human-readable description of what this plan will do",
    "steps": [
        {{
            "api_id": "api_identifier",
            "parameters": {{
                "param_name": "value_or_{{variable_reference}}"
            }},
            "output_mapping": {{
                "response_field": "context_variable_name"
            }},
            "condition": "optional_condition_like_{{user_id}}_is_not_None",
            "error_handling": "stop|skip|retry",
            "timeout": 30
        }}
    ],
    "expected_output": "Description of what the user should expect as the final result",
    "estimated_duration": 5.0
}}

Important Notes:
- Only use APIs that are provided in the available APIs list
- Ensure parameter names match exactly what the API expects
- Map response fields to meaningful variable names for chaining
- Consider the user's urgency level when setting timeouts
- Be specific about what the plan will accomplish
"""
    
    def _create_plan_from_data(self, plan_data: Dict[str, Any], confidence: float) -> ChainPlan:
        """Create ChainPlan object from parsed JSON data"""
        
        # Convert steps
        steps = []
        for step_data in plan_data.get("steps", []):
            step = ChainStep(
                api_id=step_data["api_id"],
                parameters=step_data.get("parameters", {}),
                output_mapping=step_data.get("output_mapping", {}),
                condition=step_data.get("condition"),
                error_handling=step_data.get("error_handling", "stop"),
                timeout=step_data.get("timeout", 30)
            )
            steps.append(step)
        
        plan = ChainPlan(
            id=f"plan_{int(time.time())}",
            description=plan_data.get("description", "Generated execution plan"),
            steps=steps,
            expected_output=plan_data.get("expected_output", "API execution result"),
            confidence=confidence,
            estimated_duration=plan_data.get("estimated_duration", 0.0)
        )
        
        return plan
    
    def validate_plan(self, plan: ChainPlan, available_apis: List[ApiDefinition]) -> List[str]:
        """Validate the created plan and return any issues"""
        issues = []
        api_ids = {api.id for api in available_apis}
        
        if not plan.steps:
            issues.append("Plan has no steps")
            return issues
        
        for i, step in enumerate(plan.steps):
            step_prefix = f"Step {i+1} ({step.api_id})"
            
            # Check if API exists
            if step.api_id not in api_ids:
                issues.append(f"{step_prefix}: API '{step.api_id}' not found")
                continue
            
            # Find the API definition
            api = next(api for api in available_apis if api.id == step.api_id)
            
            # Check required parameters
            required_params = {p.name for p in api.parameters if p.required}
            provided_params = set(step.parameters.keys())
            missing_params = required_params - provided_params
            
            if missing_params:
                issues.append(f"{step_prefix}: Missing required parameters: {missing_params}")
            
            # Check parameter types (basic validation)
            for param in api.parameters:
                if param.name in step.parameters:
                    value = step.parameters[param.name]
                    if not self._is_valid_parameter_value(value, param.type):
                        issues.append(f"{step_prefix}: Invalid type for parameter '{param.name}' (expected {param.type})")
        
        return issues
    
    def _is_valid_parameter_value(self, value: Any, expected_type: str) -> bool:
        """Basic parameter type validation"""
        if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
            # Variable reference - assume valid for now
            return True
        
        type_checks = {
            "string": lambda v: isinstance(v, str),
            "number": lambda v: isinstance(v, (int, float)),
            "integer": lambda v: isinstance(v, int),
            "boolean": lambda v: isinstance(v, bool),
            "array": lambda v: isinstance(v, list),
            "object": lambda v: isinstance(v, dict)
        }
        
        check_func = type_checks.get(expected_type.lower())
        if check_func:
            return check_func(value)
        
        # Unknown type - assume valid
        return True

class DependencyResolver:
    """Resolves API dependencies and determines execution order"""
    
    @staticmethod
    def resolve_dependencies(apis: List[ApiDefinition]) -> List[ApiDefinition]:
        """Sort APIs by dependency order"""
        resolved = []
        remaining = apis.copy()
        api_dict = {api.id: api for api in apis}
        
        # Keep resolving until all APIs are processed
        while remaining:
            # Find APIs with no unresolved dependencies
            ready_apis = []
            for api in remaining:
                deps_resolved = all(
                    dep_id in [r.id for r in resolved] or dep_id not in api_dict
                    for dep_id in api.dependencies
                )
                if deps_resolved:
                    ready_apis.append(api)
            
            if not ready_apis:
                # Circular dependency or missing dependency
                logger.warning("Circular dependency detected or missing dependency")
                # Add remaining APIs anyway
                ready_apis = remaining
            
            # Add ready APIs to resolved list
            resolved.extend(ready_apis)
            
            # Remove from remaining
            for api in ready_apis:
                remaining.remove(api)
        
        return resolved
    
    @staticmethod
    def check_circular_dependencies(apis: List[ApiDefinition]) -> List[str]:
        """Check for circular dependencies"""
        issues = []
        api_dict = {api.id: api for api in apis}
        
        def has_circular_dep(api_id: str, visited: set) -> bool:
            if api_id in visited:
                return True
            
            api = api_dict.get(api_id)
            if not api:
                return False
            
            visited.add(api_id)
            
            for dep_id in api.dependencies:
                if has_circular_dep(dep_id, visited.copy()):
                    return True
            
            return False
        
        for api in apis:
            if has_circular_dep(api.id, set()):
                issues.append(f"Circular dependency detected for API: {api.id}")
        
        return issues

class PlanOptimizer:
    """Optimizes execution plans for better performance"""
    
    @staticmethod
    def optimize_plan(plan: ChainPlan) -> ChainPlan:
        """Optimize the execution plan"""
        optimized_steps = []
        
        # Remove duplicate steps
        seen_combinations = set()
        for step in plan.steps:
            combination = (step.api_id, frozenset(step.parameters.items()))
            if combination not in seen_combinations:
                optimized_steps.append(step)
                seen_combinations.add(combination)
            else:
                logger.info(f"Removed duplicate step: {step.api_id}")
        
        # Optimize timeouts based on API complexity
        for step in optimized_steps:
            if step.error_handling == "retry":
                # Increase timeout for retry steps
                step.timeout = max(step.timeout, 45)
            elif len(step.parameters) > 5:
                # Increase timeout for complex requests
                step.timeout = max(step.timeout, 60)
        
        # Update estimated duration
        estimated_duration = sum(step.timeout for step in optimized_steps)
        
        return ChainPlan(
            id=plan.id,
            description=plan.description,
            steps=optimized_steps,
            expected_output=plan.expected_output,
            confidence=plan.confidence,
            estimated_duration=estimated_duration,
            created_at=plan.created_at
        )
    
    @staticmethod
    def can_parallelize_steps(step1: ChainStep, step2: ChainStep) -> bool:
        """Check if two steps can be executed in parallel"""
        # Steps can be parallel if:
        # 1. They use different APIs
        # 2. Neither depends on the other's output
        # 3. Neither has conditions that depend on the other
        
        if step1.api_id == step2.api_id:
            return False
        
        # Check if step2 uses any outputs from step1
        step1_outputs = set(step1.output_mapping.values())
        step2_params = set(str(v) for v in step2.parameters.values())
        
        for output_var in step1_outputs:
            if f"{{{output_var}}}" in step2_params:
                return False
        
        return True