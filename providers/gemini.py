from .base import BaseAIProvider
import google.generativeai as genai

class GeminiProvider(BaseAIProvider):
    def __init__(self, api_key: str):
        super().__init__(api_key)
        self.name = "gemini"
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel("gemini-1.5-flash") # Using standard robust model

    def generate(self, prompt: str) -> str:
        response = self.model.generate_content(prompt)
        return response.text
