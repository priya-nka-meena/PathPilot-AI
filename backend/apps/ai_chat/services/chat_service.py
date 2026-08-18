from typing import Dict, Any, Optional
from .llm_service import llm_service
from .job_retriever import job_retriever
from .context_builder import context_builder
from .prompt_builder import prompt_builder
from .response_formatter import response_formatter
from apps.ai_chat.models import Conversation, Message
import logging

logger = logging.getLogger(__name__)


class ChatService:
    """
    Main orchestrator service for AI chat functionality.
    Coordinates all other services to provide a complete chat experience.
    """

    def process_message(
        self,
        user,
        user_message: str,
        conversation_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Process a user message and generate an AI response.
        
        Args:
            user: The authenticated user
            user_message: The user's message
            conversation_id: Optional existing conversation ID
            
        Returns:
            Dictionary with response, conversation_id, sources, and suggested questions
        """
        try:
            logger.info(f"Processing message for user: {user.email}, conversation_id: {conversation_id}")
            
            # Get or create conversation
            if conversation_id:
                logger.info(f"Using existing conversation: {conversation_id}")
                conversation = Conversation.objects.get(id=conversation_id, user=user)
            else:
                logger.info("Creating new conversation")
                conversation = self._create_conversation(user, user_message)
            
            # Save user message
            Message.objects.create(
                conversation=conversation,
                role='user',
                content=user_message
            )
            logger.info("User message saved")
            
            # Build user context
            user_context = context_builder.build_user_context(user)
            
            # Get conversation history
            conversation_history = context_builder.build_conversation_context(conversation)
            
            # Determine if job search is needed
            job_data = self._determine_job_needs(user_message, user_context)
            
            # Build prompt
            prompt_data = prompt_builder.build_chat_prompt(
                user_message=user_message,
                user_context=user_context,
                conversation_history=conversation_history,
                job_data=job_data
            )
            
            # Generate AI response
            logger.info("Generating AI response")
            ai_response = llm_service.generate_chat_response(
                messages=prompt_data['messages'],
                system_prompt=prompt_data['system_prompt']
            )
            logger.info("AI response generated successfully")
            
            # Save AI response
            Message.objects.create(
                conversation=conversation,
                role='assistant',
                content=ai_response
            )
            logger.info("AI response saved")
            
            # Update conversation title if it's the first message
            if conversation.messages.count() == 2:  # User + Assistant
                conversation.title = self._generate_conversation_title(user_message)
                conversation.save()
                logger.info(f"Conversation title updated: {conversation.title}")
            
            # Format response
            formatted_response = response_formatter.format_chat_response(
                ai_response=ai_response,
                job_data=job_data
            )
            
            logger.info(f"Message processing completed for conversation: {conversation.id}")
            return {
                'conversation_id': conversation.id,
                'response': formatted_response['response'],
                'sources': formatted_response['sources'],
                'suggested_questions': formatted_response['suggested_questions'],
            }
        except Exception as e:
            logger.error(f"Error processing message: {str(e)}")
            raise Exception(f"Failed to process message: {str(e)}")

    def _create_conversation(self, user, first_message: str) -> Conversation:
        """Create a new conversation."""
        conversation = Conversation.objects.create(
            user=user,
            title=self._generate_conversation_title(first_message)
        )
        logger.info(f"Created new conversation {conversation.id} for user: {user.email}")
        return conversation

    def _generate_conversation_title(self, message: str) -> str:
        """Generate a title for the conversation based on the first message."""
        # Truncate to first 50 characters
        title = message.strip()[:50]
        if len(message) > 50:
            title += "..."
        return title

    def _determine_job_needs(
        self, 
        user_message: str, 
        user_context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Determine if the user is asking about jobs and retrieve relevant job data.
        
        Args:
            user_message: The user's message
            user_context: The user's profile context
            
        Returns:
            Job data if job-related query, None otherwise
        """
        job_keywords = [
            'job', 'jobs', 'career', 'position', 'role', 'opening',
            'hiring', 'company', 'salary', 'opportunity', 'apply'
        ]
        
        message_lower = user_message.lower()
        
        # Check if message contains job-related keywords
        if any(keyword in message_lower for keyword in job_keywords):
            logger.info("Job-related query detected")
            # Extract search query from message
            search_query = self._extract_search_query(user_message, user_context)
            
            # Get relevant jobs
            return job_retriever.get_relevant_jobs(
                user_profile=user_context,
                query=search_query
            )
        
        return None

    def _extract_search_query(self, user_message: str, user_context: Dict[str, Any]) -> str:
        """
        Extract a search query from the user's message.
        
        Args:
            user_message: The user's message
            user_context: The user's profile context
            
        Returns:
            Search query string
        """
        # Try to extract role/skills from message
        message_lower = user_message.lower()
        
        # Check for specific roles mentioned
        career = user_context.get('career', {})
        interested_roles = career.get('interested_roles', [])
        
        if interested_roles:
            # Use first interested role as query
            return interested_roles[0]
        
        # Extract skills as fallback
        skills = user_context.get('skills', [])
        if skills:
            return skills[0]
        
        # Default to a general search
        return "software engineer"

    def get_conversation_history(self, user) -> list:
        """
        Get all conversations for a user.
        
        Args:
            user: The authenticated user
            
        Returns:
            List of conversation dictionaries
        """
        try:
            from apps.ai_chat.serializers import ConversationListSerializer
            conversations = Conversation.objects.filter(user=user)
            logger.info(f"Retrieved {conversations.count()} conversations for user: {user.email}")
            return ConversationListSerializer(conversations, many=True).data
        except Exception as e:
            logger.error(f"Error getting conversation history: {str(e)}")
            return []

    def get_conversation_messages(self, user, conversation_id: int) -> Dict[str, Any]:
        """
        Get all messages for a specific conversation.
        
        Args:
            user: The authenticated user
            conversation_id: The conversation ID
            
        Returns:
            Conversation with messages
        """
        try:
            from apps.ai_chat.serializers import ConversationSerializer
            conversation = Conversation.objects.get(id=conversation_id, user=user)
            logger.info(f"Retrieved conversation {conversation_id} for user: {user.email}")
            return ConversationSerializer(conversation).data
        except Conversation.DoesNotExist:
            logger.warning(f"Conversation {conversation_id} not found for user: {user.email}")
            raise
        except Exception as e:
            logger.error(f"Error getting conversation messages: {str(e)}")
            raise

    def delete_conversation(self, user, conversation_id: int) -> bool:
        """
        Delete a specific conversation.
        
        Args:
            user: The authenticated user
            conversation_id: The conversation ID
            
        Returns:
            True if deleted successfully
        """
        try:
            conversation = Conversation.objects.get(id=conversation_id, user=user)
            conversation.delete()
            logger.info(f"Deleted conversation {conversation_id} for user: {user.email}")
            return True
        except Conversation.DoesNotExist:
            logger.warning(f"Conversation {conversation_id} not found for user: {user.email}")
            return False
        except Exception as e:
            logger.error(f"Error deleting conversation: {str(e)}")
            return False

    def delete_all_conversations(self, user) -> int:
        """
        Delete all conversations for a user.
        
        Args:
            user: The authenticated user
            
        Returns:
            Number of conversations deleted
        """
        try:
            count, _ = Conversation.objects.filter(user=user).delete()
            logger.info(f"Deleted {count} conversations for user: {user.email}")
            return count
        except Exception as e:
            logger.error(f"Error deleting all conversations: {str(e)}")
            return 0


# Singleton instance
chat_service = ChatService()
