"""
Gemini LLM Wrapper for LangChain

Provides LangChain-compatible LLM using Google Gemini API.
"""

import logging
from typing import Optional, List, Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from pydantic import Field
from google import genai
from google.genai import types

from src.config import settings
from src.utils.rate_limiter import get_llm_limiter

logger = logging.getLogger(__name__)


class GeminiLLM(BaseChatModel):
    """
    LangChain-compatible Gemini LLM wrapper.

    Uses Gemini models for text generation.
    """

    model_name: str = Field(default_factory=lambda: settings.GEMINI_LLM_MODEL)
    temperature: float = Field(default_factory=lambda: settings.GEMINI_TEMPERATURE)
    client: Any = Field(default=None, exclude=True)

    def __init__(self, **kwargs):
        """Initialize Gemini LLM."""
        super().__init__(**kwargs)

        # Configure proxy if GEMINI_PROXY_URL is set
        if settings.GEMINI_PROXY_URL:
            http_options = types.HttpOptions(base_url=settings.GEMINI_PROXY_URL)
            self.client = genai.Client(
                api_key=settings.GOOGLE_API_KEY,
                http_options=http_options
            )
            logger.info(
                f"Initialized Gemini LLM with model: {self.model_name} "
                f"via proxy: {settings.GEMINI_PROXY_URL}"
            )
        else:
            self.client = genai.Client(api_key=settings.GOOGLE_API_KEY)
            logger.info(f"Initialized Gemini LLM with model: {self.model_name}")

    @property
    def _llm_type(self) -> str:
        """Return type of LLM."""
        return "gemini"

    def _convert_messages(
        self,
        messages: List[BaseMessage]
    ) -> tuple[Optional[str], List[dict]]:
        """
        Convert LangChain messages to Gemini format.

        Args:
            messages: List of LangChain messages

        Returns:
            Tuple of (system_instruction, gemini_messages)
        """
        system_instruction = None
        gemini_messages = []

        for msg in messages:
            if isinstance(msg, SystemMessage):
                system_instruction = msg.content
            elif isinstance(msg, HumanMessage):
                gemini_messages.append({
                    "role": "user",
                    "parts": [msg.content]
                })
            elif isinstance(msg, AIMessage):
                gemini_messages.append({
                    "role": "model",
                    "parts": [msg.content]
                })

        return system_instruction, gemini_messages

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        Synchronous generation.

        Args:
            messages: List of messages
            stop: Optional stop sequences
            run_manager: Callback manager
            **kwargs: Additional arguments

        Returns:
            ChatResult with generated message
        """
        system_instruction, gemini_messages = self._convert_messages(messages)

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=gemini_messages,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=self.temperature,
                    stop_sequences=stop or []
                )
            )

            text = response.text if hasattr(response, 'text') else str(response)

            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content=text))]
            )

        except Exception as e:
            logger.error(f"Gemini LLM generation failed: {e}")
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content="Извините, произошла ошибка при генерации ответа."
                        )
                    )
                ]
            )

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> ChatResult:
        """
        Asynchronous generation with rate limiting.

        Args:
            messages: List of messages
            stop: Optional stop sequences
            run_manager: Callback manager
            **kwargs: Additional arguments

        Returns:
            ChatResult with generated message
        """
        system_instruction, gemini_messages = self._convert_messages(messages)
        limiter = get_llm_limiter()

        try:
            async def _do_generate():
                response = await self.client.aio.models.generate_content(
                    model=self.model_name,
                    contents=gemini_messages,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        temperature=self.temperature,
                        stop_sequences=stop or []
                    )
                )
                return response

            response = await limiter.execute_with_retry(_do_generate)
            text = response.text if hasattr(response, 'text') else str(response)

            logger.debug(f"Generated response ({len(text)} chars)")

            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content=text))]
            )

        except Exception as e:
            logger.error(f"Gemini LLM async generation failed after retries: {e}")
            return ChatResult(
                generations=[
                    ChatGeneration(
                        message=AIMessage(
                            content="Извините, произошла ошибка при генерации ответа."
                        )
                    )
                ]
            )


# Singleton instance
_llm: Optional[GeminiLLM] = None


def get_llm() -> GeminiLLM:
    """
    Get singleton LLM instance.

    Returns:
        GeminiLLM instance
    """
    global _llm
    if _llm is None:
        _llm = GeminiLLM()
    return _llm
