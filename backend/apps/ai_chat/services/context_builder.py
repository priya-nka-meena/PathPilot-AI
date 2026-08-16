from typing import Dict, Any, Optional
from apps.profiles.models import Profile
import logging

logger = logging.getLogger(__name__)


class ContextBuilder:
    """
    Service to build user context from profile and conversation history.
    """

    def build_user_context(self, user) -> Dict[str, Any]:
        """
        Build comprehensive user context from profile.
        
        Args:
            user: The user object
            
        Returns:
            Dictionary containing user profile information
        """
        try:
            profile = Profile.objects.get(user=user)
            logger.info(f"Building context for user: {user.email}")
            
            context = {
                'basic_info': {
                    'name': profile.user.full_name,
                    'email': profile.user.email,
                    'location': profile.location,
                    'college': profile.college,
                    'degree': profile.degree,
                    'branch': profile.branch,
                    'graduation_year': profile.graduation_year,
                    'cgpa': profile.cgpa,
                },
                'career': {
                    'career_goal': profile.career_goal,
                    'interested_roles': profile.interested_roles,
                    'preferred_companies': profile.preferred_companies,
                    'work_preference': profile.work_preference,
                },
                'skills': profile.skills,
                'experience': {
                    'internships': profile.internships,
                    'projects': profile.projects,
                    'open_source_contributions': profile.open_source_contributions,
                    'hackathons': profile.hackathons,
                    'experience_level': profile.experience_level,
                },
                'preferences': {
                    'preferred_city': profile.preferred_city,
                    'preferred_country': profile.preferred_country,
                    'job_type': profile.job_type,
                    'internship_or_fulltime': profile.internship_or_fulltime,
                    'company_type': profile.company_type,
                },
                'bio': profile.bio,
            }
            
            logger.info(f"Successfully built context for user with {len(context.get('skills', []))} skills")
            return context
            
        except Profile.DoesNotExist:
            logger.warning(f"Profile not found for user: {user.email}, using minimal context")
            # Return minimal context if profile doesn't exist
            return {
                'basic_info': {
                    'name': user.full_name,
                    'email': user.email,
                },
                'career': {},
                'skills': [],
                'experience': {},
                'preferences': {},
                'bio': '',
            }
        except Exception as e:
            logger.error(f"Error building user context: {str(e)}")
            # Return minimal context on error
            return {
                'basic_info': {
                    'name': user.full_name,
                    'email': user.email,
                },
                'career': {},
                'skills': [],
                'experience': {},
                'preferences': {},
                'bio': '',
            }

    def build_conversation_context(self, conversation, limit: int = 10) -> list:
        """
        Build conversation history context.
        
        Args:
            conversation: The conversation object
            limit: Maximum number of messages to include
            
        Returns:
            List of message dictionaries
        """
        try:
            messages = conversation.messages.order_by('timestamp')[:limit]
            logger.info(f"Building conversation context with {len(messages)} messages")
            
            return [
                {
                    'role': msg.role,
                    'content': msg.content
                }
                for msg in messages
            ]
        except Exception as e:
            logger.error(f"Error building conversation context: {str(e)}")
            return []

    def format_context_for_prompt(self, user_context: Dict[str, Any]) -> str:
        """
        Format user context into a readable string for the prompt.
        
        Args:
            user_context: The user context dictionary
            
        Returns:
            Formatted context string
        """
        lines = ["USER PROFILE:"]
        
        # Basic Info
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
        
        lines.append("")
        
        # Career
        career = user_context.get('career', {})
        if career.get('career_goal'):
            lines.append(f"Career Goal: {career['career_goal']}")
        if career.get('interested_roles'):
            lines.append(f"Interested Roles: {', '.join(career['interested_roles'])}")
        if career.get('preferred_companies'):
            lines.append(f"Preferred Companies: {', '.join(career['preferred_companies'])}")
        if career.get('work_preference'):
            lines.append(f"Work Preference: {career['work_preference']}")
        
        lines.append("")
        
        # Skills
        skills = user_context.get('skills', [])
        if skills:
            lines.append(f"Skills: {', '.join(skills)}")
        
        lines.append("")
        
        # Experience
        exp = user_context.get('experience', {})
        if exp.get('projects'):
            lines.append(f"Projects: {', '.join(exp['projects'])}")
        if exp.get('internships'):
            lines.append(f"Internships: {', '.join(exp['internships'])}")
        if exp.get('experience_level'):
            lines.append(f"Experience Level: {exp['experience_level']}")
        
        lines.append("")
        
        # Bio
        bio = user_context.get('bio', '')
        if bio:
            lines.append(f"About: {bio}")
        
        return "\n".join(lines)


# Singleton instance
context_builder = ContextBuilder()
