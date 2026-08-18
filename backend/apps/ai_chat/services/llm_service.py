import os
import logging
from typing import Optional, Dict, Any
from google import genai

logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self):
        self.client = None
        self.model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
        self._initialized = False

    def _ensure_initialized(self):
        if self._initialized:
            return

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not loaded. Check backend/.env"
            )

        self.client = genai.Client(api_key=api_key)
        self._initialized = True

        logger.info(
            "Gemini initialized successfully with model %s",
            self.model_name
        )

    def generate_response(
        self,
        prompt: str,
        context: Optional[Dict[str, Any]] = None
    ) -> str:

        self._ensure_initialized()

        full_prompt = prompt

        if context and context.get("system_prompt"):
            full_prompt = (
                f"{context['system_prompt']}\n\n"
                f"{prompt}"
            )

        response = self.client.models.generate_content(
            model=self.model_name,
            contents=full_prompt
        )

        if not response.text:
            raise RuntimeError("Gemini returned an empty response.")

        return response.text

    def generate_chat_response(
        self,
        messages: list,
        system_prompt: Optional[str] = None
    ) -> str:

        self._ensure_initialized()

        prompt_parts = []

        if system_prompt:
            prompt_parts.append(
                f"System instructions:\n{system_prompt}"
            )

        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")

            if role == "user":
                prompt_parts.append(f"User: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")

        full_prompt = "\n\n".join(prompt_parts)

        response = self.client.models.generate_content(
            model=self.model_name,
            contents=full_prompt
        )

        if not response.text:
            raise RuntimeError("Gemini returned an empty response.")

        return response.text


llm_service = LLMService()