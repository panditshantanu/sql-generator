"""
LLM Provider - Local Ollama integration
Completely free, runs models locally
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from enum import Enum


class LLMProviderType(Enum):
    """Supported LLM provider types"""
    OLLAMA = "ollama"


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers
    """

    def __init__(self, model_name: str, api_key: Optional[str] = None):
        self.model_name = model_name
        self.api_key = api_key
        self.logger = logging.getLogger(__name__)

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2000,
        **kwargs
    ) -> str:
        """
        Generate text from prompt
        
        Args:
            prompt: User prompt
            system_prompt: System prompt (optional)
            temperature: Sampling temperature (0.0 = deterministic)
            max_tokens: Maximum tokens in response
            **kwargs: Provider-specific parameters
            
        Returns:
            Generated text
        """
        pass

    @abstractmethod
    def generate_sync(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2000,
        **kwargs
    ) -> str:
        """Synchronous version of generate"""
        pass

    @abstractmethod
    async def generate_structured(
        self,
        prompt: str,
        response_schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2000,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate structured output (JSON) based on schema
        
        Args:
            prompt: User prompt
            response_schema: JSON schema for response format
            system_prompt: System prompt (optional)
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
            **kwargs: Provider-specific parameters
            
        Returns:
            Parsed JSON response matching schema
        """
        pass


class OllamaProvider(LLMProvider):
    """
    Ollama provider for local LLM models
    Completely free, runs models locally
    """

    def __init__(self, model_name: str = "llama2:7b", api_key: Optional[str] = None):
        super().__init__(model_name, api_key)
        
        try:
            import requests
            self.requests = requests
            self.base_url = "http://localhost:11434"
        except ImportError:
            raise ImportError("Install requests: pip install requests")

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2000,
        **kwargs
    ) -> str:
        """Generate using Ollama async API"""
        import aiohttp
        
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                **kwargs
            }
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/api/generate", json=payload) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"Ollama API error {response.status}: {error_text}")
                    
                    result = await response.json()
                    return result.get("response", "")
        
        except Exception as e:
            self.logger.error(f"Ollama API error: {e}")
            raise

    async def generate_structured(
        self,
        prompt: str,
        response_schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2000,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate structured JSON output with Ollama
        
        Note: Ollama doesn't enforce JSON schema natively.
        We'll add schema to system prompt and parse the response.
        """
        import aiohttp
        
        # Build enhanced system prompt with schema
        schema_prompt = self._build_schema_prompt(response_schema, system_prompt)
        
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "format": "json",  # Request JSON format
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                **kwargs
            },
            "system": schema_prompt
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/api/generate", json=payload) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"Ollama API error {response.status}: {error_text}")
                    
                    result = await response.json()
                    response_text = result.get("response", "{}")
                    
                    # Parse JSON response
                    try:
                        return json.loads(response_text)
                    except json.JSONDecodeError as e:
                        self.logger.error(f"Failed to parse JSON response: {response_text}")
                        raise ValueError(f"Invalid JSON response from model: {e}")
        
        except Exception as e:
            self.logger.error(f"Ollama structured generation error: {e}")
            raise
    
    def _build_schema_prompt(self, schema: Dict[str, Any], system_prompt: Optional[str] = None) -> str:
        """Build system prompt with JSON schema"""
        schema_desc = json.dumps(schema, indent=2)
        
        schema_instruction = f"""You must respond with valid JSON that matches this exact schema:

{schema_desc}

IMPORTANT: 
- Return ONLY valid JSON, no other text
- Match all required fields in the schema
- Use correct data types as specified
"""
        
        if system_prompt:
            return f"{system_prompt}\n\n{schema_instruction}"
        else:
            return schema_instruction

    def generate_sync(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 2000,
        **kwargs
    ) -> str:
        """Generate using Ollama sync API"""
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
                **kwargs
            }
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        
        try:
            response = self.requests.post(f"{self.base_url}/api/generate", json=payload)
            
            if response.status_code != 200:
                raise Exception(f"Ollama API error {response.status_code}: {response.text}")
            
            result = response.json()
            return result.get("response", "")
        
        except Exception as e:
            self.logger.error(f"Ollama API error: {e}")
            raise


def get_llm_provider(
    provider_type: str = "openai",
    model_name: Optional[str] = None,
    api_key: Optional[str] = None
) -> LLMProvider:
    """
    Factory function to get LLM provider
    
    Args:
        provider_type: "ollama"
        model_name: Model name (uses provider default if None)
        api_key: Not used for Ollama
        
    Returns:
        LLMProvider instance
        
    Examples:
        # Ollama (free, local)
        llm = get_llm_provider("ollama", "llama2:7b")
        llm = get_llm_provider("ollama", "codellama:7b")  # Great for SQL
    """
    provider_type = provider_type.lower()
    
    if provider_type == "ollama":
        default_model = "llama2:7b"
        return OllamaProvider(
            model_name=model_name or default_model,
            api_key=api_key
        )
    else:
        raise ValueError(f"Unknown provider type: {provider_type}. "
                        f"Supported: ollama")
