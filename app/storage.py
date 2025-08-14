"""
API Chain Framework - Storage Layer
Handles persistence of API definitions in Redis and PostgreSQL.
"""

import json
import logging
from typing import Dict, List, Optional
from abc import ABC, abstractmethod
from datetime import datetime

import redis.asyncio as redis
import asyncpg

from .model import ApiDefinition, ApiParameter, ApiMethod, StorageError

logger = logging.getLogger(__name__)

class ApiStorage(ABC):
    """Abstract base class for API storage implementations"""
    
    @abstractmethod
    async def connect(self):
        """Initialize storage connection"""
        pass
    
    @abstractmethod
    async def disconnect(self):
        """Close storage connection"""
        pass
    
    @abstractmethod
    async def save_api(self, api: ApiDefinition) -> bool:
        """Save API definition"""
        pass
    
    @abstractmethod
    async def get_api(self, api_id: str) -> Optional[ApiDefinition]:
        """Get API definition by ID"""
        pass
    
    @abstractmethod
    async def get_apis_by_capability(self, capability: str) -> List[ApiDefinition]:
        """Get all APIs that support a capability"""
        pass
    
    @abstractmethod
    async def get_all_apis(self) -> List[ApiDefinition]:
        """Get all registered APIs"""
        pass
    
    @abstractmethod
    async def delete_api(self, api_id: str) -> bool:
        """Delete API definition"""
        pass
    
    @abstractmethod
    async def get_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        pass
    
    @abstractmethod
    async def update_api(self, api: ApiDefinition) -> bool:
        """Update existing API definition"""
        pass
    
    @abstractmethod
    async def search_apis(self, query: str, tags: List[str] = None) -> List[ApiDefinition]:
        """Search APIs by query and/or tags"""
        pass

class RedisApiStorage(ApiStorage):
    """Redis-based API storage with fast lookups and caching"""
    
    def __init__(self, redis_url: str = "redis://localhost:6379", **kwargs):
        self.redis_url = redis_url
        self.redis_kwargs = kwargs
        self.redis_client: Optional[redis.Redis] = None
        
    async def connect(self):
        """Initialize Redis connection"""
        try:
            self.redis_client = redis.from_url(
                self.redis_url, 
                decode_responses=True,
                **self.redis_kwargs
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis successfully")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise StorageError(f"Redis connection failed: {e}")
    
    async def disconnect(self):
        """Close Redis connection"""
        if self.redis_client:
            await self.redis_client.close()
            logger.info("Disconnected from Redis")
    
    def _api_key(self, api_id: str) -> str:
        """Generate Redis key for API"""
        return f"api:{api_id}"
    
    def _capability_key(self, capability: str) -> str:
        """Generate Redis key for capability"""
        return f"capability:{capability}"
    
    def _tag_key(self, tag: str) -> str:
        """Generate Redis key for tag"""
        return f"tag:{tag}"
    
    def _api_to_dict(self, api: ApiDefinition) -> Dict:
        """Convert API to Redis-storable dict"""
        data = api.to_dict()
        return data
    
    def _dict_to_api(self, data: Dict) -> ApiDefinition:
        """Convert dict back to ApiDefinition"""
        # Convert parameters
        parameters = [
            ApiParameter(**param) for param in data.get('parameters', [])
        ]
        
        # Convert method enum
        method = ApiMethod(data['method'])
        
        # Convert timestamps
        created_at = None
        updated_at = None
        if data.get('created_at'):
            created_at = datetime.fromisoformat(data['created_at'])
        if data.get('updated_at'):
            updated_at = datetime.fromisoformat(data['updated_at'])
        
        return ApiDefinition(
            id=data['id'],
            name=data['name'],
            description=data['description'],
            endpoint=data['endpoint'],
            method=method,
            parameters=parameters,
            headers=data.get('headers', {}),
            capabilities=data.get('capabilities', []),
            dependencies=data.get('dependencies', []),
            auth_required=data.get('auth_required', False),
            rate_limit=data.get('rate_limit', 60),
            tags=data.get('tags', []),
            version=data.get('version', '1.0'),
            active=data.get('active', True),
            created_at=created_at,
            updated_at=updated_at
        )
    
    async def save_api(self, api: ApiDefinition) -> bool:
        """Save API definition to Redis"""
        if not self.redis_client:
            await self.connect()
        
        try:
            # Set timestamps
            now = datetime.now()
            if not api.created_at:
                api.created_at = now
            api.updated_at = now
            
            # Save API definition
            api_data = json.dumps(self._api_to_dict(api))
            await self.redis_client.set(self._api_key(api.id), api_data)
            
            # Index by capabilities
            for capability in api.capabilities:
                await self.redis_client.sadd(
                    self._capability_key(capability), 
                    api.id
                )
            
            # Index by tags
            for tag in api.tags:
                await self.redis_client.sadd(self._tag_key(tag), api.id)
            
            # Add to main API set
            await self.redis_client.sadd("apis:all", api.id)
            
            logger.info(f"Saved API {api.id} to Redis")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save API {api.id}: {e}")
            raise StorageError(f"Failed to save API: {e}")
    
    async def get_api(self, api_id: str) -> Optional[ApiDefinition]:
        """Get API definition by ID"""
        if not self.redis_client:
            await self.connect()
        
        try:
            data = await self.redis_client.get(self._api_key(api_id))
            if data:
                return self._dict_to_api(json.loads(data))
            return None
        except Exception as e:
            logger.error(f"Failed to get API {api_id}: {e}")
            return None
    
    async def get_apis_by_capability(self, capability: str) -> List[ApiDefinition]:
        """Get all APIs that support a capability"""
        if not self.redis_client:
            await self.connect()
        
        try:
            api_ids = await self.redis_client.smembers(self._capability_key(capability))
            apis = []
            
            for api_id in api_ids:
                api = await self.get_api(api_id)
                if api and api.active:
                    apis.append(api)
            
            return apis
        except Exception as e:
            logger.error(f"Failed to get APIs for capability {capability}: {e}")
            return []
    
    async def get_all_apis(self) -> List[ApiDefinition]:
        """Get all registered APIs"""
        if not self.redis_client:
            await self.connect()
        
        try:
            api_ids = await self.redis_client.smembers("apis:all")
            apis = []
            
            for api_id in api_ids:
                api = await self.get_api(api_id)
                if api:
                    apis.append(api)
            
            return apis
        except Exception as e:
            logger.error(f"Failed to get all APIs: {e}")
            return []
    
    async def delete_api(self, api_id: str) -> bool:
        """Delete API definition"""
        if not self.redis_client:
            await self.connect()
        
        try:
            # Get API to clean up indexes
            api = await self.get_api(api_id)
            if api:
                # Remove from capability indexes
                for capability in api.capabilities:
                    await self.redis_client.srem(
                        self._capability_key(capability), 
                        api_id
                    )
                
                # Remove from tag indexes
                for tag in api.tags:
                    await self.redis_client.srem(self._tag_key(tag), api_id)
            
            # Remove API definition and from main set
            await self.redis_client.delete(self._api_key(api_id))
            await self.redis_client.srem("apis:all", api_id)
            
            logger.info(f"Deleted API {api_id} from Redis")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete API {api_id}: {e}")
            return False
    
    async def get_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        if not self.redis_client:
            await self.connect()
        
        try:
            capabilities = []
            async for key in self.redis_client.scan_iter(match="capability:*"):
                capability = key.replace("capability:", "")
                capabilities.append(capability)
            
            return sorted(capabilities)
        except Exception as e:
            logger.error(f"Failed to get capabilities: {e}")
            return []
    
    async def update_api(self, api: ApiDefinition) -> bool:
        """Update existing API definition"""
        return await self.save_api(api)
    
    async def search_apis(self, query: str, tags: List[str] = None) -> List[ApiDefinition]:
        """Search APIs by name, description, or tags"""
        if not self.redis_client:
            await self.connect()
        
        try:
            matching_apis = []
            
            if tags:
                # Search by tags
                tag_api_ids = set()
                for tag in tags:
                    tag_ids = await self.redis_client.smembers(self._tag_key(tag))
                    tag_api_ids.update(tag_ids)
                
                for api_id in tag_api_ids:
                    api = await self.get_api(api_id)
                    if api and api.active:
                        matching_apis.append(api)
            
            if query:
                # Text search in name/description
                all_apis = await self.get_all_apis()
                query_lower = query.lower()
                
                for api in all_apis:
                    if api.active and (
                        query_lower in api.name.lower() or 
                        query_lower in api.description.lower() or
                        any(query_lower in cap.lower() for cap in api.capabilities)
                    ):
                        if api not in matching_apis:
                            matching_apis.append(api)
            
            return matching_apis
            
        except Exception as e:
            logger.error(f"Failed to search APIs: {e}")
            return []

class PostgreSQLApiStorage(ApiStorage):
    """PostgreSQL-based API storage with ACID properties and full-text search"""
    
    def __init__(self, connection_string: str, **kwargs):
        self.connection_string = connection_string
        self.pool_kwargs = kwargs
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self):
        """Initialize PostgreSQL connection pool"""
        try:
            self.pool = await asyncpg.create_pool(
                self.connection_string,
                **self.pool_kwargs
            )
            await self._create_tables()
            logger.info("Connected to PostgreSQL successfully")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise StorageError(f"PostgreSQL connection failed: {e}")
    
    async def disconnect(self):
        """Close PostgreSQL connection pool"""
        if self.pool:
            await self.pool.close()
            logger.info("Disconnected from PostgreSQL")
    
    async def _create_tables(self):
        """Create necessary tables and indexes"""
        async with self.pool.acquire() as conn:
            # Create main table
            await conn.execute('''
                CREATE TABLE IF NOT EXISTS api_definitions (
                    id VARCHAR(255) PRIMARY KEY,
                    name VARCHAR(500) NOT NULL,
                    description TEXT,
                    endpoint VARCHAR(1000) NOT NULL,
                    method VARCHAR(10) NOT NULL,
                    parameters JSONB NOT NULL DEFAULT '[]',
                    headers JSONB NOT NULL DEFAULT '{}',
                    capabilities TEXT[] NOT NULL DEFAULT '{}',
                    dependencies TEXT[] NOT NULL DEFAULT '{}',
                    auth_required BOOLEAN DEFAULT FALSE,
                    rate_limit INTEGER DEFAULT 60,
                    tags TEXT[] NOT NULL DEFAULT '{}',
                    version VARCHAR(50) DEFAULT '1.0',
                    active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            ''')
            
            # Create indexes
            indexes = [
                'CREATE INDEX IF NOT EXISTS idx_api_capabilities ON api_definitions USING GIN(capabilities)',
                'CREATE INDEX IF NOT EXISTS idx_api_tags ON api_definitions USING GIN(tags)',
                'CREATE INDEX IF NOT EXISTS idx_api_active ON api_definitions(active)',
                'CREATE INDEX IF NOT EXISTS idx_api_name_search ON api_definitions USING GIN(to_tsvector(\'english\', name || \' \' || description))',
                'CREATE INDEX IF NOT EXISTS idx_api_created_at ON api_definitions(created_at)',
                'CREATE INDEX IF NOT EXISTS idx_api_updated_at ON api_definitions(updated_at)'
            ]
            
            for index_sql in indexes:
                await conn.execute(index_sql)
    
    def _api_to_record(self, api: ApiDefinition) -> Dict:
        """Convert API to database record"""
        return {
            'id': api.id,
            'name': api.name,
            'description': api.description,
            'endpoint': api.endpoint,
            'method': api.method.value,
            'parameters': json.dumps([param.to_dict() for param in api.parameters]),
            'headers': json.dumps(api.headers),
            'capabilities': api.capabilities,
            'dependencies': api.dependencies,
            'auth_required': api.auth_required,
            'rate_limit': api.rate_limit,
            'tags': api.tags,
            'version': api.version,
            'active': api.active
        }
    
    def _record_to_api(self, record) -> ApiDefinition:
        """Convert database record to ApiDefinition"""
        parameters = [
            ApiParameter(**param) 
            for param in json.loads(record['parameters'])
        ]
        
        return ApiDefinition(
            id=record['id'],
            name=record['name'],
            description=record['description'],
            endpoint=record['endpoint'],
            method=ApiMethod(record['method']),
            parameters=parameters,
            headers=json.loads(record['headers']),
            capabilities=record['capabilities'] or [],
            dependencies=record['dependencies'] or [],
            auth_required=record['auth_required'],
            rate_limit=record['rate_limit'],
            tags=record['tags'] or [],
            version=record['version'],
            active=record['active'],
            created_at=record['created_at'],
            updated_at=record['updated_at']
        )
    
    async def save_api(self, api: ApiDefinition) -> bool:
        """Save API definition to PostgreSQL"""
        if not self.pool:
            await self.connect()
        
        try:
            record = self._api_to_record(api)
            
            async with self.pool.acquire() as conn:
                await conn.execute('''
                    INSERT INTO api_definitions 
                    (id, name, description, endpoint, method, parameters, headers, 
                     capabilities, dependencies, auth_required, rate_limit, tags, version, active)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        description = EXCLUDED.description,
                        endpoint = EXCLUDED.endpoint,
                        method = EXCLUDED.method,
                        parameters = EXCLUDED.parameters,
                        headers = EXCLUDED.headers,
                        capabilities = EXCLUDED.capabilities,
                        dependencies = EXCLUDED.dependencies,
                        auth_required = EXCLUDED.auth_required,
                        rate_limit = EXCLUDED.rate_limit,
                        tags = EXCLUDED.tags,
                        version = EXCLUDED.version,
                        active = EXCLUDED.active,
                        updated_at = NOW()
                ''', *record.values())
            
            logger.info(f"Saved API {api.id} to PostgreSQL")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save API {api.id}: {e}")
            raise StorageError(f"Failed to save API: {e}")
    
    async def get_api(self, api_id: str) -> Optional[ApiDefinition]:
        """Get API definition by ID"""
        if not self.pool:
            await self.connect()
        
        try:
            async with self.pool.acquire() as conn:
                record = await conn.fetchrow(
                    'SELECT * FROM api_definitions WHERE id = $1', 
                    api_id
                )
                
                if record:
                    return self._record_to_api(record)
                return None
                
        except Exception as e:
            logger.error(f"Failed to get API {api_id}: {e}")
            return None
    
    async def get_apis_by_capability(self, capability: str) -> List[ApiDefinition]:
        """Get all APIs that support a capability"""
        if not self.pool:
            await self.connect()
        
        try:
            async with self.pool.acquire() as conn:
                records = await conn.fetch('''
                    SELECT * FROM api_definitions 
                    WHERE $1 = ANY(capabilities) AND active = TRUE
                    ORDER BY name
                ''', capability)
                
                return [self._record_to_api(record) for record in records]
                
        except Exception as e:
            logger.error(f"Failed to get APIs for capability {capability}: {e}")
            return []
    
    async def get_all_apis(self) -> List[ApiDefinition]:
        """Get all registered APIs"""
        if not self.pool:
            await self.connect()
        
        try:
            async with self.pool.acquire() as conn:
                records = await conn.fetch(
                    'SELECT * FROM api_definitions ORDER BY name'
                )
                
                return [self._record_to_api(record) for record in records]
                
        except Exception as e:
            logger.error(f"Failed to get all APIs: {e}")
            return []
    
    async def delete_api(self, api_id: str) -> bool:
        """Delete API definition"""
        if not self.pool:
            await self.connect()
        
        try:
            async with self.pool.acquire() as conn:
                result = await conn.execute(
                    'DELETE FROM api_definitions WHERE id = $1', 
                    api_id
                )
                
                deleted = result.split()[-1] == '1'
                if deleted:
                    logger.info(f"Deleted API {api_id} from PostgreSQL")
                
                return deleted
                
        except Exception as e:
            logger.error(f"Failed to delete API {api_id}: {e}")
            return False
    
    async def get_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        if not self.pool:
            await self.connect()
        
        try:
            async with self.pool.acquire() as conn:
                records = await conn.fetch('''
                    SELECT DISTINCT unnest(capabilities) as capability 
                    FROM api_definitions 
                    WHERE active = TRUE 
                    ORDER BY capability
                ''')
                
                return [record['capability'] for record in records]
                
        except Exception as e:
            logger.error(f"Failed to get capabilities: {e}")
            return []
    
    async def update_api(self, api: ApiDefinition) -> bool:
        """Update existing API definition"""
        return await self.save_api(api)
    
    async def search_apis(self, query: str, tags: List[str] = None) -> List[ApiDefinition]:
        """Search APIs by name, description, or tags"""
        if not self.pool:
            await self.connect()
        
        try:
            async with self.pool.acquire() as conn:
                if tags and query:
                    # Search by both tags and text
                    records = await conn.fetch('''
                        SELECT * FROM api_definitions 
                        WHERE tags && $1 AND (
                            to_tsvector('english', name || ' ' || description) @@ plainto_tsquery('english', $2)
                            OR name ILIKE $3
                            OR description ILIKE $3
                            OR $2 = ANY(capabilities)
                        ) AND active = TRUE
                        ORDER BY name
                    ''', tags, query, f'%{query}%')
                elif tags:
                    # Search by tags only
                    records = await conn.fetch('''
                        SELECT * FROM api_definitions 
                        WHERE tags && $1 AND active = TRUE
                        ORDER BY name
                    ''', tags)
                elif query:
                    # Search by text only
                    records = await conn.fetch('''
                        SELECT * FROM api_definitions 
                        WHERE (
                            to_tsvector('english', name || ' ' || description) @@ plainto_tsquery('english', $1)
                            OR name ILIKE $2
                            OR description ILIKE $2
                            OR $1 = ANY(capabilities)
                        ) AND active = TRUE
                        ORDER BY name
                    ''', query, f'%{query}%')
                else:
                    # Return all active APIs
                    records = await conn.fetch('''
                        SELECT * FROM api_definitions 
                        WHERE active = TRUE
                        ORDER BY name
                    ''')
                
                return [self._record_to_api(record) for record in records]
                
        except Exception as e:
            logger.error(f"Failed to search APIs: {e}")
            return []

class InMemoryApiStorage(ApiStorage):
    """In-memory storage implementation for testing and development"""
    
    def __init__(self):
        self.apis: Dict[str, ApiDefinition] = {}
        self.connected = False
    
    async def connect(self):
        """Initialize in-memory storage"""
        self.connected = True
        logger.info("In-memory storage initialized")
    
    async def disconnect(self):
        """Cleanup in-memory storage"""
        self.apis.clear()
        self.connected = False
        logger.info("In-memory storage disconnected")
    
    async def save_api(self, api: ApiDefinition) -> bool:
        """Save API definition in memory"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            # Set timestamps
            if api.created_at is None:
                api.created_at = datetime.now()
            api.updated_at = datetime.now()
            
            self.apis[api.id] = api
            logger.info(f"Saved API: {api.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save API {api.id}: {e}")
            raise StorageError(f"Failed to save API: {e}")
    
    async def get_api(self, api_id: str) -> Optional[ApiDefinition]:
        """Get API definition by ID"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            return self.apis.get(api_id)
            
        except Exception as e:
            logger.error(f"Failed to get API {api_id}: {e}")
            raise StorageError(f"Failed to get API: {e}")
    
    async def get_apis_by_capability(self, capability: str) -> List[ApiDefinition]:
        """Get all APIs that support a capability"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            matching_apis = []
            for api in self.apis.values():
                if capability in api.capabilities and api.active:
                    matching_apis.append(api)
            
            return matching_apis
            
        except Exception as e:
            logger.error(f"Failed to get APIs by capability {capability}: {e}")
            raise StorageError(f"Failed to get APIs by capability: {e}")
    
    async def get_all_apis(self) -> List[ApiDefinition]:
        """Get all registered APIs"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            return list(self.apis.values())
            
        except Exception as e:
            logger.error(f"Failed to get all APIs: {e}")
            raise StorageError(f"Failed to get all APIs: {e}")
    
    async def delete_api(self, api_id: str) -> bool:
        """Delete API definition"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            if api_id in self.apis:
                del self.apis[api_id]
                logger.info(f"Deleted API: {api_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to delete API {api_id}: {e}")
            raise StorageError(f"Failed to delete API: {e}")
    
    async def get_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            capabilities = set()
            for api in self.apis.values():
                if api.active:
                    capabilities.update(api.capabilities)
            
            return list(capabilities)
            
        except Exception as e:
            logger.error(f"Failed to get capabilities: {e}")
            raise StorageError(f"Failed to get capabilities: {e}")
    
    async def update_api(self, api: ApiDefinition) -> bool:
        """Update existing API definition"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            if api.id not in self.apis:
                return False
            
            # Update timestamp
            api.updated_at = datetime.now()
            
            self.apis[api.id] = api
            logger.info(f"Updated API: {api.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update API {api.id}: {e}")
            raise StorageError(f"Failed to update API: {e}")
    
    async def search_apis(self, query: str = None, tags: List[str] = None) -> List[ApiDefinition]:
        """Search APIs by query and tags"""
        try:
            if not self.connected:
                raise StorageError("Storage not connected")
            
            matching_apis = []
            
            for api in self.apis.values():
                if not api.active:
                    continue
                
                match = True
                
                # Query matching
                if query:
                    query_lower = query.lower()
                    if not (query_lower in api.name.lower() or 
                           query_lower in api.description.lower() or
                           any(query_lower in cap.lower() for cap in api.capabilities)):
                        match = False
                
                # Tag matching
                if tags and match:
                    if not any(tag in api.tags for tag in tags):
                        match = False
                
                if match:
                    matching_apis.append(api)
            
            return matching_apis
            
        except Exception as e:
            logger.error(f"Failed to search APIs: {e}")
            return []