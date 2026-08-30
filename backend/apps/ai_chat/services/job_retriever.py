import requests
from typing import List, Dict, Any, Optional
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class JobRetriever:
    """
    Service to retrieve relevant jobs from PostgreSQL dataset and live job APIs.
    """

    def __init__(self):
        self.adzuna_app_id = None  # Will be loaded from environment
        self.adzuna_app_key = None  # Will be loaded from environment

    def search_postgres_jobs(
        self, 
        query: str, 
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for jobs in the PostgreSQL dataset.
        
        Args:
            query: Search query (skills, role, company, etc.)
            limit: Maximum number of results
            filters: Optional filters (location, job_type, etc.)
            
        Returns:
            List of job dictionaries
        """
        try:
            with connection.cursor() as cursor:
                # Check if jobs table exists
                cursor.execute("""
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables 
                        WHERE table_schema = 'public' 
                        AND table_name = 'jobs'
                    )
                """)
                table_exists = cursor.fetchone()[0]
                
                if not table_exists:
                    logger.info("Jobs table does not exist in database")
                    return []
                
                # Build search query
                sql = """
                    SELECT 
                        job_title, 
                        company, 
                        job_location, 
                        job_level, 
                        job_type,
                        search_position,
                        search_city,
                        search_country
                    FROM jobs
                    WHERE 
                        job_title ILIKE %s 
                        OR company ILIKE %s 
                        OR search_position ILIKE %s
                """
                params = [f'%{query}%', f'%{query}%', f'%{query}%']
                
                # Add filters if provided
                if filters:
                    if filters.get('location'):
                        sql += " AND job_location ILIKE %s"
                        params.append(f"%{filters['location']}%")
                    if filters.get('job_type'):
                        sql += " AND job_type = %s"
                        params.append(filters['job_type'])
                
                sql += f" LIMIT {limit}"
                
                cursor.execute(sql, params)
                columns = [desc[0] for desc in cursor.description]
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]
                
                logger.info(f"Found {len(results)} PostgreSQL jobs for query: {query}")
                return results
        except Exception as e:
            logger.error(f"Error searching PostgreSQL jobs: {str(e)}")
            return []

    def search_live_jobs(
        self, 
        query: str, 
        location: Optional[str] = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Search for live jobs using Adzuna API.
        
        Args:
            query: Search query (skills, role, etc.)
            location: Optional location filter
            limit: Maximum number of results
            
        Returns:
            List of live job dictionaries
        """
        try:
            # Load API credentials from environment
            import os
            app_id = os.getenv('ADZUNA_APP_ID')
            app_key = os.getenv('ADZUNA_APP_KEY')
            
            if not app_id or not app_key:
                logger.info("Adzuna API credentials not configured")
                return []
            
            # Build API URL
            base_url = "https://api.adzuna.com/v1/api/jobs/in/search/1"
            params = {
                'app_id': app_id,
                'app_key': app_key,
                'what': query,
                'results_per_page': limit,
            }
            
            if location:
                params['where'] = location
            
            logger.info(f"Searching Adzuna API for: {query}")
            response = requests.get(base_url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                jobs = []
                for job in data.get('results', []):
                    jobs.append({
                        'title': job.get('title'),
                        'company': job.get('company', {}).get('display_name'),
                        'location': job.get('location', {}).get('display_name'),
                        'description': job.get('description', '')[:500],
                        'salary': job.get('salary_min'),
                        'url': job.get('redirect_url'),
                        'contract_time': job.get('contract_time'),
                        'source': 'live'
                    })
                logger.info(f"Found {len(jobs)} live jobs from Adzuna")
                return jobs
            else:
                logger.warning(f"Adzuna API error: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error searching live jobs: {str(e)}")
            return []

    def get_relevant_jobs(
        self, 
        user_profile: Dict[str, Any], 
        query: str,
        limit: int = 10,
        source_preference: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get relevant jobs combining PostgreSQL dataset and live jobs.
        
        Args:
            user_profile: User's profile data
            query: User's search query
            limit: Total number of jobs to return
            source_preference: 'live', 'dataset', 'both', or None (default: both)
            
        Returns:
            Dictionary with 'dataset_jobs' and 'live_jobs'
        """
        # Extract filters from user profile
        filters = {}
        preferred_city = user_profile.get('preferred_city')
        
        if preferred_city:
            filters['location'] = preferred_city
        if user_profile.get('job_type'):
            filters['job_type'] = user_profile['job_type']
        
        dataset_jobs = []
        live_jobs = []
        
        # Search based on source preference
        if source_preference == 'dataset':
            logger.info("Dataset-only request detected")
            dataset_jobs = self.search_postgres_jobs(
                query=query,
                limit=limit,
                filters=filters
            )
        elif source_preference == 'live':
            logger.info("Live-only request detected")
            live_jobs = self.search_live_jobs(
                query=query,
                location=preferred_city,
                limit=limit
            )
        else:
            # Default: both sources
            logger.info("Both sources requested")
            dataset_jobs = self.search_postgres_jobs(
                query=query,
                limit=limit - 5,  # Reserve space for live jobs
                filters=filters
            )
            live_jobs = self.search_live_jobs(
                query=query,
                location=user_profile.get('preferred_city'),
                limit=5
            )
        
        result = {
            'dataset_jobs': dataset_jobs,
            'live_jobs': live_jobs,
            'total': len(dataset_jobs) + len(live_jobs)
        }
        logger.info(f"Total jobs retrieved: {result['total']} (dataset: {len(dataset_jobs)}, live: {len(live_jobs)})")
        return result


# Singleton instance
job_retriever = JobRetriever()
