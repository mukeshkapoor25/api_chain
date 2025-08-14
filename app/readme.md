# 🔗 API Chain Framework

**Intelligent API orchestration using OpenAI for intent-based API resolution**

Transform natural language into powerful API workflows. The API Chain Framework uses OpenAI to understand user intent and automatically orchestrates the right sequence of API calls to fulfill complex requests.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![MIT License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Redis](https://img.shields.io/badge/storage-Redis-red.svg)](https://redis.io/)
[![PostgreSQL](https://img.shields.io/badge/storage-PostgreSQL-blue.svg)](https://postgresql.org/)

## ✨ Features

- 🧠 **AI-Powered Intent Analysis** - Uses OpenAI to understand natural language requests
- 🔗 **Automatic API Orchestration** - Intelligently chains multiple API calls
- 🗄️ **Flexible Storage** - Supports Redis and PostgreSQL for API definitions
- ⚡ **High Performance** - Built-in caching, rate limiting, and async execution
- 🛠️ **Management Tools** - CLI and programmatic API management
- 🧪 **Testing Support** - Mock execution mode for development
- 📊 **Monitoring** - Comprehensive logging and execution statistics

## 🚀 Quick Start

### Installation

```bash
pip install api-chain-framework
```

### Basic Usage

```python
import asyncio
from api_chain_framework import create_redis_framework

async def main():
    # Create framework with Redis storage
    framework = create_redis_framework("your-openai-api-key")
    
    # Initialize with default APIs
    await framework.initialize()
    
    # Execute natural language intent
    result = await framework.execute(
        "Get current weather in London and send notification to user"
    )
    
    if result.success:
        print(f"✅ Success! Executed {result.step_count} steps")
        print(f"Result: {result.result}")
    else:
        print(f"❌ Failed: {result.error}")
    
    # Cleanup
    await framework.cleanup()

# Run the example
asyncio.run(main())
```

## 🏗️ Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   User Intent   │───▶│  Intent Analyzer │───▶│  Chain Planner  │
│ "Create order   │    │   (OpenAI GPT)   │    │   (OpenAI GPT)  │
│  and notify"    │    └──────────────────┘    └─────────────────┘
└─────────────────┘                                      │
                                                         ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Final Result  │◀───│   API Executor   │◀───│ Execution Plan  │
│                 │    │  (HTTP Calls)    │    │ [Step1, Step2,  │
│                 │    └──────────────────┘    │  Step3...]      │
└─────────────────┘                            └─────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │   API Registry   │
                    │ (Redis/Postgres) │
                    └──────────────────┘
```

## 📖 Usage Examples

### Simple API Call

```python
# Weather information
result = await framework.execute("What's the weather in Tokyo?")
```

### Complex Workflow

```python
# Multi-step e-commerce workflow
result = await framework.execute(
    "Create urgent order for customer john@example.com, "
    "process payment, update inventory, and send confirmation email",
    {
        "product_id": "LAPTOP-001",
        "amount": 1299.99,
        "priority": "high"
    }
)
```

### Custom Context

```python
# With specific context variables
result = await framework.execute(
    "Send personalized notification to premium customers",
    {
        "customer_segment": "premium",
        "message_template": "exclusive_offer",
        "urgency": "high"
    }
)
```

## 🔧 Configuration

### Environment Variables

```bash
# Required
export OPENAI_API_KEY="your-openai-api-key"

# Optional
export STORAGE_TYPE="redis"  # or "postgres"
export REDIS_URL="redis://localhost:6379"
export DATABASE_URL="postgresql://user:pass@localhost/dbname"
export OPENAI_MODEL="gpt-4"
export USE_MOCK_EXECUTOR="false"
export LOG_LEVEL="INFO"
```

### Storage Options

#### Redis Setup
```python
from api_chain_framework import create_redis_framework

framework = create_redis_framework(
    openai_api_key="your-key",
    redis_url="redis://localhost:6379"
)
```

#### PostgreSQL Setup
```python
from api_chain_framework import create_postgres_framework

framework = create_postgres_framework(
    openai_api_key="your-key",
    postgres_url="postgresql://user:pass@localhost/dbname"
)
```

## 🛠️ API Management

### Register Custom APIs

```python
from api_chain_framework import ApiDefinition, ApiParameter, ApiMethod

# Define your API
custom_api = ApiDefinition(
    id="translation_service",
    name="Language Translation API",
    description="Translate text between languages",
    endpoint="https://api.translate.com/v1/translate",
    method=ApiMethod.POST,
    parameters=[
        ApiParameter("text", "string", True, "Text to translate"),
        ApiParameter("target_lang", "string", True, "Target language code"),
        ApiParameter("source_lang", "string", False, "Source language", "auto")
    ],
    headers={"Content-Type": "application/json"},
    capabilities=["translate_text", "language_conversion"],
    tags=["translation", "language", "text"],
    auth_required=True
)

# Register it
await framework.register_api(custom_api)
```

### Search and Manage APIs

```python
# Search APIs
weather_apis = await framework.search_apis("weather")
translation_apis = await framework.search_apis(tags=["translation"])

# Get statistics
stats = await framework.get_api_stats()
print(f"Total APIs: {stats.total_apis}")
print(f"Active APIs: {stats.active_apis}")
```

## 🖥️ Command Line Interface

### Interactive CLI

```bash
# Start interactive CLI
api-chain --openai-key="your-key" --interactive

# Commands available:
api-chain> list                    # List all APIs
api-chain> search weather          # Search APIs
api-chain> execute Get weather in Paris
api-chain> stats                   # Show statistics
api-chain> help                    # Show help
```

### Direct Commands

```bash
# List APIs
api-chain --openai-key="your-key" list

# Execute intent
api-chain --openai-key="your-key" execute "Create order for user"

# Show statistics
api-chain --openai-key="your-key" stats

# Export APIs
api-chain --openai-key="your-key" export apis.json
```

## 🧪 Testing and Development

### Mock Mode

```python
# Enable mock mode for testing
framework = create_redis_framework(
    openai_api_key="test-key",
    use_mock_executor=True
)

# APIs will return mock responses instead of real HTTP calls
result = await framework.execute("Create order")  # Returns mock data
```

### Running Tests

```bash
# Install development dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=api_chain_framework

# Run specific test
pytest tests/test_framework.py::test_execute_intent
```

## 📊 Monitoring and Logging

### Execution Logs

```python
result = await framework.execute("Your intent here")

# Access detailed execution log
for entry in result.context.execution_log:
    print(f"[{entry['timestamp']}] {entry['type']}: {entry}")

# Get execution statistics
stats = result.context.metadata
print(f"Execution time: {result.execution_time:.2f}s")
print(f"Steps executed: {result.step_count}")
```

### Performance Monitoring

```python
# Get framework statistics
stats = await framework.get_api_stats()

print(f"Cache hit rate: {stats.cache_size}")
print(f"Top API tags: {stats.top_tags}")

# Monitor API performance
framework_info = framework.get_framework_info()
print(f"Framework version: {framework_info['version']}")
```

## 🏭 Production Deployment

### Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN pip install -e .

ENV OPENAI_API_KEY=""
ENV REDIS_URL="redis://redis:6379"

CMD ["python", "-m", "api_chain_framework.main", "demo"]
```

### Docker Compose

```yaml
version: '3.8'
services:
  api-chain:
    build: .
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - REDIS_URL=redis://redis:6379
    depends_on:
      - redis
  
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
```

### Kubernetes Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-chain-framework
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api-chain
  template:
    metadata:
      labels:
        app: api-chain
    spec:
      containers:
      - name: api-chain
        image: api-chain-framework:latest
        env:
        - name: OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: api-keys
              key: openai-key
        - name: REDIS_URL
          value: "redis://redis-service:6379"
```

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guidelines](CONTRIBUTING.md) for details.

### Development Setup

```bash
# Clone the repository
git clone https://github.com/api-chain-framework/api-chain-framework.git
cd api-chain-framework

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black api_chain_framework/
flake8 api_chain_framework/
```

## 📚 Documentation

- **[API Reference](docs/api-reference.md)** - Complete API documentation
- **[User Guide](docs/user-guide.md)** - Detailed usage examples
- **[Developer Guide](docs/developer-guide.md)** - Architecture and extension points
- **[Deployment Guide](docs/deployment.md)** - Production deployment strategies

## 🔒 Security

- API keys are handled securely and never logged
- Input validation and sanitization
- Rate limiting to prevent abuse
- Secure storage of API definitions
- Optional authentication for API access

## 📈 Performance

- **Async execution** for high concurrency
- **Redis caching** for fast API lookups
- **Connection pooling** for database efficiency
- **Rate limiting** to respect API limits
- **Parallel execution** for independent steps

## 🆘 Support

- **GitHub Issues** - Bug reports and feature requests
- **Discussions** - Community Q&A and ideas
- **Documentation** - Comprehensive guides and examples
- **Email** - team@apichain.dev for enterprise support

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **OpenAI** for providing the GPT models that power intent analysis
- **Redis** and **PostgreSQL** teams for robust storage solutions
- **aiohttp** for excellent async HTTP client capabilities
- **asyncpg** for high-performance PostgreSQL async driver

## 🗺️ Roadmap

- [ ] **GraphQL API support**
- [ ] **Webhook integration**
- [ ] **Visual workflow designer**
- [ ] **Advanced analytics dashboard**
- [ ] **Multi-tenant support**
- [ ] **Workflow templates**
- [ ] **Real-time collaboration**
- [ ] **Enterprise SSO integration**

---

**Made with ❤️ by the API Chain Framework Team**

*Transform your API complexity into simple, natural language interactions.*

*Test samples*

{
  "intent": "need to know current weather",
  "context": {
    "location": "chennai",
    "units": "metric"
  }
}

