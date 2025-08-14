"""
API Chain Framework - External API Registry
Enhanced API Registry with external storage, caching, and default APIs.
"""

import logging
import time
from typing import Dict, List, Any, Optional
from datetime import datetime

from .model import ApiDefinition, ApiParameter, ApiMethod, ApiStats
from .storage import ApiStorage

logger = logging.getLogger(__name__)

class ExternalApiRegistry:
    """Enhanced API Registry with external storage and caching"""
    
    def __init__(self, storage: ApiStorage, cache_ttl: int = 300):
        self.storage = storage
        self.cache_ttl = cache_ttl  # Cache TTL in seconds
        self._cache: Dict[str, tuple] = {}  # api_id -> (api, timestamp)
        
    async def initialize(self):
        """Initialize storage connection and load default APIs"""
        await self.storage.connect()
        await self._load_default_apis()
        logger.info("ExternalApiRegistry initialized")
    
    async def cleanup(self):
        """Cleanup resources"""
        await self.storage.disconnect()
        logger.info("ExternalApiRegistry cleanup completed")
    
    async def _load_default_apis(self):
        """Load default APIs if none exist"""
        existing_apis = await self.storage.get_all_apis()
        if not existing_apis:
            logger.info("No existing APIs found, loading defaults...")
            await self._create_default_apis()
        else:
            logger.info(f"Found {len(existing_apis)} existing APIs")
    
    async def _create_default_apis(self):
        """Create comprehensive default API definitions"""
        default_apis = [
            # User Management Service
            ApiDefinition(
                id="user_service",
                name="User Management Service",
                description="Manage user accounts and profiles",
                endpoint="https://api.example.com/users",
                method=ApiMethod.GET,
                parameters=[
                    ApiParameter(
                        name="user_id",
                        type="string",
                        required=True,
                        description="Unique user identifier"
                    )
                ],
                headers={"Content-Type": "application/json"},
                capabilities=["get_user", "user_lookup"],
                tags=["user", "identity"],
                auth_required=True,
                rate_limit=100
            ),
            # Weather Service
            ApiDefinition(
                id="weather_service",
                name="Weather Service",
                description="Get current weather information",
                endpoint="https://api.openweathermap.org/data/2.5/weather",
                method=ApiMethod.GET,
                parameters=[
                    ApiParameter(
                        name="q",
                        type="string",
                        required=True,
                        description="City name"
                    ),
                    ApiParameter(
                        name="units",
                        type="string",
                        required=False,
                        description="Temperature units",
                        default="metric"
                    )
                ],
                headers={"Content-Type": "application/json"},
                capabilities=["get_weather", "weather_lookup"],
                tags=["weather", "information"],
                auth_required=False,
                rate_limit=60
            )
        ]
        
        # Register all default APIs
        for api in default_apis:
            await self.register_api(api)
        
        logger.info(f"Loaded {len(default_apis)} default APIs")
    
    async def register_api(self, api: ApiDefinition) -> bool:
        """Register a new API"""
        try:
            success = await self.storage.save_api(api)
            if success:
                # Update cache
                self._cache[api.id] = (api, time.time())
                logger.info(f"Registered API: {api.id}")
            return success
        except Exception as e:
            logger.error(f"Failed to register API {api.id}: {e}")
            return False
    
    async def get_api(self, api_id: str) -> Optional[ApiDefinition]:
        """Get API by ID with caching"""
        # Check cache first
        if api_id in self._cache:
            api, timestamp = self._cache[api_id]
            if time.time() - timestamp < self.cache_ttl:
                return api
        
        # Fetch from storage
        try:
            api = await self.storage.get_api(api_id)
            if api:
                self._cache[api_id] = (api, time.time())
            return api
        except Exception as e:
            logger.error(f"Failed to get API {api_id}: {e}")
            return None
    
    async def get_all_apis(self) -> List[ApiDefinition]:
        """Get all registered APIs"""
        try:
            return await self.storage.get_all_apis()
        except Exception as e:
            logger.error(f"Failed to get all APIs: {e}")
            return []
    
    async def search_apis(self, query: str = None, tags: List[str] = None, 
                         capabilities: List[str] = None) -> List[ApiDefinition]:
        """Search APIs by various criteria"""
        try:
            all_apis = await self.get_all_apis()
            results = []
            
            for api in all_apis:
                if self._api_matches_criteria(api, query, tags, capabilities):
                    results.append(api)
            
            return results
        except Exception as e:
            logger.error(f"Failed to search APIs: {e}")
            return []
    
    def _api_matches_criteria(self, api: ApiDefinition, query: str = None, 
                             tags: List[str] = None, capabilities: List[str] = None) -> bool:
        """Check if API matches search criteria"""
        if query and not self._matches_query(api, query):
            return False
        if tags and not self._matches_tags(api, tags):
            return False
        if capabilities and not self._matches_capabilities(api, capabilities):
            return False
        return True
    
    def _matches_query(self, api: ApiDefinition, query: str) -> bool:
        """Check if API matches text query"""
        query_lower = query.lower()
        return (query_lower in api.name.lower() or 
                query_lower in api.description.lower())
    
    def _matches_tags(self, api: ApiDefinition, tags: List[str]) -> bool:
        """Check if API matches any of the specified tags"""
        return any(tag in api.tags for tag in tags)
    
    def _matches_capabilities(self, api: ApiDefinition, capabilities: List[str]) -> bool:
        """Check if API matches any of the specified capabilities"""
        return any(cap in api.capabilities for cap in capabilities)
    
    async def delete_api(self, api_id: str) -> bool:
        """Delete an API"""
        try:
            success = await self.storage.delete_api(api_id)
            if success:
                # Remove from cache
                self._cache.pop(api_id, None)
                logger.info(f"Deleted API: {api_id}")
            return success
        except Exception as e:
            logger.error(f"Failed to delete API {api_id}: {e}")
            return False
    
    async def update_api(self, api: ApiDefinition) -> bool:
        """Update an existing API"""
        try:
            success = await self.storage.update_api(api)
            if success:
                # Update cache
                self._cache[api.id] = (api, time.time())
                logger.info(f"Updated API: {api.id}")
            return success
        except Exception as e:
            logger.error(f"Failed to update API {api.id}: {e}")
            return False
    
    async def get_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        try:
            all_apis = await self.get_all_apis()
            capabilities = set()
            for api in all_apis:
                capabilities.update(api.capabilities)
            return sorted(capabilities)
        except Exception as e:
            logger.error(f"Failed to get capabilities: {e}")
            return []
    
    async def get_apis_by_capability(self, capability: str) -> List[ApiDefinition]:
        """Get all APIs that support a specific capability"""
        try:
            all_apis = await self.get_all_apis()
            return [api for api in all_apis if capability in api.capabilities]
        except Exception as e:
            logger.error(f"Failed to get APIs by capability {capability}: {e}")
            return []
    
    async def get_stats(self) -> ApiStats:
        """Get registry statistics"""
        try:
            all_apis = await self.get_all_apis()
            active_apis = [api for api in all_apis if api.active]
            capabilities = await self.get_capabilities()
            
            # Get tag distribution
            tag_counts = {}
            for api in all_apis:
                for tag in api.tags:
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1
            
            top_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
            
            return ApiStats(
                total_apis=len(all_apis),
                active_apis=len(active_apis),
                inactive_apis=len(all_apis) - len(active_apis),
                total_capabilities=len(capabilities),
                cache_size=len(self._cache),
                top_tags=top_tags[:10]
            )
        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return ApiStats(
                total_apis=0,
                active_apis=0,
                inactive_apis=0,
                total_capabilities=0,
                cache_size=0,
                top_tags=[]
            )