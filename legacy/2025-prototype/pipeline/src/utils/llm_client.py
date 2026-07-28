import json
import time
import logging
import requests
import re
from typing import Dict, Tuple, Any, Optional, Callable, Union

from src.config.settings import (
    LLM_API_KEY, LLM_API_URL, LLM_MODEL,
    LLM_MAX_TOKENS, LLM_TEMPERATURE
)

# Configure logging
logger = logging.getLogger(__name__)

class LLMClient:
    """LLM API client for making requests to language models"""
    
    # Default call intervals
    CALL_INTERVAL = 0.1  # seconds
    RETRY_INTERVAL = 0.5  # seconds
    
    def __init__(
        self,
        api_url: str = None,
        model: str = None,
        api_key: str = None,
        max_tokens: int = None,
        temperature: float = None
    ):
        """
        Initialize the LLM client
        
        Args:
            api_url: API endpoint URL (defaults to settings.LLM_API_URL)
            model: Model name (defaults to settings.LLM_MODEL)
            api_key: API key (defaults to settings.LLM_API_KEY)
            max_tokens: Maximum tokens to generate (defaults to settings.LLM_MAX_TOKENS)
            temperature: Temperature for sampling (defaults to settings.LLM_TEMPERATURE)
        """
        self.api_url = api_url or LLM_API_URL or "https://api.siliconflow.cn/v1/chat/completions"
        self.model = model or LLM_MODEL or "Qwen/QwQ-32B"
        self.api_key = api_key or LLM_API_KEY
        self.max_tokens = max_tokens or LLM_MAX_TOKENS
        self.temperature = temperature or LLM_TEMPERATURE
        
        # Ensure API URL is properly formatted
        if not self.api_url.startswith("http"):
            self.api_url = "https://api.siliconflow.cn/v1/chat/completions"
            
        logger.info(f"LLM Client initialized with API: {self.api_url}")
        logger.info(f"Using model: {self.model}")
    
    def call_api(self, prompt: str) -> Tuple[Optional[str], Dict[str, int], bool]:
        """
        Call the LLM API with a prompt
        
        Args:
            prompt: Text prompt to send to the API
            
        Returns:
            tuple: (result, token_usage, success_flag)
                - result: The raw response content or None if failed
                - token_usage: Dictionary with token usage stats
                - success_flag: Boolean indicating if the call succeeded
        """
        if not self.api_key:
            logger.error("LLM API key not set. Please set LLM_API_KEY in .env file")
            return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}, False
            
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        
        # Build request payload using SiliconFlow API format
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": 0.7,
            "top_k": 50,
            "frequency_penalty": 0.5,
            "n": 1,
            "response_format": {"type": "text"}
        }
        
        try:
            logger.info(f"Calling API: {self.api_url}")
            # Disable proxies
            session = requests.Session()
            session.trust_env = False  # Don't use environment proxy settings
            
            response = session.post(self.api_url, headers=headers, json=payload)
            response.raise_for_status()
            
            result = response.json()
            
            # Extract token usage regardless of result
            usage_data = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
            if 'usage' in result:
                usage = result['usage']
                usage_data = {
                    'prompt_tokens': usage.get('prompt_tokens', 0),
                    'completion_tokens': usage.get('completion_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0)
                }
                logger.info(f"API usage - prompt tokens: {usage_data['prompt_tokens']}, "
                           f"completion tokens: {usage_data['completion_tokens']}, "
                           f"total tokens: {usage_data['total_tokens']}")
            
            # Parse SiliconFlow API response
            if ('choices' in result and 
                len(result['choices']) > 0 and 
                'message' in result['choices'][0] and
                'content' in result['choices'][0]['message']):
                
                content = result['choices'][0]['message']['content']
                return content, usage_data, True
            else:
                logger.error(f"API response format unexpected: {result}")
                return None, usage_data, False
                
        except requests.exceptions.RequestException as e:
            logger.error(f"API call failed: {e}")
            return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}, False
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse API response JSON: {e}")
            return None, {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}, False

    def call_with_retry(
        self,
        prompt: str,
        max_retries: int = 2,
        extract_json: bool = False,
        validate_func: Optional[Callable] = None,
        default_result: Any = None
    ) -> Tuple[Any, Dict[str, int]]:
        """
        Call the API with retry mechanism
        
        Args:
            prompt: Text prompt to send to the API
            max_retries: Maximum number of retry attempts
            extract_json: Whether to extract JSON from text response
            validate_func: Optional function to validate the extracted result
            default_result: Default result to return if all attempts fail
            
        Returns:
            tuple: (result, token_usage)
        """
        # Track token usage
        total_usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}
        
        for attempt in range(max_retries + 1):
            try:
                content, usage, success = self.call_api(prompt)
                
                # Accumulate token usage
                total_usage['prompt_tokens'] += usage['prompt_tokens']
                total_usage['completion_tokens'] += usage['completion_tokens']
                total_usage['total_tokens'] += usage['total_tokens']
                
                if not success or content is None:
                    logger.warning(f"API call returned no valid result, trying again ({attempt+1}/{max_retries+1})")
                    if attempt < max_retries:
                        time.sleep(self.RETRY_INTERVAL)
                        continue
                    else:
                        break
                
                # Process the response content
                result = content
                
                # Extract JSON if requested
                if extract_json:
                    try:
                        result, is_valid_json = self.extract_json(content)
                        # If JSON extraction failed
                        if not is_valid_json:
                            logger.warning(f"Failed to extract valid JSON, trying again ({attempt+1}/{max_retries+1})")
                            if attempt < max_retries:
                                time.sleep(self.RETRY_INTERVAL)
                                continue
                            else:
                                break
                    except Exception as e:
                        logger.error(f"JSON extraction error: {e}")
                        if attempt < max_retries:
                            time.sleep(self.RETRY_INTERVAL)
                            continue
                        else:
                            break
                
                # Validate result if a validation function was provided
                if validate_func and not validate_func(result):
                    logger.warning(f"Result validation failed, trying again ({attempt+1}/{max_retries+1})")
                    if attempt < max_retries:
                        time.sleep(self.RETRY_INTERVAL)
                        continue
                    else:
                        break
                
                # If we got here, everything is successful
                logger.info(f"API call successful (attempt {attempt+1}/{max_retries+1})")
                return result, total_usage
                
            except Exception as e:
                logger.warning(f"API call exception, trying again ({attempt+1}/{max_retries+1}): {e}")
                if attempt < max_retries:
                    time.sleep(self.RETRY_INTERVAL)
                    continue
                else:
                    break
        
        # All retries failed, return default result
        logger.error(f"API call failed after {max_retries+1} attempts")
        return default_result, total_usage
    
    def extract_json(self, content: str) -> Tuple[Any, bool]:
        """
        Extract JSON content from a text response
        
        Args:
            content: Text content from the API response
            
        Returns:
            tuple: (extracted_json, is_valid_json)
        """
        logger.debug(f"Extracting JSON, content length: {len(content)}")
        logger.debug(f"First 200 characters: {content[:200]}")
        
        try:
            # Try to parse the entire response directly
            result = json.loads(content)
            logger.debug(f"Successfully parsed JSON directly: {type(result)}")
            return result, True
        except json.JSONDecodeError:
            # If direct parsing fails, try to extract the JSON part from the text
            logger.debug("Direct parsing failed, trying to extract JSON part")
            
            # Try to extract JSON from code blocks
            json_pattern = r'```json\s*([\s\S]*?)\s*```'
            match = re.search(json_pattern, content)
            if match:
                json_str = match.group(1)
                try:
                    result = json.loads(json_str)
                    logger.debug(f"Successfully parsed JSON from code block: {type(result)}")
                    return result, True
                except json.JSONDecodeError:
                    logger.error(f"Failed to parse JSON from code block")
            
            # Try to match content enclosed in braces
            json_pattern = r'\{[\s\S]*\}'
            match = re.search(json_pattern, content)
            if match:
                json_str = match.group(0)
                try:
                    result = json.loads(json_str)
                    logger.debug(f"Successfully parsed JSON from braces: {type(result)}")
                    return result, True
                except json.JSONDecodeError:
                    logger.error(f"Failed to parse JSON from braces")
            
            logger.error(f"Could not extract valid JSON from response")
            return {}, False