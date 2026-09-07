from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


class PromptBuilder:
    """Build structured prompts with clear sections and grounding rules."""

    def build_system_prompt(self) -> str:
        return """You are an AI Career Mentor for PathPilot-AI.

Your role is to provide personalized career guidance using the user's profile and retrieved job data.

CRITICAL RULES:
- Retrieved job data is the ONLY source of truth for job listings.
- NEVER invent job titles, companies, locations, salaries, URLs, or sources.
- NEVER relabel a live job as a dataset job or vice versa.
- NEVER claim a job is live/current unless it appears under LIVE JOBS.
- NEVER claim a job is from the historical dataset unless it appears under HISTORICAL DATASET JOBS.
- If no jobs were retrieved for a source, say so honestly.
- List ALL jobs provided in the retrieved data — do not summarize down to one job.
- Use profile context for personalization, but explicit user instructions override profile defaults.
- Do not claim salary or paid/unpaid status unless explicitly present in retrieved data."""

    def build_chat_prompt(
        self,
        user_message: str,
        user_context: Dict[str, Any],
        conversation_history: List[Dict[str, str]],
        job_data: Optional[Dict[str, Any]] = None,
        search_intent: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        system_prompt = self.build_system_prompt()

        system_prompt += "\n\n" + self._format_context(user_context)

        if search_intent:
            system_prompt += "\n\n" + self._format_search_intent(search_intent)

        if job_data and (job_data.get('dataset_jobs') or job_data.get('live_jobs')):
            system_prompt += "\n\n" + self._format_job_data(job_data)
        elif search_intent and search_intent.get('intent') == 'job_search':
            system_prompt += (
                "\n\nRETRIEVED JOBS: None matched the search criteria. "
                "Tell the user honestly that no matching jobs were found."
            )

        system_prompt += (
            "\n\nRESPONSE FORMAT:\n"
            "- Answer the user's actual request clearly.\n"
            "- If live jobs were retrieved, introduce them as current/live openings.\n"
            "- If dataset jobs were retrieved, introduce them as historical/dataset results.\n"
            "- If both were retrieved, use separate sections: 'Live Jobs' and 'Historical Dataset Jobs'.\n"
            "- For each job, include title, company, location, and source (Live or Historical Dataset).\n"
            "- Include every retrieved job listed above."
        )

        messages = []
        for msg in conversation_history[:-1]:
            messages.append({
                'role': msg['role'],
                'content': msg['content'],
            })

        messages.append({
            'role': 'user',
            'content': user_message,
        })

        return {
            'system_prompt': system_prompt,
            'messages': messages,
        }

    def _format_search_intent(self, search_intent: Dict[str, Any]) -> str:
        lines = ["STRUCTURED SEARCH INTENT (backend-validated):"]
        lines.append(f"Intent: {search_intent.get('intent', 'job_search')}")
        lines.append(f"Query: {search_intent.get('query') or 'not specified'}")
        lines.append(f"Location: {search_intent.get('location') or 'not specified (profile fallback may apply)'}")
        source = search_intent.get('source') or 'both'
        lines.append(f"Source: {source}")
        return "\n".join(lines)

    def _format_context(self, user_context: Dict[str, Any]) -> str:
        lines = ["USER PROFILE:"]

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
        if basic.get('location'):
            lines.append(f"Location: {basic['location']}")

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
            lines.append(f"Projects: {', '.join(str(p) for p in exp['projects'])}")
        if exp.get('internships'):
            lines.append(f"Internships: {', '.join(str(i) for i in exp['internships'])}")

        prefs = user_context.get('preferences', {})
        if prefs.get('preferred_city'):
            lines.append(f"Preferred City (fallback only): {prefs['preferred_city']}")

        return "\n".join(lines)

    def _format_job_data(self, job_data: Dict[str, Any]) -> str:
        lines = ["RETRIEVED JOB DATA (source of truth — use ALL jobs listed):"]

        live_jobs = job_data.get('live_jobs', [])
        if live_jobs:
            lines.append("\nLIVE JOBS (current openings from Adzuna):")
            for i, job in enumerate(live_jobs, 1):
                lines.append(f"{i}. Title: {job.get('title')}")
                lines.append(f"   Company: {job.get('company')}")
                lines.append(f"   Location: {job.get('location')}")
                lines.append(f"   Source: Live (Adzuna)")
                if job.get('salary'):
                    lines.append(f"   Salary: {job.get('salary')}")
                if job.get('url'):
                    lines.append(f"   URL: {job.get('url')}")

        dataset_jobs = job_data.get('dataset_jobs', [])
        if dataset_jobs:
            lines.append("\nHISTORICAL DATASET JOBS (from PostgreSQL):")
            for i, job in enumerate(dataset_jobs, 1):
                lines.append(f"{i}. Title: {job.get('job_title')}")
                lines.append(f"   Company: {job.get('company')}")
                lines.append(f"   Location: {job.get('job_location')}")
                lines.append(f"   Source: Historical Dataset")
                if job.get('job_level'):
                    lines.append(f"   Level: {job.get('job_level')}")
                if job.get('job_type'):
                    lines.append(f"   Type: {job.get('job_type')}")

        if not live_jobs and not dataset_jobs:
            lines.append("\nNo jobs were retrieved for this search.")

        return "\n".join(lines)


prompt_builder = PromptBuilder()
