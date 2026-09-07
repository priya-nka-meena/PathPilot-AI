from typing import Dict, Any, Optional, Tuple
import json
import re
import logging

from .llm_service import llm_service, QuotaExceededError
from .job_retriever import job_retriever
from .context_builder import context_builder
from .prompt_builder import prompt_builder
from .response_formatter import response_formatter
from apps.ai_chat.models import Conversation, Message

logger = logging.getLogger(__name__)


class ChatService:
    """Orchestrates AI chat: intent extraction → validated retrieval → grounded response."""

    JOB_KEYWORDS = [
        'job', 'jobs', 'career', 'position', 'role', 'opening', 'hiring',
        'company', 'salary', 'opportunity', 'apply', 'internship', 'intern',
        'vacancy', 'vacancies',
    ]

    LIVE_KEYWORDS = [
        'current', 'live', 'now', 'today', 'currently', 'live job',
        'live listing', 'live openings', 'currently hiring', 'live only',
        'current openings', 'current listings',
    ]

    DATASET_KEYWORDS = [
        'dataset', 'database', 'historical', 'archive', 'from our dataset',
        'from the dataset', 'from job dataset', 'from database',
        'historical data', 'archive data',
    ]

    NEGATION_DATASET_PATTERNS = [
        'do not use the dataset', "don't use the dataset", 'do not use dataset',
        "don't use dataset", 'without the dataset', 'without dataset',
        'exclude the dataset', 'exclude dataset', 'not use the dataset',
        'not use dataset', 'no dataset', 'skip the dataset', 'skip dataset',
        'exclude historical', 'without historical', 'do not use historical',
    ]

    NEGATION_LIVE_PATTERNS = [
        'do not use live', "don't use live", 'without live', 'exclude live',
        'not use live', 'no live jobs', 'skip live', 'without adzuna',
        'do not use adzuna', "don't use adzuna",
    ]

    COMPARISON_KEYWORDS = ['compare', 'versus', 'vs', 'against']

    def process_message(
        self,
        user,
        user_message: str,
        conversation_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        try:
            if conversation_id:
                conversation = Conversation.objects.get(id=conversation_id, user=user)
            else:
                conversation = self._create_conversation(user, user_message)

            Message.objects.create(
                conversation=conversation,
                role='user',
                content=user_message,
            )

            user_context = context_builder.build_user_context(user)
            conversation_history = context_builder.build_conversation_context(conversation)

            job_data, search_intent = self._determine_job_needs(user_message, user_context)

            prompt_data = prompt_builder.build_chat_prompt(
                user_message=user_message,
                user_context=user_context,
                conversation_history=conversation_history,
                job_data=job_data,
                search_intent=search_intent,
            )

            ai_response = self._generate_ai_response(
                prompt_data=prompt_data,
                job_data=job_data,
            )

            Message.objects.create(
                conversation=conversation,
                role='assistant',
                content=ai_response,
            )

            if conversation.messages.count() == 2:
                conversation.title = self._generate_conversation_title(user_message)
                conversation.save()

            formatted_response = response_formatter.format_chat_response(
                ai_response=ai_response,
                job_data=job_data,
                search_intent=search_intent,
            )

            return {
                'conversation_id': conversation.id,
                'response': formatted_response['response'],
                'sources': formatted_response['sources'],
                'suggested_questions': formatted_response['suggested_questions'],
                'jobs': formatted_response['jobs'],
                'search_intent': formatted_response.get('search_intent'),
            }

        except Exception as e:
            logger.error("Error processing message: %s", str(e))
            raise Exception(f"Failed to process message: {str(e)}")

    def _generate_ai_response(
        self,
        prompt_data: Dict[str, Any],
        job_data: Optional[Dict[str, Any]],
    ) -> str:
        try:
            return llm_service.generate_chat_response(
                messages=prompt_data['messages'],
                system_prompt=prompt_data['system_prompt'],
            )
        except (QuotaExceededError, Exception) as e:
            logger.warning("AI response generation failed, using fallback: %s", str(e))
            return self._build_fallback_response(job_data, reason=str(e))

    def _build_fallback_response(
        self,
        job_data: Optional[Dict[str, Any]],
        reason: str = '',
    ) -> str:
        structured_jobs = response_formatter.build_structured_jobs(job_data)

        if not structured_jobs:
            if job_data and job_data.get('source_preference') == 'live':
                return (
                    "AI explanation is temporarily unavailable, and I couldn't find "
                    "matching live openings right now. Please try again shortly or "
                    "broaden your search criteria."
                )
            if job_data and job_data.get('source_preference') == 'dataset':
                return (
                    "AI explanation is temporarily unavailable, and I couldn't find "
                    "matching jobs in the historical dataset."
                )
            return (
                "AI explanation is temporarily unavailable. "
                "Please try again in a few minutes."
            )

        lines = [
            "AI explanation is temporarily unavailable, but here are the jobs I retrieved:",
            "",
        ]

        live_jobs = [j for j in structured_jobs if j.get('source') == 'live']
        dataset_jobs = [j for j in structured_jobs if j.get('source') == 'dataset']

        if live_jobs:
            lines.append("**Current Live Openings (Adzuna):**")
            lines.append("")
            for job in live_jobs:
                lines.append(
                    f"- **{job.get('title', 'N/A')}** | {job.get('company', 'N/A')} | "
                    f"{job.get('location', 'N/A')} | Source: Live (Adzuna)"
                )
            lines.append("")

        if dataset_jobs:
            lines.append("**Historical Dataset Jobs:**")
            lines.append("")
            for job in dataset_jobs:
                lines.append(
                    f"- **{job.get('title', 'N/A')}** | {job.get('company', 'N/A')} | "
                    f"{job.get('location', 'N/A')} | Source: Historical Dataset"
                )
            lines.append("")

        if reason and 'quota' in reason.lower():
            lines.append("The AI service is temporarily rate-limited. The job listings above are real retrieved results.")

        return "\n".join(lines)

    def _create_conversation(self, user, first_message: str) -> Conversation:
        return Conversation.objects.create(
            user=user,
            title=self._generate_conversation_title(first_message),
        )

    def _generate_conversation_title(self, message: str) -> str:
        title = message.strip()[:50]
        if len(message) > 50:
            title += "..."
        return title

    def _determine_job_needs(
        self,
        user_message: str,
        user_context: Dict[str, Any],
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        message_lower = user_message.lower()

        if not any(keyword in message_lower for keyword in self.JOB_KEYWORDS):
            return None, None

        search_intent = self._resolve_search_intent(user_message, user_context)

        query = search_intent.get('query')
        if not query:
            query = self._extract_search_query(user_message, user_context)

        location = self._resolve_location(user_message, user_context, search_intent)
        source_preference = search_intent.get('source')

        search_intent.update({
            'query': query,
            'location': location,
            'source': source_preference or 'both',
        })

        search_profile = {
            **user_context,
            'preferred_city': location,
        }

        logger.info(
            "Job search -> query=%s, location=%s, source=%s",
            query,
            location,
            source_preference or 'both',
        )

        job_data = job_retriever.get_relevant_jobs(
            user_profile=search_profile,
            query=query,
            source_preference=source_preference,
        )
        job_data['search_intent'] = search_intent

        return job_data, search_intent

    def _resolve_search_intent(
        self,
        user_message: str,
        user_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        llm_intent = None
        try:
            llm_intent = self._extract_search_intent(user_message, user_context)
            if llm_intent:
                return self._validate_search_intent(llm_intent)
        except (ValueError, Exception) as e:
            logger.warning("LLM intent extraction/validation failed: %s", e)

        return self._fallback_search_intent(user_message, user_context)

    def _fallback_search_intent(
        self,
        user_message: str,
        user_context: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            'intent': 'job_search',
            'query': self._extract_search_query(user_message, user_context),
            'location': self._extract_location_from_message(user_message),
            'source': self._detect_source_preference(user_message),
        }

    def _resolve_location(
        self,
        user_message: str,
        user_context: Dict[str, Any],
        search_intent: Dict[str, Any],
    ) -> Optional[str]:
        """Explicit user/LLM location overrides profile defaults."""
        location = search_intent.get('location')
        if location:
            return location.strip()

        message_location = self._extract_location_from_message(user_message)
        if message_location:
            return message_location

        prefs = user_context.get('preferences', {})
        basic = user_context.get('basic_info', {})
        return prefs.get('preferred_city') or basic.get('location')

    def _extract_search_intent(
        self,
        user_message: str,
        user_context: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        prompt = f"""Extract job search intent from this user message.

User message: "{user_message}"

Return ONLY valid JSON:
{{
    "intent": "job_search",
    "query": "job role/skill to search (preserve full role e.g. software engineering internship, not just branch)",
    "location": "city name or null if not specified",
    "source": "live" or "dataset" or "both" or null
}}

Rules:
- "live", "current", "current openings" → source = "live"
- "dataset", "historical", "our dataset" → source = "dataset"
- "compare", "versus", "vs" → source = "both"
- "do not use the dataset" / "without dataset" / "exclude historical" → source = "live" (NOT dataset)
- "do not use live" / "without adzuna" → source = "dataset"
- Preserve the actual job role (e.g. "software engineering internship", not "cse intern")
- Branch/degree (CSE) is profile context, not the search query unless user asks for it
- Extract location without prepositions (e.g. "Bangalore" not "in Bangalore")
- Return ONLY JSON"""

        response = llm_service.generate_response(prompt)

        if '```json' in response:
            response = response.split('```json')[1].split('```')[0].strip()
        elif '```' in response:
            response = response.split('```')[1].split('```')[0].strip()

        return json.loads(response)

    def _validate_search_intent(self, intent: Dict[str, Any]) -> Dict[str, Any]:
        if intent.get('intent') != 'job_search':
            raise ValueError(f"Invalid intent: {intent.get('intent')}")

        valid_sources = {'live', 'dataset', 'both', None}
        source = intent.get('source')
        if source not in valid_sources:
            source = None

        location = intent.get('location')
        if location is not None:
            if not isinstance(location, str) or not location.strip():
                location = None
            else:
                location = location.strip()

        query = intent.get('query')
        if query is not None:
            if not isinstance(query, str) or not query.strip():
                query = None
            else:
                query = query.strip()

        return {
            'intent': 'job_search',
            'query': query,
            'location': location,
            'source': source,
        }

    def _extract_search_query(
        self,
        user_message: str,
        user_context: Dict[str, Any],
    ) -> str:
        """Extract meaningful search query from message; profile is fallback only."""
        message_lower = user_message.lower()

        role_patterns = [
            r'(remote\s+paid\s+software\s+engineering\s+internships?)',
            r'(remote\s+software\s+engineering\s+internships?)',
            r'(software\s+engineering\s+internships?)',
            r'(backend\s+(?:developer|development|engineer)(?:\s+internships?)?)',
            r'(frontend\s+(?:developer|development|engineer)(?:\s+internships?)?)',
            r'(full[\s-]?stack\s+(?:developer|engineer)(?:\s+internships?)?)',
            r'(python\s+(?:developer|engineer)(?:\s+internships?)?)',
            r'(react\s+(?:developer|engineer)(?:\s+internships?)?)',
            r'(software\s+engineer(?:ing)?(?:\s+internships?)?)',
            r'((?:paid\s+)?(?:remote\s+)?internships?)',
        ]

        for pattern in role_patterns:
            match = re.search(pattern, message_lower)
            if match:
                return match.group(1).strip()

        cleaned = message_lower
        noise_phrases = [
            'find', 'show me', 'search for', 'looking for', 'get me', 'list',
            'current', 'live', 'historical', 'from our dataset', 'from the dataset',
            'do not use the dataset', "don't use the dataset", 'job listings only',
            'openings', 'jobs in', 'jobs at', 'jobs from', 'for a cse student',
            'please', 'can you', 'could you', 'i want', 'i need',
        ]
        for phrase in noise_phrases:
            cleaned = cleaned.replace(phrase, ' ')

        cleaned = re.sub(
            r'\b(delhi|bangalore|bengaluru|mumbai|hyderabad|chennai|pune|kolkata|gurgaon|noida)\b',
            ' ',
            cleaned,
        )
        cleaned = re.sub(r'\s+', ' ', cleaned).strip(' .,!?')

        if len(cleaned) >= 3:
            return cleaned

        career = user_context.get('career', {})
        interested_roles = career.get('interested_roles', [])
        if interested_roles:
            return interested_roles[0]

        skills = user_context.get('skills', [])
        if skills:
            return skills[0]

        return 'software engineer'

    def _detect_source_preference(self, user_message: str) -> Optional[str]:
        message_lower = user_message.lower()

        if any(pattern in message_lower for pattern in self.NEGATION_DATASET_PATTERNS):
            return 'live'

        if any(pattern in message_lower for pattern in self.NEGATION_LIVE_PATTERNS):
            return 'dataset'

        has_live = any(keyword in message_lower for keyword in self.LIVE_KEYWORDS)
        has_dataset = any(keyword in message_lower for keyword in self.DATASET_KEYWORDS)
        has_comparison = any(keyword in message_lower for keyword in self.COMPARISON_KEYWORDS)

        if has_comparison and (has_live or has_dataset):
            return 'both'

        if has_live and has_dataset:
            return 'both'

        if has_live and not has_dataset:
            return 'live'

        if has_dataset and not has_live:
            return 'dataset'

        return None

    def _extract_location_from_message(self, user_message: str) -> Optional[str]:
        patterns = [
            r'\bin\s+([A-Za-z][A-Za-z\s]{1,30}?)(?:\s+(?:from|with|for|and|or|only|\.|,|!|\?)|$)',
            r'\bat\s+([A-Za-z][A-Za-z\s]{1,30}?)(?:\s+(?:from|with|for|and|or|only|\.|,|!|\?)|$)',
            r'\bnear\s+([A-Za-z][A-Za-z\s]{1,30}?)(?:\s+(?:from|with|for|and|or|only|\.|,|!|\?)|$)',
        ]

        excluded_phrases = {
            'the job dataset', 'job dataset', 'our dataset', 'the database',
            'live job listings', 'job listings', 'live listings', 'the dataset',
            'historical data', 'archive data', 'live job', 'current openings',
        }

        for pattern in patterns:
            match = re.search(pattern, user_message, re.IGNORECASE)
            if not match:
                continue

            location = re.sub(r'[,.!?]$', '', match.group(1).strip())
            location = ' '.join(word.capitalize() for word in location.split())
            location_lower = location.lower()

            if location_lower in excluded_phrases or len(location) <= 2:
                continue

            return location

        return None

    def get_conversation_history(self, user) -> list:
        from apps.ai_chat.serializers import ConversationListSerializer
        conversations = Conversation.objects.filter(user=user)
        return ConversationListSerializer(conversations, many=True).data

    def get_conversation_messages(self, user, conversation_id: int) -> Dict[str, Any]:
        from apps.ai_chat.serializers import ConversationSerializer
        conversation = Conversation.objects.get(id=conversation_id, user=user)
        return ConversationSerializer(conversation).data

    def delete_conversation(self, user, conversation_id: int) -> bool:
        try:
            conversation = Conversation.objects.get(id=conversation_id, user=user)
            conversation.delete()
            return True
        except Conversation.DoesNotExist:
            return False

    def delete_all_conversations(self, user) -> int:
        count, _ = Conversation.objects.filter(user=user).delete()
        return count


chat_service = ChatService()
