from .openai_compatible import OpenAICompatibleProvider

class MistralProvider(OpenAICompatibleProvider):
    def __init__(self, api_key: str):
        super().__init__(
            api_key=api_key,
            base_url="https://api.mistral.ai/v1/chat/completions",
            model_name="mistral-large-latest",
            name="mistral"
        )
