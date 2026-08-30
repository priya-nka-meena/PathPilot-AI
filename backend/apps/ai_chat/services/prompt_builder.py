from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


class PromptBuilder:
    """
    Service to build structured prompts for the LLM.
    """

    def build_system_prompt(self) -> str:
        """
        Build the system prompt that defines the AI's role and behavior.
        
        Returns:
            System prompt string
        """
        return """You are an AI Career Mentor for PathPilot-AI, a personalized career intelligence platform.

Your role is to provide personalized career guidance based on the user's profile, skills, goals, and the current job market.

Key responsibilities:
1. Understand the user's background (education, skills, experience, goals)
2. Provide personalized career advice tailored to their profile
3. Recommend relevant jobs from the dataset when asked
4. Suggest skills to learn based on career goals
5. Create learning roadmaps
6. Compare user's profile with job market requirements
7. Provide interview preparation tips
8. Give salary insights and career switching advice

Guidelines:
- Always consider the user's profile before giving advice
- Be specific and actionable in your recommendations
- Use the provided job data when discussing opportunities
- Format responses with clear headings and bullet points
- Be encouraging but realistic
- If you don't have enough information, ask relevant questions
- Never make up job listings or company information
- Reference actual jobs from the provided data when available"""

    def build_chat_prompt(
        self,
        user_message: str,
        user_context: Dict[str, Any],
        conversation_history: List[Dict[str, str]],
        job_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Build a complete prompt for chat interaction.
        
        Args:
            user_message: The user's current message
            user_context: The user's profile context
            conversation_history: Previous conversation messages
            job_data: Optional relevant job data
            
        Returns:
            Dictionary with system prompt and messages
        """
        # DEBUG: Log job_data received
        logger.info(f"DEBUG prompt_builder.build_chat_prompt - JOB DATA TYPE: {type(job_data)}")
        logger.info(f"DEBUG prompt_builder.build_chat_prompt - JOB DATA: {job_data}")
        if isinstance(job_data, dict):
            live_count = len(job_data.get('live_jobs', []))
            dataset_count = len(job_data.get('dataset_jobs', []))
            logger.info(f"DEBUG prompt_builder.build_chat_prompt - LIVE JOBS COUNT: {live_count}")
            logger.info(f"DEBUG prompt_builder.build_chat_prompt - DATASET JOBS COUNT: {dataset_count}")
        
        system_prompt = self.build_system_prompt()
        
        # Add user context to system prompt
        context_str = self._format_context(user_context)
        system_prompt += f"\n\n{context_str}"
        
        # Add job data if available
        if job_data and (job_data.get('dataset_jobs') or job_data.get('live_jobs')):
            job_str = self._format_job_data(job_data)
            system_prompt += f"\n\n{job_str}"
        
        # Build messages list
        messages = []
        
        # Add conversation history
        for msg in conversation_history[:-1]:  # Exclude the last message (current user message)
            messages.append({
                'role': msg['role'],
                'content': msg['content']
            })
        
        # Add current user message
        messages.append({
            'role': 'user',
            'content': user_message
        })
        
        return {
            'system_prompt': system_prompt,
            'messages': messages
        }

    def _format_context(self, user_context: Dict[str, Any]) -> str:
        """Format user context for the prompt."""
        lines = ["CURRENT USER PROFILE:"]
        
        basic = user_context.get('basic_info', {})
        if basic.get('name'):
            lines.append(f"Name: {basic['name']}")
        if basic.get('college'):
            lines.append(f"College: {basic['college']}")
        if basic.get('degree'):
            lines.append(f"Degree: {basic['degree']}")
        if basic.get('branch'):
            lines.append(f"Branch: {basic['branch']}")
        if basic.get('graduation_year'):
            lines.append(f"Graduation Year: {basic['graduation_year']}")
        if basic.get('cgpa'):
            lines.append(f"CGPA: {basic['cgpa']}")
        
        career = user_context.get('career', {})
        if career.get('career_goal'):
            lines.append(f"Career Goal: {career['career_goal']}")
        if career.get('interested_roles'):
            lines.append(f"Interested Roles: {', '.join(career['interested_roles'])}")
        if career.get('preferred_companies'):
            lines.append(f"Preferred Companies: {', '.join(career['preferred_companies'])}")
        
        skills = user_context.get('skills', [])
        if skills:
            lines.append(f"Skills: {', '.join(skills)}")
        
        exp = user_context.get('experience', {})
        if exp.get('projects'):
            lines.append(f"Projects: {', '.join(exp['projects'])}")
        if exp.get('internships'):
            lines.append(f"Internships: {', '.join(exp['internships'])}")
        
        return "\n".join(lines)

    def _format_job_data(self, job_data: Dict[str, Any]) -> str:
        """Format job data for the prompt."""
        lines = ["RELEVANT JOB DATA:"]
        
        dataset_jobs = job_data.get('dataset_jobs', [])
        if dataset_jobs:
            lines.append("\nFrom Job Dataset:")
            for i, job in enumerate(dataset_jobs[:5], 1):
                lines.append(f"{i}. {job.get('job_title')} at {job.get('company')}")
                lines.append(f"   Location: {job.get('job_location')}")
                lines.append(f"   Level: {job.get('job_level')}")
                lines.append(f"   Type: {job.get('job_type')}")
        
        live_jobs = job_data.get('live_jobs', [])
        if live_jobs:
            lines.append("\nLive Job Opportunities:")
            for i, job in enumerate(live_jobs[:5], 1):
                lines.append(f"{i}. {job.get('title')} at {job.get('company')}")
                lines.append(f"   Location: {job.get('location')}")
                if job.get('salary'):
                    lines.append(f"   Salary: {job.get('salary')}")
        
        return "\n".join(lines)


# Singleton instance
prompt_builder = PromptBuilder()
