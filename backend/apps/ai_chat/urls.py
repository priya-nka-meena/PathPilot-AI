from django.urls import path
from .views import ChatView, ConversationHistoryView, ConversationDetailView

urlpatterns = [
    path('chat/', ChatView.as_view(), name='chat'),
    path('chat/history/', ConversationHistoryView.as_view(), name='chat-history'),
    path('chat/<int:conversation_id>/', ConversationDetailView.as_view(), name='chat-detail'),
]
