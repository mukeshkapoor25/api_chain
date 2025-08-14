"""
API Chain Framework - Main Framework Class
Orchestrates all components to execute user intents through API chains.
"""

import logging
import time
from datetime import datetime
from typing import Dict, List, Any, Optional

from .model import (
    ChainContext, ExecutionResult, ApiDefinition,
    ApiChainError, ExecutionError
)
from .storage import ApiStorage
from .intent_analyzer import IntentAnalyzer
from .chain_planner import ChainPlanner
from .api_executor import ApiExecutor, MockApiExecutor
from .registry import ExternalApiRegistry

logger = logging.getLogger(__name__)

class ApiChainFramework:
    """Main framework class that orchestrates API chain execution"""
    
    def __init__(
        self, 
        openai_api_key: str, 
        storage: ApiStorage, 
        model: str = "gpt-4",
        use_mock_executor: bool = False
    ):
        self.openai_api_key = openai_api_key
        self.model = model
        self.use_mock_executor = use_mock_executor
        
        # Initialize components
        self.intent_analyzer = IntentAnalyzer(openai_api_key, model, use_mock=use_mock_executor)
        self.api_registry = ExternalApiRegistry(storage)
        self.chain_planner = ChainPlanner(openai_api_key, model, use_mock=use_mock_executor)
        
        # Execution state
        self.is_initialized = False
        
    async def initialize(self):
        """Initialize the framework and all components"""
        try:
            await self.api_registry.initialize()
            self.is_initialized = True
            logger.info("ApiChainFramework initialized successfully")
        except Exception as e:
            logger.error(f"Framework initialization failed: {e}")
            raise ApiChainError(f"Framework initialization failed: {e}")
        
    async def cleanup(self):
        """Cleanup framework resources"""
        try:
            await self.api_registry.cleanup()
            self.is_initialized = False
            logger.info("ApiChainFramework cleanup completed")
        except Exception as e:
            logger.error(f"Framework cleanup failed: {e}")
    
    async def execute(
        self, 
        user_intent: str, 
        initial_context: Dict[str, Any] = None
    ) -> ExecutionResult:
        """Execute user intent through API chain"""
        
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized. Call initialize() first.")
        
        start_time = time.time()
        
        # Initialize execution context
        context = ChainContext(
            user_intent=user_intent,
            variables=initial_context or {},
            step_results={},
            metadata={"start_time": datetime.now().isoformat()},
            execution_log=[]
        )
        
        try:
            # Step 1: Analyze user intent
            context.add_log_entry("intent_analysis_start")
            capabilities = await self.api_registry.get_capabilities()
            intent_analysis = await self.intent_analyzer.analyze_intent(
                user_intent, capabilities
            )
            
            context.add_log_entry(
                "intent_analysis_complete",
                intent=intent_analysis.intent,
                confidence=intent_analysis.confidence
            )
            
            # Update context with extracted parameters and entities
            context.variables.update(intent_analysis.parameters)
            context.variables.update(intent_analysis.entities)
            
            # Step 2: Get relevant APIs
            relevant_apis = await self.api_registry.get_apis_by_capability(
                intent_analysis.intent
            )
            
            if not relevant_apis:
                return ExecutionResult(
                    success=False,
                    error=f"No APIs found for capability: {intent_analysis.intent}",
                    context=context,
                    execution_time=time.time() - start_time
                )
            
            context.add_log_entry(
                "apis_found",
                count=len(relevant_apis),
                apis=[api.id for api in relevant_apis]
            )
            
            # Step 3: Create execution plan
            context.add_log_entry("plan_creation_start")
            plan = await self.chain_planner.create_chain_plan(
                intent_analysis, context, relevant_apis
            )
            
            context.add_log_entry(
                "plan_creation_complete",
                plan_id=plan.id,
                steps_count=len(plan.steps)
            )
            
            # Step 4: Execute plan
            context.add_log_entry("execution_start")
            final_result = await self._execute_plan(plan, context, relevant_apis)
            
            context.metadata["end_time"] = datetime.now().isoformat()
            execution_time = time.time() - start_time
            
            context.add_log_entry(
                "execution_complete",
                execution_time=execution_time,
                final_result_preview=str(final_result)[:200] if final_result else None
            )
            
            return ExecutionResult(
                success=True,
                result=final_result,
                plan=plan,
                context=context,
                execution_time=execution_time,
                step_count=len(plan.steps)
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            context.add_log_entry("execution_error", error=str(e))
            
            logger.error(f"Execution failed: {e}")
            
            return ExecutionResult(
                success=False,
                error=str(e),
                context=context,
                execution_time=execution_time
            )
    
    async def _execute_plan(
        self, 
        plan, 
        context: ChainContext, 
        available_apis: List[ApiDefinition]
    ) -> Any:
        """Execute the chain plan"""
        
        # Create API lookup for faster access
        api_lookup = {api.id: api for api in available_apis}
        
        # Choose executor type
        if self.use_mock_executor:
            executor_class = MockApiExecutor
            logger.info("Using mock executor for API calls")
        else:
            executor_class = ApiExecutor
            logger.info("Using real executor for API calls")
        
        final_result = None
        
        async with executor_class() as executor:
            for i, step in enumerate(plan.steps):
                context.add_log_entry(
                    "step_start",
                    step_index=i,
                    api_id=step.api_id
                )
                
                # Check step condition if exists
                if step.condition and not self._evaluate_condition(step.condition, context):
                    context.add_log_entry(
                        "step_skipped",
                        step_index=i,
                        reason="condition_failed",
                        condition=step.condition
                    )
                    continue
                
                # Get API definition
                api = api_lookup.get(step.api_id)
                if not api:
                    error_msg = f"API not found: {step.api_id}"
                    context.add_log_entry("step_error", error=error_msg)
                    raise ExecutionError(error_msg)
                
                # Execute step
                try:
                    step_result = await executor.execute_step(step, context, api)
                    context.step_results[f"step_{i}"] = step_result
                    
                    # Last successful step result becomes final result
                    if step_result is not None:
                        final_result = step_result
                        
                except Exception as e:
                    if step.error_handling == "skip":
                        logger.warning(f"Skipped failed step {i}: {e}")
                        continue
                    else:
                        raise
        
        return final_result
    
    def _evaluate_condition(self, condition: str, context: ChainContext) -> bool:
        """Evaluate step condition safely"""
        try:
            # Simple condition evaluation - replace with safer evaluator in production
            for var_name, var_value in context.variables.items():
                condition = condition.replace(f"{{{var_name}}}", str(var_value))
            
            # Basic condition evaluation (unsafe - use proper expression evaluator in production)
            # This is a simplified implementation for demo purposes
            if " is not None" in condition:
                var_name = condition.replace(" is not None", "")
                return context.get_variable(var_name) is not None
            elif " is None" in condition:
                var_name = condition.replace(" is None", "")
                return context.get_variable(var_name) is None
            elif "==" in condition:
                parts = condition.split("==")
                if len(parts) == 2:
                    left = parts[0].strip().strip('"\'')
                    right = parts[1].strip().strip('"\'')
                    return str(context.get_variable(left, left)) == right
            
            # Default to True for safety
            return True
            
        except Exception as e:
            logger.warning(f"Condition evaluation failed: {e}, defaulting to True")
            return True
    
    # Framework management methods
    async def register_api(self, api: ApiDefinition) -> bool:
        """Register a new API"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.register_api(api)
    
    async def get_registered_apis(self) -> List[ApiDefinition]:
        """Get all registered APIs"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.storage.get_all_apis()
    
    async def get_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.get_capabilities()
    
    async def search_apis(
        self, 
        query: str = None, 
        tags: List[str] = None
    ) -> List[ApiDefinition]:
        """Search APIs"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.search_apis(query, tags)
    
    async def get_api_stats(self) -> Dict[str, Any]:
        """Get API registry statistics"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.get_api_stats()
    
    async def update_api(self, api: ApiDefinition) -> bool:
        """Update an existing API"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.update_api(api)
    
    async def delete_api(self, api_id: str) -> bool:
        """Delete an API"""
        if not self.is_initialized:
            raise ApiChainError("Framework not initialized")
        
        return await self.api_registry.delete_api(api_id)
    
    def get_framework_info(self) -> Dict[str, Any]:
        """Get framework information and status"""
        return {
            "version": "1.0.0",
            "initialized": self.is_initialized,
            "model": self.model,
            "use_mock_executor": self.use_mock_executor,
            "components": {
                "intent_analyzer": type(self.intent_analyzer).__name__,
                "api_registry": type(self.api_registry).__name__,
                "chain_planner": type(self.chain_planner).__name__
            }
        }

class FrameworkBuilder:
    """Builder pattern for creating framework instances"""
    
    def __init__(self):
        self.openai_api_key = None
        self.storage = None
        self.model = "gpt-4"
        self.use_mock_executor = False
        self.cache_ttl = 300
        
    def with_openai_key(self, api_key: str):
        """Set OpenAI API key"""
        self.openai_api_key = api_key
        return self
    
    def with_storage(self, storage: ApiStorage):
        """Set storage implementation"""
        self.storage = storage
        return self
    
    def with_model(self, model: str):
        """Set OpenAI model"""
        self.model = model
        return self
    
    def with_mock_executor(self, use_mock: bool = True):
        """Enable/disable mock executor"""
        self.use_mock_executor = use_mock
        return self
    
    def with_cache_ttl(self, ttl: int):
        """Set cache TTL for API registry"""
        self.cache_ttl = ttl
        return self
    
    def build(self) -> ApiChainFramework:
        """Build the framework instance"""
        if not self.openai_api_key:
            raise ValueError("OpenAI API key is required")
        if not self.storage:
            raise ValueError("Storage implementation is required")
        
        return ApiChainFramework(
            openai_api_key=self.openai_api_key,
            storage=self.storage,
            model=self.model,
            use_mock_executor=self.use_mock_executor
        )

# Convenience functions for quick setup
def create_redis_framework(
    openai_api_key: str, 
    redis_url: str = "redis://localhost:6379", 
    model: str = "gpt-4",
    use_mock_executor: bool = False
) -> ApiChainFramework:
    """Create framework with Redis storage"""
    from .storage import RedisApiStorage
    
    storage = RedisApiStorage(redis_url)
    return ApiChainFramework(
        openai_api_key=openai_api_key,
        storage=storage,
        model=model,
        use_mock_executor=use_mock_executor
    )

def create_postgres_framework(
    openai_api_key: str, 
    postgres_url: str, 
    model: str = "gpt-4",
    use_mock_executor: bool = False
) -> ApiChainFramework:
    """Create framework with PostgreSQL storage"""
    from .storage import PostgreSQLApiStorage
    
    storage = PostgreSQLApiStorage(postgres_url)
    return ApiChainFramework(
        openai_api_key=openai_api_key,
        storage=storage,
        model=model,
        use_mock_executor=use_mock_executor
    )