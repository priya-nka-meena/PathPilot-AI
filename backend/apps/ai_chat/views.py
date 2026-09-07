from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from .services.chat_service import chat_service


class ChatView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        Process a chat message and return AI response.
        
        Request body:
        {
            "message": "user message",
            "conversation_id": null (optional)
        }
        
        Response:
        {
            "conversation_id": 1,
            "response": "AI response",
            "sources": ["Live Job API (Adzuna)"],
            "suggested_questions": ["question1", "question2"],
            "jobs": [{"title": "...", "company": "...", "source": "live", ...}],
            "search_intent": {"query": "...", "location": "...", "source": "live"}
        }
        """
        try:
            user_message = request.data.get('message', '').strip()
            conversation_id = request.data.get('conversation_id')

            if not user_message:
                return Response(
                    {'error': 'Message is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            result = chat_service.process_message(
                user=request.user,
                user_message=user_message,
                conversation_id=conversation_id
            )

            return Response(result, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'error': f'Failed to process message: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ConversationHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Get all conversations for the authenticated user.
        
        Response:
        [
            {
                "id": 1,
                "title": "Conversation title",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "message_count": 5,
                "last_message": {...}
            }
        ]
        """
        try:
            conversations = chat_service.get_conversation_history(request.user)
            return Response(conversations, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'error': f'Failed to fetch conversations: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def delete(self, request):
        """
        Delete all conversations for the authenticated user.
        
        Response:
        {
            "deleted_count": 5
        }
        """
        try:
            deleted_count = chat_service.delete_all_conversations(request.user)
            return Response(
                {'deleted_count': deleted_count},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Failed to delete conversations: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ConversationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        """
        Get a specific conversation with all messages.
        
        Response:
        {
            "id": 1,
            "title": "Conversation title",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
            "messages": [
                {
                    "id": 1,
                    "role": "user",
                    "content": "message",
                    "timestamp": "2024-01-01T00:00:00Z"
                }
            ],
            "message_count": 5
        }
        """
        try:
            conversation = chat_service.get_conversation_messages(
                request.user,
                conversation_id
            )
            return Response(conversation, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'error': f'Failed to fetch conversation: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def delete(self, request, conversation_id):
        """
        Delete a specific conversation.
        
        Response:
        {
            "success": true
        }
        """
        try:
            success = chat_service.delete_conversation(
                request.user,
                conversation_id
            )
            if success:
                return Response(
                    {'success': True},
                    status=status.HTTP_200_OK
                )
            else:
                return Response(
                    {'error': 'Conversation not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
        except Exception as e:
            return Response(
                {'error': f'Failed to delete conversation: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
