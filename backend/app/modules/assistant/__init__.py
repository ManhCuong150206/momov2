"""Module assistant: chatbot (SSE), đọc ảnh, LLM (Bedrock/Ollama/bản mẫu) có bộ lọc câu trả lời,
ngân sách LLM theo ngày, kho kiến thức (RAG), gửi ca cho nhân viên.

API công khai: routers, ChatLog, Consent, LlmUsage. Điểm rủi ro luôn tính bằng module risk trước khi gọi LLM.
"""
from app.modules.assistant.api import escalation_router, router
from app.modules.assistant.models import ChatLog, Consent, LlmUsage

routers = [router, escalation_router]

__all__ = ["routers", "ChatLog", "Consent", "LlmUsage"]
