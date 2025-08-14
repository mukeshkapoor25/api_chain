"""
API Chain Framework - API Executor
Executes API calls with rate limiting, error handling, and retries.
"""

import asyncio
import aiohttp
import logging
import time
from typing import Dict, List, Any, Optional
from datetime import datetime

from .model import (
    ChainStep, ChainContext, ApiDefinition, 
    ExecutionError, ApiNotFoundError
)

logger = logging.getLogger(__name__)

class ApiExecutor:
    """Executes API calls with comprehensive error handling and monitoring"""
    
    def __init__(self, max_concurrent_requests: int = 10):
        self.rate_limits: Dict[str, List[float]] = {}
        self.session: Optional[aiohttp.ClientSession] = None
        self.semaphore = asyncio.Semaphore(max_concurrent_requests)
        self.execution_stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "retried_requests": 0
        }
        
    async def __aenter__(self):
        """Async context manager entry"""
        connector = aiohttp.TCPConnector(
            limit=100,
            limit_per_host=30,
            ttl_dns_cache=300,
            use_dns_cache=True
        )
        
        timeout = aiohttp.ClientTimeout(total=300)
        
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                "User-Agent": "ApiChainFramework/1.0",
                "Accept": "application/json"
            }
        )
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
            
    async def execute_step(
        self, 
        step: ChainStep, 
        context: ChainContext, 
        api: ApiDefinition
    ) -> Any:
        """Execute a single step in the chain"""
        
        if not api:
            raise ApiNotFoundError(f"API not found: {step.api_id}")
        
        async with self.semaphore:
            # Check rate limiting
            await self._enforce_rate_limit(api)
            
            # Resolve parameters
            resolved_params = self._resolve_parameters(step.parameters, context)
            
            # Execute with retries
            max_retries = 3 if step.error_handling == "retry" else 1
            last_error = None
            
            for attempt in range(max_retries):
                try:
                    if attempt > 0:
                        self.execution_stats["retried_requests"] += 1
                        await asyncio.sleep(min(2 ** attempt, 10))  # Exponential backoff
                    
                    result = await self._make_api_call(api, resolved_params, step.timeout)
                    
                    # Update rate limit tracking
                    self._update_rate_limit(api.id)
                    
                    # Apply output mapping
                    if step.output_mapping:
                        self._apply_output_mapping(result, step.output_mapping, context)
                    
                    # Log successful execution
                    context.add_log_entry(
                        "step_success",
                        api_id=step.api_id,
                        attempt=attempt + 1,
                        parameters=resolved_params,
                        result_preview=str(result)[:200] if result else None
                    )
                    
                    self.execution_stats["successful_requests"] += 1
                    return result
                    
                except Exception as e:
                    last_error = e
                    logger.warning(f"API call attempt {attempt + 1} failed for {step.api_id}: {e}")
                    
                    if attempt == max_retries - 1:
                        # Last attempt failed
                        context.add_log_entry(
                            "step_error",
                            api_id=step.api_id,
                            error=str(last_error),
                            attempts=max_retries
                        )
                        
                        self.execution_stats["failed_requests"] += 1
                        
                        if step.error_handling == "skip":
                            logger.warning(f"Skipping failed step: {step.api_id}")
                            return None
                        else:
                            raise ExecutionError(f"API call failed for {step.api_id} after {max_retries} attempts: {last_error}")
            
            return None
    
    async def _enforce_rate_limit(self, api: ApiDefinition):
        """Enforce rate limiting for API calls"""
        if self._is_rate_limited(api):
            wait_time = self._calculate_wait_time(api)
            logger.info(f"Rate limit hit for {api.id}, waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
    
    def _is_rate_limited(self, api: ApiDefinition) -> bool:
        """Check if API is currently rate limited"""
        now = time.time()
        if api.id not in self.rate_limits:
            return False
        
        # Remove old timestamps (older than 1 minute)
        self.rate_limits[api.id] = [
            ts for ts in self.rate_limits[api.id] 
            if now - ts < 60
        ]
        
        return len(self.rate_limits[api.id]) >= api.rate_limit
    
    def _calculate_wait_time(self, api: ApiDefinition) -> float:
        """Calculate how long to wait for rate limit"""
        if api.id not in self.rate_limits or not self.rate_limits[api.id]:
            return 0
        
        oldest_request = min(self.rate_limits[api.id])
        return max(0, 60 - (time.time() - oldest_request))
    
    def _update_rate_limit(self, api_id: str):
        """Update rate limit tracking"""
        if api_id not in self.rate_limits:
            self.rate_limits[api_id] = []
        self.rate_limits[api_id].append(time.time())
        self.execution_stats["total_requests"] += 1
    
    def _resolve_parameters(self, parameters: Dict[str, Any], context: ChainContext) -> Dict[str, Any]:
        """Resolve parameter values from context variables"""
        resolved = {}
        
        for key, value in parameters.items():
            if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
                # Variable reference
                var_name = value[1:-1]
                resolved_value = context.get_variable(var_name)
                if resolved_value is not None:
                    resolved[key] = resolved_value
                else:
                    logger.warning(f"Variable {var_name} not found in context, using literal value")
                    resolved[key] = value
            else:
                resolved[key] = value
        
        return resolved
    
    async def _make_api_call(self, api: ApiDefinition, parameters: Dict[str, Any], timeout: int) -> Any:
        """Make the actual HTTP API call"""
        if not self.session:
            raise ExecutionError("ApiExecutor session not initialized")
        
        url = api.endpoint
        headers = api.headers.copy()
        
        # Add authentication if required
        if api.auth_required:
            auth_token = self._get_auth_token(api)
            if auth_token:
                headers["Authorization"] = f"Bearer {auth_token}"
        
        # Set timeout for this specific request
        request_timeout = aiohttp.ClientTimeout(total=timeout)
        
        try:
            if api.method.value == "GET":
                # Add parameters to URL query string
                async with self.session.get(
                    url, 
                    params=parameters, 
                    headers=headers,
                    timeout=request_timeout
                ) as response:
                    return await self._process_response(response, api)
            else:
                # Send parameters in request body
                async with self.session.request(
                    api.method.value,
                    url,
                    json=parameters,
                    headers=headers,
                    timeout=request_timeout
                ) as response:
                    return await self._process_response(response, api)
                    
        except asyncio.TimeoutError:
            raise ExecutionError(f"Request timeout after {timeout}s for {api.id}")
        except aiohttp.ClientError as e:
            raise ExecutionError(f"HTTP client error for {api.id}: {e}")
        except Exception as e:
            raise ExecutionError(f"Unexpected error for {api.id}: {e}")
    
    async def _process_response(self, response: aiohttp.ClientResponse, api: ApiDefinition) -> Any:
        """Process HTTP response and handle errors"""
        # Log response info
        logger.debug(f"API {api.id} responded with status {response.status}")
        
        if response.status >= 400:
            error_text = await response.text()
            raise ExecutionError(
                f"HTTP {response.status} error from {api.id}: {error_text[:200]}"
            )
        
        content_type = response.headers.get('content-type', '').lower()
        
        if 'application/json' in content_type:
            try:
                return await response.json()
            except Exception as e:
                raise ExecutionError(f"Failed to parse JSON response from {api.id}: {e}")
        elif 'text/' in content_type:
            return {"text": await response.text()}
        else:
            # Return raw bytes for other content types
            return {"data": await response.read()}
    
    def _get_auth_token(self, api: ApiDefinition) -> Optional[str]:
        """Get authentication token for API"""
        # This is a placeholder - in production, implement proper auth management
        # Could integrate with OAuth, API keys, JWT tokens, etc.
        
        # For demo purposes, return a placeholder token
        return "demo_auth_token_replace_with_real_implementation"
    
    def _apply_output_mapping(
        self, 
        result: Any, 
        mapping: Dict[str, str], 
        context: ChainContext
    ):
        """Apply output mapping to context variables"""
        if not isinstance(result, dict):
            logger.warning("Cannot apply output mapping to non-dict result")
            return
        
        for result_key, context_var in mapping.items():
            if result_key in result:
                context.set_variable(context_var, result[result_key])
                logger.debug(f"Mapped {result_key} -> {context_var}: {result[result_key]}")
            else:
                logger.warning(f"Output mapping key '{result_key}' not found in API response")
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """Get execution statistics"""
        stats = self.execution_stats.copy()
        stats["success_rate"] = (
            stats["successful_requests"] / max(stats["total_requests"], 1)
        ) * 100
        return stats

class MockApiExecutor(ApiExecutor):
    """Mock executor for testing without real API calls"""
    
    def __init__(self, mock_responses: Dict[str, Any] = None):
        super().__init__()
        self.mock_responses = mock_responses or {}
        
    async def _make_api_call(self, api: ApiDefinition, parameters: Dict[str, Any], timeout: int) -> Any:
        """Return mock response instead of making real API call"""
        
        # Simulate network delay
        await asyncio.sleep(0.1)
        
        # Get mock response or generate one
        if api.id in self.mock_responses:
            response = self.mock_responses[api.id]
        else:
            response = self._generate_mock_response(api, parameters)
        
        logger.info(f"Mock API call to {api.id} returned: {response}")
        return response
    
    def _generate_mock_response(self, api: ApiDefinition, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a mock response based on API definition"""
        
        mock_responses = {
            "user_service": {
                "user_id": parameters.get("user_id", "user-123"),
                "name": "John Doe",
                "email": parameters.get("email", "john@example.com"),
                "profile": {"age": 30, "location": "New York"},
                "status": "active"
            },
            "weather_service": {
                "location": parameters.get("q", "New York"),
                "temperature": 22,
                "description": "Partly cloudy",
                "humidity": 65,
                "wind_speed": 5.2
            },
            "order_service": {
                "order_id": f"order-{int(time.time())}",
                "user_id": parameters.get("user_id", "user-123"),
                "product_id": parameters.get("product_id", "PROD-123"),
                "quantity": parameters.get("quantity", 1),
                "status": "created",
                "total": 99.99,
                "currency": "USD"
            },
            "notification_service": {
                "notification_id": f"notif-{int(time.time())}",
                "user_id": parameters.get("user_id", "user-123"),
                "message": parameters.get("message", "Test notification"),
                "status": "sent",
                "channel": parameters.get("channel", "email"),
                "timestamp": datetime.now().isoformat()
            },
            "payment_service": {
                "payment_id": f"pay-{int(time.time())}",
                "user_id": parameters.get("user_id", "user-123"),
                "amount": parameters.get("amount", 100.00),
                "currency": parameters.get("currency", "USD"),
                "status": "completed",
                "transaction_fee": 2.50
            }
        }
        
        return mock_responses.get(
            api.id, 
            {
                "status": "success", 
                "message": f"Mock response for {api.id}",
                "timestamp": datetime.now().isoformat(),
                "parameters_received": parameters
            }
        )

class ParallelExecutor:
    """Executor that can run multiple API calls in parallel"""
    
    def __init__(self, base_executor: ApiExecutor):
        self.base_executor = base_executor
        
    async def execute_parallel_steps(
        self, 
        steps: List[ChainStep], 
        context: ChainContext,
        apis: Dict[str, ApiDefinition]
    ) -> List[Any]:
        """Execute multiple steps in parallel"""
        
        tasks = []
        for step in steps:
            api = apis.get(step.api_id)
            if api:
                task = self.base_executor.execute_step(step, context, api)
                tasks.append(task)
            else:
                logger.error(f"API not found for parallel execution: {step.api_id}")
        
        if not tasks:
            return []
        
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results and handle exceptions
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Parallel step {i} failed: {result}")
                    processed_results.append(None)
                else:
                    processed_results.append(result)
            
            return processed_results
            
        except Exception as e:
            logger.error(f"Parallel execution failed: {e}")
            raise ExecutionError(f"Parallel execution failed: {e}")

class ExecutionMonitor:
    """Monitors and tracks API execution metrics"""
    
    def __init__(self):
        self.execution_history = []
        self.performance_metrics = {
            "avg_response_time": 0.0,
            "total_executions": 0,
            "error_rate": 0.0
        }
    
    def record_execution(
        self, 
        api_id: str, 
        success: bool, 
        duration: float, 
        error: str = None
    ):
        """Record an API execution for monitoring"""
        
        execution_record = {
            "timestamp": datetime.now().isoformat(),
            "api_id": api_id,
            "success": success,
            "duration": duration,
            "error": error
        }
        
        self.execution_history.append(execution_record)
        self._update_metrics()
        
        # Keep only recent history (last 1000 executions)
        if len(self.execution_history) > 1000:
            self.execution_history = self.execution_history[-1000:]
    
    def _update_metrics(self):
        """Update performance metrics"""
        if not self.execution_history:
            return
        
        total = len(self.execution_history)
        successful = sum(1 for record in self.execution_history if record["success"])
        total_duration = sum(record["duration"] for record in self.execution_history)
        
        self.performance_metrics = {
            "avg_response_time": total_duration / total,
            "total_executions": total,
            "error_rate": ((total - successful) / total) * 100
        }
    
    def get_api_stats(self, api_id: str) -> Dict[str, Any]:
        """Get statistics for a specific API"""
        api_records = [r for r in self.execution_history if r["api_id"] == api_id]
        
        if not api_records:
            return {"message": f"No execution history for {api_id}"}
        
        total = len(api_records)
        successful = sum(1 for record in api_records if record["success"])
        total_duration = sum(record["duration"] for record in api_records)
        
        return {
            "api_id": api_id,
            "total_calls": total,
            "successful_calls": successful,
            "success_rate": (successful / total) * 100,
            "avg_response_time": total_duration / total,
            "recent_errors": [
                record["error"] for record in api_records[-10:] 
                if not record["success"] and record["error"]
            ]
        }
                            