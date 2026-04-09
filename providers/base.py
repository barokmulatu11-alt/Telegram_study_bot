class BaseAIProvider:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.name = "Base"

    def generate(self, prompt: str) -> str:
        raise NotImplementedError("Must implement generate method.")
