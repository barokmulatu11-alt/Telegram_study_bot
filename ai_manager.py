from config import API_KEYS
import logging
from providers.gemini import GeminiProvider
from providers.mistral import MistralProvider
from providers.groq import GroqProvider
from providers.openrouter import OpenRouterProvider

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AIProviderManager")

class AIProviderManager:
    def __init__(self):
        self.providers = []
        self.current_index = 0
        
        # Initialize providers based on available keys
        if API_KEYS.get("gemini") and API_KEYS["gemini"] != "...":
            try:
                self.providers.append(GeminiProvider(API_KEYS["gemini"]))
            except Exception as e:
                logger.error(f"Failed to initialize Gemini: {e}")
                
        if API_KEYS.get("mistral") and API_KEYS["mistral"] != "...":
            self.providers.append(MistralProvider(API_KEYS["mistral"]))
            
        if API_KEYS.get("groq") and API_KEYS["groq"] != "...":
            self.providers.append(GroqProvider(API_KEYS["groq"]))
            
        if API_KEYS.get("openrouter") and API_KEYS["openrouter"] != "...":
            self.providers.append(OpenRouterProvider(API_KEYS["openrouter"]))
            
        if not self.providers:
            logger.warning("No functional API keys found! System will fail gracefully.")

    def generate_content(self, prompt: str) -> str:
        if not self.providers:
            raise Exception("No active AI providers available. Check API keys.")
            
        max_attempts = len(self.providers) * 2
        attempts = 0
        
        while attempts < max_attempts:
            provider = self.providers[self.current_index]
            try:
                logger.info(f"Attempting to generate using {provider.name}...")
                response = provider.generate(prompt)
                
                # Check for empty responses
                if not response or len(response.strip()) == 0:
                    raise Exception("Empty response from API")
                    
                return response
            except Exception as e:
                logger.error(f"Provider {provider.name} failed: {e}")
                # Switch to the next provider
                self.current_index = (self.current_index + 1) % len(self.providers)
                logger.info(f"Switching to fallback provider: {self.providers[self.current_index].name}")
                attempts += 1
                
        raise Exception("All AI providers failed.")

# Initialize the global manager instance
ai_manager_instance = AIProviderManager()
