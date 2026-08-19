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

        try:
            logger.info(
                f"Processing message for user: {user.email}, "
                f"conversation_id: {conversation_id}"
            )

            # Get or create conversation
            if conversation_id:
                logger.info(f"Using existing conversation: {conversation_id}")
                conversation = Conversation.objects.get(
                    id=conversation_id,
                    user=user
                )
            else:
                logger.info("Creating new conversation")
                conversation = self._create_conversation(
                    user,
                    user_message
                )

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
            conversation_history = (
                context_builder.build_conversation_context(
                    conversation
                )
            )

            # Determine if job search is needed
            job_data = self._determine_job_needs(
                user_message,
                user_context
            )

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

            # Update conversation title if first message
            if conversation.messages.count() == 2:
                conversation.title = self._generate_conversation_title(
                    user_message
                )
                conversation.save()

            # Format response
            formatted_response = (
                response_formatter.format_chat_response(
                    ai_response=ai_response,
                    job_data=job_data
                )
            )

            return {
                'conversation_id': conversation.id,
                'response': formatted_response['response'],
                'sources': formatted_response['sources'],
                'suggested_questions':
                    formatted_response['suggested_questions'],
            }

        except Exception as e:
            logger.error(
                f"Error processing message: {str(e)}"
            )
            raise Exception(
                f"Failed to process message: {str(e)}"
            )

    def _create_conversation(
        self,
        user,
        first_message: str
    ) -> Conversation:

        conversation = Conversation.objects.create(
            user=user,
            title=self._generate_conversation_title(first_message)
        )

        logger.info(
            f"Created new conversation {conversation.id} "
            f"for user: {user.email}"
        )

        return conversation

    def _generate_conversation_title(
        self,
        message: str
    ) -> str:

        title = message.strip()[:50]

        if len(message) > 50:
            title += "..."

        return title

    def _determine_job_needs(
        self,
        user_message: str,
        user_context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:

        job_keywords = [
            'job',
            'jobs',
            'career',
            'position',
            'role',
            'opening',
            'hiring',
            'company',
            'salary',
            'opportunity',
            'apply',
            'internship',
            'intern',
            'vacancy',
            'vacancies'
        ]

        message_lower = user_message.lower()

        if any(
            keyword in message_lower
            for keyword in job_keywords
        ):
            logger.info("Job-related query detected")

            search_query = self._extract_search_query(
                user_message,
                user_context
            )

            # Use user's preferred city by default.
            # Explicit locations in the message will be improved
            # separately in the job retriever/search logic.
            location = user_context.get(
                'preferences',
                {}
            ).get('preferred_city')

            search_profile = {
                **user_context,
                'preferred_city': location
            }

            logger.info(
                f"Job search -> query: {search_query}, "
                f"location: {location}"
            )

            return job_retriever.get_relevant_jobs(
                user_profile=search_profile,
                query=search_query
            )

        return None

    def _extract_search_query(
        self,
        user_message: str,
        user_context: Dict[str, Any]
    ) -> str:

        career = user_context.get('career', {})

        interested_roles = career.get(
            'interested_roles',
            []
        )

        if interested_roles:
            return interested_roles[0]

        skills = user_context.get(
            'skills',
            []
        )

        if skills:
            return skills[0]

        return "software engineer"

    def get_conversation_history(
        self,
        user
    ) -> list:

        try:
            from apps.ai_chat.serializers import (
                ConversationListSerializer
            )

            conversations = Conversation.objects.filter(
                user=user
            )

            logger.info(
                f"Retrieved {conversations.count()} "
                f"conversations for user: {user.email}"
            )

            return ConversationListSerializer(
                conversations,
                many=True
            ).data

        except Exception as e:
            logger.error(
                f"Error getting conversation history: {str(e)}"
            )
            return []

    def get_conversation_messages(
        self,
        user,
        conversation_id: int
    ) -> Dict[str, Any]:

        try:
            from apps.ai_chat.serializers import (
                ConversationSerializer
            )

            conversation = Conversation.objects.get(
                id=conversation_id,
                user=user
            )

            return ConversationSerializer(
                conversation
            ).data

        except Conversation.DoesNotExist:
            raise

        except Exception as e:
            logger.error(
                f"Error getting conversation messages: {str(e)}"
            )
            raise

    def delete_conversation(
        self,
        user,
        conversation_id: int
    ) -> bool:

        try:
            conversation = Conversation.objects.get(
                id=conversation_id,
                user=user
            )

            conversation.delete()

            logger.info(
                f"Deleted conversation {conversation_id}"
            )

            return True

        except Conversation.DoesNotExist:
            return False

        except Exception as e:
            logger.error(
                f"Error deleting conversation: {str(e)}"
            )
            return False

    def delete_all_conversations(
        self,
        user
    ) -> int:

        try:
            count, _ = Conversation.objects.filter(
                user=user
            ).delete()

            logger.info(
                f"Deleted {count} conversations "
                f"for user: {user.email}"
            )

            return count

        except Exception as e:
            logger.error(
                f"Error deleting all conversations: {str(e)}"
            )
            return 0


# Singleton instance
chat_service = ChatService()