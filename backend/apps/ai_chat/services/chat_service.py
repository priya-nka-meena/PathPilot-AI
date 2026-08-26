from typing import Dict, Any, Optional
from .llm_service import llm_service, QuotaExceededError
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

            try:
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

            except QuotaExceededError as e:
                logger.warning(f"AI quota exceeded: {str(e)}")

                # Use a controlled fallback response
                ai_response = (
                    "I apologize, but the AI service is currently experiencing "
                    "high demand and quota limits. Your job data has been retrieved "
                    "successfully, but I'm unable to generate a personalized response "
                    "at this moment. Please try again in a few minutes."
                )

                # Save the fallback response
                Message.objects.create(
                    conversation=conversation,
                    role='assistant',
                    content=ai_response
                )

                logger.info("Fallback response saved due to quota limit")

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

            # Extract location from user message, fallback to profile
            message_location = self._extract_location_from_message(
                user_message
            )

            if message_location:
                location = message_location
                logger.info(
                    f"Using location from message: {location}"
                )
            else:
                location = user_context.get(
                    'preferences',
                    {}
                ).get('preferred_city')
                logger.info(
                    f"Using location from profile: {location}"
                )

            search_profile = {
                **user_context,
                'preferred_city': location
            }

            # Detect source preference
            source_preference = self._detect_source_preference(
                user_message
            )

            logger.info(
                f"Job search -> query: {search_query}, "
                f"location: {location}, "
                f"source: {source_preference or 'both'}"
            )

            return job_retriever.get_relevant_jobs(
                user_profile=search_profile,
                query=search_query,
                source_preference=source_preference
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

    def _detect_source_preference(
        self,
        user_message: str
    ) -> Optional[str]:
        """
        Detect if user wants live-only or dataset-only job sources.

        Args:
            user_message: The user's message

        Returns:
            'live', 'dataset', or None (for both sources)
        """
        message_lower = user_message.lower()

        # Live-only keywords
        live_keywords = [
            'current', 'live', 'now', 'today', 'currently',
            'live job', 'live listing', 'live openings', 'currently hiring',
            'live only', 'current openings', 'current listings'
        ]

        # Dataset-only keywords
        dataset_keywords = [
            'dataset', 'database', 'historical', 'archive',
            'from our dataset', 'from the dataset', 'from job dataset',
            'from database', 'historical data', 'archive data'
        ]

        # Check for comparison keywords (indicates both sources)
        comparison_keywords = ['compare', 'versus', 'vs', 'against', 'with']

        # Check if both live and dataset keywords are present (comparison request)
        has_live = any(keyword in message_lower for keyword in live_keywords)
        has_dataset = any(keyword in message_lower for keyword in dataset_keywords)
        has_comparison = any(keyword in message_lower for keyword in comparison_keywords)

        if has_live and has_dataset:
            logger.info("Comparison request detected - using both sources")
            return None

        if has_live and has_comparison:
            logger.info("Comparison request detected - using both sources")
            return None

        # Check for live-only indicators
        if has_live and not has_dataset:
            logger.info("Live-only source preference detected")
            return 'live'

        # Check for dataset-only indicators
        if has_dataset and not has_live:
            logger.info("Dataset-only source preference detected")
            return 'dataset'

        # Default: both sources
        return None

    def _extract_location_from_message(
        self,
        user_message: str
    ) -> Optional[str]:
        """
        Extract location from user message using pattern matching.
        Looks for patterns like "in [location]", "at [location]", etc.

        Args:
            user_message: The user's message

        Returns:
            Extracted location or None if not found
        """
        import re

        # Check if user explicitly wants dataset (not live jobs)
        dataset_keywords = ['dataset', 'database', 'historical', 'archive']
        if any(keyword in user_message.lower() for keyword in dataset_keywords):
            logger.info("Dataset-specific query detected, skipping location extraction")
            return None

        # Common patterns for location extraction
        # Pattern: "in [location]", "at [location]", "from [location]"
        # Also handles "near [location]", "around [location]"
        patterns = [
            r'\bin\s+([A-Z][a-zA-Z\s]+)(?:\s+|$|,|\.|!|\?)',
            r'\bat\s+([A-Z][a-zA-Z\s]+)(?:\s+|$|,|\.|!|\?)',
            r'\bfrom\s+([A-Z][a-zA-Z\s]+)(?:\s+|$|,|\.|!|\?)',
            r'\bnear\s+([A-Z][a-zA-Z\s]+)(?:\s+|$|,|\.|!|\?)',
            r'\baround\s+([A-Z][a-zA-Z\s]+)(?:\s+|$|,|\.|!|\?)',
        ]

        for pattern in patterns:
            match = re.search(pattern, user_message, re.IGNORECASE)
            if match:
                location = match.group(1).strip()
                # Clean up the location (remove trailing punctuation, extra spaces)
                location = re.sub(r'[,.!?]$', '', location).strip()
                # Capitalize first letter of each word
                location = ' '.join(word.capitalize() for word in location.split())

                # Filter out common non-location words and phrases
                excluded_words = [
                    'the', 'a', 'an', 'our', 'my', 'this', 'that',
                    'area', 'region', 'place', 'spot', 'location',
                    'job', 'dataset', 'database', 'historical', 'archive'
                ]
                excluded_phrases = [
                    'the job dataset', 'job dataset', 'our dataset',
                    'the database', 'job database', 'our database',
                    'historical data', 'archive data'
                ]

                location_lower = location.lower()
                if (location_lower not in excluded_words and
                    location_lower not in [p.lower() for p in excluded_phrases] and
                    len(location) > 2):
                    logger.info(f"Extracted location from message: {location}")
                    return location

        return None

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
