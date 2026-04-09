from .openai_compatible import OpenAICompatibleProvider

class OpenRouterProvider(OpenAICompatibleProvider):
    def __init__(self, api_key: str):
        super().__init__(
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1/chat/completions",
            model_name="mistralai/mistral-7b-instruct",
            name="openrouter"
        )
