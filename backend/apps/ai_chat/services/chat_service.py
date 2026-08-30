from typing import Dict, Any, Optional
import json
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
            
            # DEBUG: Log job_data after _determine_job_needs
            logger.info(f"DEBUG process_message - JOB DATA TYPE: {type(job_data)}")
            logger.info(f"DEBUG process_message - JOB DATA: {job_data}")
            if isinstance(job_data, dict):
                live_count = len(job_data.get('live_jobs', []))
                dataset_count = len(job_data.get('dataset_jobs', []))
                logger.info(f"DEBUG process_message - LIVE JOBS COUNT: {live_count}")
                logger.info(f"DEBUG process_message - DATASET JOBS COUNT: {dataset_count}")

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

                # Build fallback response with actual job data
                ai_response = (
                    "I apologize, but the AI service is currently experiencing "
                    "high demand and quota limits. I'm unable to generate a personalized "
                    "explanation at this moment, but I've successfully retrieved the job listings for you.\n\n"
                )

                # Add job listings if available
                if job_data:
                    live_jobs = job_data.get('live_jobs', [])
                    dataset_jobs = job_data.get('dataset_jobs', [])

                    if live_jobs:
                        ai_response += "**Live Job Listings:**\n\n"
                        for job in live_jobs[:10]:
                            ai_response += f"- **{job.get('title', 'N/A')}** | {job.get('company', 'N/A')} | {job.get('location', 'N/A')} | Live\n"
                        ai_response += "\n"

                    if dataset_jobs:
                        ai_response += "**Dataset Job Listings:**\n\n"
                        for job in dataset_jobs[:10]:
                            ai_response += f"- **{job.get('job_title', 'N/A')}** | {job.get('company', 'N/A')} | {job.get('job_location', 'N/A')} | Dataset\n"
                        ai_response += "\n"

                    if not live_jobs and not dataset_jobs:
                        ai_response += "No jobs were found matching your criteria.\n\n"

                    ai_response += "Please try again in a few minutes for a detailed AI analysis."
                else:
                    ai_response += "Please try again in a few minutes."

                # Save the fallback response
                Message.objects.create(
                    conversation=conversation,
                    role='assistant',
                    content=ai_response
                )

                logger.info("Fallback response with job data saved due to quota limit")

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

    def _extract_search_intent(self, user_message: str, user_context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Use LLM to extract structured search intent from user message.
        
        Returns:
            {
                'intent': 'job_search',
                'query': str or None,
                'location': str or None,
                'source': 'live' | 'dataset' | 'both' | None
            }
        """
        prompt = f"""Extract job search intent from this user message.
    
User message: "{user_message}"

Return ONLY valid JSON with this structure:
{{
    "intent": "job_search",
    "query": "job title or role (or null if not specified)",
    "location": "city name (or null if not specified)",
    "source": "live" or "dataset" or "both" (or null if not specified)
}}

Rules:
- If user says "live", "current", "now", "live job listings", "current openings" → source = "live"
- If user says "dataset", "historical", "database", "archive" → source = "dataset"
- If user says "compare", "versus", "vs" → source = "both"
- If user negates a source (e.g., "do not use the dataset") → respect the negation
- If no source specified → source = null
- Extract the actual location name (e.g., "Bangalore", not "in Bangalore")
- Extract the job role/skill (e.g., "software engineer")
- Return ONLY JSON, no other text"""

        try:
            logger.info("Attempting LLM-based intent extraction")
            response = llm_service.generate_response(prompt)
            logger.info(f"LLM response: {response}")
            
            # Parse JSON from response
            # Handle potential markdown code blocks
            if '```json' in response:
                response = response.split('```json')[1].split('```')[0].strip()
            elif '```' in response:
                response = response.split('```')[1].split('```')[0].strip()
            
            intent = json.loads(response)
            logger.info(f"Parsed LLM intent: {intent}")
            return intent
            
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM JSON response: {e}")
            return None
        except (QuotaExceededError, Exception) as e:
            logger.warning(f"LLM intent extraction failed: {e}")
            return None

    def _validate_search_intent(self, intent: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate and sanitize LLM-extracted intent.
        
        Returns validated intent or raises ValueError.
        """
        # Check intent type
        if intent.get('intent') != 'job_search':
            raise ValueError(f"Invalid intent: {intent.get('intent')}")
        
        # Validate source
        valid_sources = ['live', 'dataset', 'both', None]
        source = intent.get('source')
        if source not in valid_sources:
            logger.warning(f"Invalid source '{source}', defaulting to null")
            source = None  # Default to both
        
        # Validate location (must be string if provided)
        location = intent.get('location')
        if location is not None and not isinstance(location, str):
            logger.warning(f"Invalid location type, defaulting to null")
            location = None
        elif location is not None and len(location.strip()) == 0:
            logger.warning(f"Empty location, defaulting to null")
            location = None
        
        # Validate query (must be string if provided)
        query = intent.get('query')
        if query is not None and not isinstance(query, str):
            logger.warning(f"Invalid query type, defaulting to null")
            query = None
        elif query is not None and len(query.strip()) == 0:
            logger.warning(f"Empty query, defaulting to null")
            query = None
        
        validated = {
            'intent': 'job_search',
            'query': query,
            'location': location,
            'source': source
        }
        logger.info(f"Validated intent: {validated}")
        return validated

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

            # NEW: Try LLM-based intent extraction first
            search_intent = None
            try:
                search_intent = self._extract_search_intent(user_message, user_context)
                if search_intent:
                    search_intent = self._validate_search_intent(search_intent)
                    logger.info(f"LLM extracted intent successfully: {search_intent}")
            except (ValueError, Exception) as e:
                logger.warning(f"Intent extraction/validation failed: {e}")
                search_intent = None

            if search_intent:
                # Use LLM-extracted values
                query = search_intent.get('query')
                location = search_intent.get('location') or user_context.get('preferences', {}).get('preferred_city')
                source_preference = search_intent.get('source')
                logger.info(f"Using LLM-extracted intent: query={query}, location={location}, source={source_preference}")
            else:
                # FALLBACK: Use existing keyword-based methods
                logger.info("Falling back to keyword-based extraction")
                query = self._extract_search_query(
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

                # Detect source preference
                source_preference = self._detect_source_preference(
                    user_message
                )

            # Ensure query is not empty (fallback if LLM returned null)
            if not query:
                query = self._extract_search_query(user_message, user_context)
                logger.info(f"Query was empty, using fallback: {query}")

            search_profile = {
                **user_context,
                'preferred_city': location
            }

            logger.info(
                f"Job search -> query: {query}, "
                f"location: {location}, "
                f"source: {source_preference or 'both'}"
            )

            job_data = job_retriever.get_relevant_jobs(
                user_profile=search_profile,
                query=query,
                source_preference=source_preference
            )
            
            # DEBUG: Log job_data after retrieval
            logger.info(f"DEBUG _determine_job_needs - JOB DATA TYPE: {type(job_data)}")
            logger.info(f"DEBUG _determine_job_needs - JOB DATA: {job_data}")
            if isinstance(job_data, dict):
                live_count = len(job_data.get('live_jobs', []))
                dataset_count = len(job_data.get('dataset_jobs', []))
                logger.info(f"DEBUG _determine_job_needs - LIVE JOBS COUNT: {live_count}")
                logger.info(f"DEBUG _determine_job_needs - DATASET JOBS COUNT: {dataset_count}")
                if live_count > 0:
                    logger.info(f"DEBUG _determine_job_needs - FIRST LIVE JOB: {job_data['live_jobs'][0]}")
            
            return job_data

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
        # Stop at common prepositions and keywords
        patterns = [
            r'\bin\s+([a-zA-Z\s]+?)(?:\s+(?:from|at|in|with|for|and|or|but)|$|,|\.|!|\?)',
            r'\bat\s+([a-zA-Z\s]+?)(?:\s+(?:from|in|with|for|and|or|but)|$|,|\.|!|\?)',
            r'\bfrom\s+([a-zA-Z\s]+?)(?:\s+(?:in|at|with|for|and|or|but)|$|,|\.|!|\?)',
            r'\bnear\s+([a-zA-Z\s]+?)(?:\s+(?:from|at|in|with|for|and|or|but)|$|,|\.|!|\?)',
            r'\baround\s+([a-zA-Z\s]+?)(?:\s+(?:from|at|in|with|for|and|or|but)|$|,|\.|!|\?)',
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
                    'job', 'dataset', 'database', 'historical', 'archive',
                    'live', 'job listings', 'listings', 'only'
                ]
                excluded_phrases = [
                    'the job dataset', 'job dataset', 'our dataset',
                    'the database', 'job database', 'our database',
                    'historical data', 'archive data',
                    'live job listings', 'job listings', 'live listings'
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
