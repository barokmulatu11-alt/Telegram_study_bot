from .openai_compatible import OpenAICompatibleProvider

class GroqProvider(OpenAICompatibleProvider):
    def __init__(self, api_key: str):
        super().__init__(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1/chat/completions",
            model_name="llama3-8b-8192",
            name="groq"
        )
