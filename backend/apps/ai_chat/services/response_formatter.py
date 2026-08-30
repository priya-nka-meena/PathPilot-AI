from typing import Dict, Any, List, Optional
import re
import logging

logger = logging.getLogger(__name__)


class ResponseFormatter:
    """
    Service to format AI responses and extract additional information.
    """

    def format_chat_response(
        self,
        ai_response: str,
        job_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Format the AI response for the frontend.
        
        Args:
            ai_response: The raw AI response text
            job_data: Optional job data that was used
            
        Returns:
            Formatted response dictionary
        """
        # DEBUG: Log job_data received
        logger.info(f"DEBUG response_formatter.format_chat_response - JOB DATA TYPE: {type(job_data)}")
        logger.info(f"DEBUG response_formatter.format_chat_response - JOB DATA: {job_data}")
        if isinstance(job_data, dict):
            live_count = len(job_data.get('live_jobs', []))
            dataset_count = len(job_data.get('dataset_jobs', []))
            logger.info(f"DEBUG response_formatter.format_chat_response - LIVE JOBS COUNT: {live_count}")
            logger.info(f"DEBUG response_formatter.format_chat_response - DATASET JOBS COUNT: {dataset_count}")
        
        try:
            logger.info(f"Formatting AI response of length: {len(ai_response)}")
            sources = self._extract_sources(job_data)
            suggested_questions = self._generate_suggested_questions(ai_response)
            
            logger.info(f"Extracted {len(sources)} sources and {len(suggested_questions)} suggested questions")
            
            return {
                'response': ai_response,
                'sources': sources,
                'suggested_questions': suggested_questions,
            }
        except Exception as e:
            logger.error(f"Error formatting response: {str(e)}")
            # Return basic response on error
            return {
                'response': ai_response,
                'sources': ["AI Knowledge Base"],
                'suggested_questions': [
                    "What skills should I learn next?",
                    "How can I improve my profile?",
                    "What jobs match my skills?",
                    "Create a learning roadmap for me",
                ],
            }

    def _extract_sources(self, job_data: Optional[Dict[str, Any]]) -> List[str]:
        """Extract source information from job data."""
        sources = []
        
        if job_data:
            if job_data.get('dataset_jobs'):
                sources.append("Job Dataset")
                logger.info(f"Added Job Dataset source with {len(job_data['dataset_jobs'])} jobs")
            if job_data.get('live_jobs'):
                sources.append("Live Job API (Adzuna)")
                logger.info(f"Added Live Job API source with {len(job_data['live_jobs'])} jobs")
        
        if not sources:
            sources.append("AI Knowledge Base")
            logger.info("Using AI Knowledge Base as default source")
        
        return sources

    def _generate_suggested_questions(self, response: str) -> List[str]:
        """
        Generate suggested follow-up questions based on the response.
        
        Args:
            response: The AI response
            
        Returns:
            List of suggested questions
        """
        # Default suggested questions
        default_questions = [
            "What skills should I learn next?",
            "How can I improve my profile?",
            "What jobs match my skills?",
            "Create a learning roadmap for me",
        ]
        
        # Analyze response to generate contextual suggestions
        contextual_questions = []
        
        response_lower = response.lower()
        
        if 'skill' in response_lower or 'learn' in response_lower:
            contextual_questions.append("How long will it take to learn these skills?")
            contextual_questions.append("What are the best resources to learn these skills?")
        
        if 'job' in response_lower or 'career' in response_lower:
            contextual_questions.append("What's the salary range for these roles?")
            contextual_questions.append("Which companies are hiring for these roles?")
        
        if 'project' in response_lower:
            contextual_questions.append("Can you suggest more project ideas?")
            contextual_questions.append("How should I showcase these projects?")
        
        if 'resume' in response_lower or 'interview' in response_lower:
            contextual_questions.append("What are common interview questions for this role?")
            contextual_questions.append("How should I format my resume?")
        
        # Combine contextual with defaults, limit to 4
        all_questions = contextual_questions + default_questions
        return all_questions[:4]

    def extract_code_blocks(self, response: str) -> List[Dict[str, str]]:
        """
        Extract code blocks from the response.
        
        Args:
            response: The AI response
            
        Returns:
            List of code block dictionaries with language and code
        """
        code_blocks = []
        pattern = r'```(\w+)?\n(.*?)```'
        matches = re.findall(pattern, response, re.DOTALL)
        
        for lang, code in matches:
            code_blocks.append({
                'language': lang or 'text',
                'code': code.strip()
            })
        
        return code_blocks

    def format_markdown(self, text: str) -> str:
        """
        Basic markdown formatting for display.
        
        Args:
            text: The text to format
            
        Returns:
            Formatted text
        """
        # This is a placeholder - in production, use a proper markdown library
        # For now, return as-is and let frontend handle markdown rendering
        return text


# Singleton instance
response_formatter = ResponseFormatter()
