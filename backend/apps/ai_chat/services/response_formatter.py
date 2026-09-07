from typing import Dict, Any, List, Optional
import re
import logging

logger = logging.getLogger(__name__)


class ResponseFormatter:
    """
    Service to format AI responses and preserve structured job data.
    Backend-controlled metadata is the source of truth for jobs and sources.
    """

    def format_chat_response(
        self,
        ai_response: str,
        job_data: Optional[Dict[str, Any]] = None,
        search_intent: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        structured_jobs = self.build_structured_jobs(job_data)
        sources = self._extract_sources(job_data, structured_jobs)
        suggested_questions = self._generate_suggested_questions(ai_response)

        return {
            'response': ai_response,
            'sources': sources,
            'suggested_questions': suggested_questions,
            'jobs': structured_jobs,
            'search_intent': search_intent,
        }

    def build_structured_jobs(
        self,
        job_data: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Normalize retrieved jobs into a single backend-controlled list."""
        if not job_data:
            return []

        jobs: List[Dict[str, Any]] = []

        for job in job_data.get('live_jobs', []):
            jobs.append({
                'title': job.get('title'),
                'company': job.get('company'),
                'location': job.get('location'),
                'salary': job.get('salary'),
                'url': job.get('url'),
                'source': 'live',
                'source_label': 'Adzuna (Live)',
            })

        for job in job_data.get('dataset_jobs', []):
            jobs.append({
                'title': job.get('job_title'),
                'company': job.get('company'),
                'location': job.get('job_location'),
                'level': job.get('job_level'),
                'type': job.get('job_type'),
                'source': 'dataset',
                'source_label': 'Historical Dataset',
            })

        return jobs

    def _extract_sources(
        self,
        job_data: Optional[Dict[str, Any]],
        structured_jobs: List[Dict[str, Any]],
    ) -> List[str]:
        """Backend-controlled source labels — never inferred from LLM prose."""
        sources: List[str] = []

        if job_data:
            if job_data.get('live_jobs'):
                sources.append('Live Job API (Adzuna)')
            if job_data.get('dataset_jobs'):
                sources.append('Historical Job Dataset')

        if not sources and structured_jobs:
            live_present = any(job.get('source') == 'live' for job in structured_jobs)
            dataset_present = any(job.get('source') == 'dataset' for job in structured_jobs)
            if live_present:
                sources.append('Live Job API (Adzuna)')
            if dataset_present:
                sources.append('Historical Job Dataset')

        if not sources:
            sources.append('AI Knowledge Base')

        return sources

    def _generate_suggested_questions(self, response: str) -> List[str]:
        default_questions = [
            "What skills should I learn next?",
            "How can I improve my profile?",
            "What jobs match my skills?",
            "Create a learning roadmap for me",
        ]

        contextual_questions: List[str] = []
        response_lower = response.lower()

        if 'skill' in response_lower or 'learn' in response_lower:
            contextual_questions.append("How long will it take to learn these skills?")
            contextual_questions.append("What are the best resources to learn these skills?")

        if 'job' in response_lower or 'career' in response_lower:
            contextual_questions.append("What's the salary range for these roles?")
            contextual_questions.append("Which companies are hiring for these roles?")

        if 'project' in response_lower:
            contextual_questions.append("Can you suggest more project ideas?")

        if 'resume' in response_lower or 'interview' in response_lower:
            contextual_questions.append("What are common interview questions for this role?")

        all_questions = contextual_questions + default_questions
        return all_questions[:4]

    def extract_code_blocks(self, response: str) -> List[Dict[str, str]]:
        code_blocks = []
        pattern = r'```(\w+)?\n(.*?)```'
        matches = re.findall(pattern, response, re.DOTALL)

        for lang, code in matches:
            code_blocks.append({
                'language': lang or 'text',
                'code': code.strip(),
            })

        return code_blocks


response_formatter = ResponseFormatter()
