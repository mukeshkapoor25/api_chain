"""
API Chain Framework - Intent Analyzer
Uses OpenAI to analyze user intent and extract parameters.
"""

import json
import logging
from typing import List, Dict, Any
from openai import OpenAI

from .model import IntentAnalysis, IntentAnalysisError

logger = logging.getLogger(__name__)

class IntentAnalyzer:
    """Uses OpenAI to analyze user intent and extract parameters"""
    
    def __init__(self, openai_api_key: str, model: str = "gpt-4", temperature: float = 0.1, use_mock: bool = False):
        self.use_mock = use_mock or openai_api_key == "mock-key"
        self.model = model
        self.temperature = temperature
        
        if not self.use_mock:
            self.client = OpenAI(api_key=openai_api_key)
        else:
            self.client = None
            logger.info("IntentAnalyzer initialized in mock mode")
        
    async def analyze_intent(self, user_input: str, available_capabilities: List[str]) -> IntentAnalysis:
        """Analyze user intent using OpenAI or mock analysis"""
        
        if self.use_mock:
            return self._mock_analyze_intent(user_input, available_capabilities)
        
        system_prompt = self._build_system_prompt(available_capabilities)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_input}
                ],
                temperature=self.temperature,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            
            # Validate and create IntentAnalysis object
            intent_analysis = IntentAnalysis(
                intent=result.get("intent", "unknown"),
                confidence=float(result.get("confidence", 0.0)),
                parameters=result.get("parameters", {}),
                entities=result.get("entities", {}),
                context=result.get("context", {})
            )
            
            logger.info(f"Intent analysis result: {intent_analysis.intent} (confidence: {intent_analysis.confidence})")
            return intent_analysis
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse OpenAI response as JSON: {e}")
            raise IntentAnalysisError(f"Invalid JSON response from OpenAI: {e}")
        except Exception as e:
            logger.error(f"Intent analysis failed: {e}")
            raise IntentAnalysisError(f"Intent analysis failed: {e}")
    
    def _mock_analyze_intent(self, user_input: str, available_capabilities: List[str]) -> IntentAnalysis:
        """Mock analysis for testing/demo purposes"""
        
        user_lower = user_input.lower()
        
        # Simple keyword matching to determine intent
        intent = "unknown"
        confidence = 0.5
        parameters = {}
        entities = {}
        context = {}
        
        # Weather-related intents
        if any(word in user_lower for word in ["weather", "temperature", "forecast", "climate"]):
            intent = "get_weather"
            confidence = 0.9
            parameters = {"units": "metric"}
            
            # Extract location if mentioned
            if "in " in user_lower:
                location = user_lower.split("in ", 1)[1].split()[0]
                parameters["location"] = location
                entities["location"] = location
            else:
                parameters["location"] = "current location"
                entities["location"] = "current location"
            
            context = {"urgency": "medium", "type": "information_request"}
            
        # Order-related intents
        elif any(word in user_lower for word in ["order", "buy", "purchase", "create order"]):
            intent = "create_order"
            confidence = 0.8
            parameters = {"quantity": 1}
            context = {"urgency": "medium", "type": "transaction"}
            
        # User-related intents
        elif any(word in user_lower for word in ["user", "find user", "get user", "user info"]):
            intent = "get_user"
            confidence = 0.7
            context = {"urgency": "low", "type": "information_request"}
            
        # Notification intents
        elif any(word in user_lower for word in ["notify", "notification", "alert", "message"]):
            intent = "send_notification"
            confidence = 0.8
            parameters = {"type": "email", "urgent": "urgent" in user_lower}
            context = {"urgency": "high" if "urgent" in user_lower else "medium", "type": "communication"}
            
        # Payment intents
        elif any(word in user_lower for word in ["payment", "pay", "charge", "bill"]):
            intent = "process_payment"
            confidence = 0.7
            context = {"urgency": "high", "type": "transaction"}
        
        # Check if the determined intent is in available capabilities
        if intent != "unknown" and intent not in available_capabilities:
            # Try to find a matching capability
            for cap in available_capabilities:
                if any(word in cap for word in intent.split("_")):
                    intent = cap
                    break
            else:
                intent = "unknown"
                confidence = 0.1
        
        logger.info(f"Mock intent analysis result: {intent} (confidence: {confidence})")
        
        return IntentAnalysis(
            intent=intent,
            confidence=confidence,
            parameters=parameters,
            entities=entities,
            context=context
        )
    
    def _build_system_prompt(self, available_capabilities: List[str]) -> str:
        """Build the system prompt for intent analysis"""
        
        capabilities_text = ", ".join(available_capabilities) if available_capabilities else "No capabilities available"
        
        return f"""
You are an expert API intent analyzer. Your job is to analyze user input and determine:
1. The primary intent (which capability best matches the user's request)
2. Required parameters and their extracted values
3. Confidence score (0-1) based on how well you understand the intent
4. Relevant entities extracted from the input
5. Additional context about the request

Available API capabilities: {capabilities_text}

Guidelines:
- Choose the capability that best matches the user's intent
- Extract parameter values from the user input when possible
- Use "unknown" as intent only if no capability matches at all
- Confidence should be high (0.8+) for clear requests, lower for ambiguous ones
- Extract entities like emails, IDs, locations, names, etc.
- Assess urgency and complexity based on language used

Respond with JSON in this exact format:
{{
    "intent": "primary_capability_name_or_unknown",
    "confidence": 0.95,
    "parameters": {{
        "param_name": "extracted_value_from_input"
    }},
    "entities": {{
        "email": "user@example.com",
        "user_id": "12345",
        "location": "New York"
    }},
    "context": {{
        "urgency": "high|medium|low",
        "complexity": "simple|medium|complex",
        "tone": "formal|casual|urgent"
    }}
}}

Important:
- Only include parameters that you can extract from the user input
- Use lowercase for capability names
- Be conservative with confidence scores
- Extract as many relevant entities as possible
"""
    
    def validate_intent_analysis(self, analysis: Dict[str, Any]) -> bool:
        """Validate the structure of intent analysis result"""
        required_fields = ["intent", "confidence", "parameters", "entities", "context"]
        
        for field in required_fields:
            if field not in analysis:
                logger.warning(f"Missing required field in intent analysis: {field}")
                return False
        
        # Validate confidence is a number between 0 and 1
        confidence = analysis.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            logger.warning(f"Invalid confidence value: {confidence}")
            return False
        
        return True

class EntityExtractor:
    """Specialized entity extraction for common patterns"""
    
    @staticmethod
    def extract_email(text: str) -> List[str]:
        """Extract email addresses from text"""
        import re
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        return re.findall(email_pattern, text)
    
    @staticmethod
    def extract_phone(text: str) -> List[str]:
        """Extract phone numbers from text"""
        import re
        phone_pattern = r'\b(?:\+?1[-.\s]?)?\(?([0-9]{3})\)?[-.\s]?([0-9]{3})[-.\s]?([0-9]{4})\b'
        matches = re.findall(phone_pattern, text)
        return ['-'.join(match) for match in matches]
    
    @staticmethod
    def extract_urls(text: str) -> List[str]:
        """Extract URLs from text"""
        import re
        url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        return re.findall(url_pattern, text)
    
    @staticmethod
    def extract_numbers(text: str) -> List[str]:
        """Extract numbers from text"""
        import re
        number_pattern = r'\b\d+(?:\.\d+)?\b'
        return re.findall(number_pattern, text)
    
    @staticmethod
    def extract_dates(text: str) -> List[str]:
        """Extract dates from text"""
        import re
        date_patterns = [
            r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b',  # MM/DD/YYYY or MM-DD-YYYY
            r'\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b',    # YYYY/MM/DD or YYYY-MM-DD
            r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b'  # Month DD, YYYY
        ]
        
        dates = []
        for pattern in date_patterns:
            dates.extend(re.findall(pattern, text, re.IGNORECASE))
        
        return dates

class CapabilityMatcher:
    """Helps match user intents to available capabilities"""
    
    def __init__(self):
        self.capability_synonyms = {
            "get_user": ["find user", "lookup user", "user info", "user details", "get profile"],
            "create_order": ["place order", "buy", "purchase", "order product", "make order"],
            "get_weather": ["weather", "forecast", "temperature", "climate", "weather info"],
            "send_notification": ["notify", "alert", "message", "send message", "notification"],
            "process_payment": ["pay", "payment", "charge", "billing", "transaction"],
            "check_inventory": ["stock", "inventory", "availability", "in stock"]
        }
    
    def find_best_match(self, user_input: str, available_capabilities: List[str]) -> tuple:
        """Find the best matching capability for user input"""
        user_input_lower = user_input.lower()
        best_match = None
        best_score = 0
        
        for capability in available_capabilities:
            score = self._calculate_match_score(user_input_lower, capability)
            if score > best_score:
                best_score = score
                best_match = capability
        
        return best_match, best_score
    
    def _calculate_match_score(self, user_input: str, capability: str) -> float:
        """Calculate how well user input matches a capability"""
        score = 0
        
        # Direct match
        if capability.lower() in user_input:
            score += 1.0
        
        # Synonym match
        synonyms = self.capability_synonyms.get(capability, [])
        for synonym in synonyms:
            if synonym.lower() in user_input:
                score += 0.8
                break
        
        # Partial word match
        capability_words = capability.lower().split('_')
        for word in capability_words:
            if word in user_input:
                score += 0.3
        
        return score

class ContextAnalyzer:
    """Analyzes context and metadata from user input"""
    
    @staticmethod
    def analyze_urgency(text: str) -> str:
        """Determine urgency level from text"""
        urgent_keywords = ["urgent", "asap", "immediately", "emergency", "critical", "now", "quick"]
        high_keywords = ["soon", "today", "priority", "important"]
        
        text_lower = text.lower()
        
        if any(keyword in text_lower for keyword in urgent_keywords):
            return "high"
        elif any(keyword in text_lower for keyword in high_keywords):
            return "medium"
        else:
            return "low"
    
    @staticmethod
    def analyze_complexity(text: str) -> str:
        """Determine complexity level from text"""
        complex_indicators = ["multiple", "several", "various", "different", "complex", "detailed"]
        simple_indicators = ["just", "only", "simple", "basic", "quick"]
        
        text_lower = text.lower()
        word_count = len(text.split())
        
        if word_count > 20 or any(indicator in text_lower for indicator in complex_indicators):
            return "complex"
        elif word_count < 10 or any(indicator in text_lower for indicator in simple_indicators):
            return "simple"
        else:
            return "medium"
    
    @staticmethod
    def analyze_tone(text: str) -> str:
        """Determine tone from text"""
        formal_indicators = ["please", "would like", "could you", "thank you"]
        urgent_indicators = ["need", "must", "have to", "required"]
        
        text_lower = text.lower()
        
        if any(indicator in text_lower for indicator in urgent_indicators):
            return "urgent"
        elif any(indicator in text_lower for indicator in formal_indicators):
            return "formal"
        else:
            return "casual"