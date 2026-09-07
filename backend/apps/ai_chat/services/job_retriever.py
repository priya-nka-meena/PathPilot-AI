import os
import requests
from typing import List, Dict, Any, Optional
from django.db import connection
import logging
import re

logger = logging.getLogger(__name__)


class JobRetriever:
    """
    Retrieves jobs from PostgreSQL (historical dataset) and Adzuna (live).
    Source selection is enforced here — the LLM does not control retrieval.
    """

    def _is_job_title_relevant(self, job_title: str, query: str) -> bool:
        """
        Check if job title is relevant to the search query.
        Filters out executive, sales, and business roles that don't match the query.
        """
        if not job_title or not query:
            return False

        job_title_lower = job_title.lower()
        query_lower = query.lower()

        # Extract key role terms from query (e.g., "software engineer" → ["software", "engineer"])
        query_terms = [term.strip() for term in query_lower.split() if len(term.strip()) > 2]

        # If query has no meaningful terms, accept all
        if not query_terms:
            return True

        # Check if any query term appears in job title
        has_query_match = any(term in job_title_lower for term in query_terms)

        # Explicitly exclude irrelevant executive/sales/business roles unless query explicitly asks for them
        irrelevant_keywords = [
            'chief', 'cto', 'ceo', 'founder', 'co-founder', 'co founder',
            'director', 'head of', 'vp', 'vice president',
            'sales', 'business development', 'business manager',
            'account manager', 'relationship manager',
        ]

        # Check if job title contains irrelevant keywords
        has_irrelevant = any(kw in job_title_lower for kw in irrelevant_keywords)

        # If job has irrelevant keywords, only accept if query explicitly asks for that role
        if has_irrelevant:
            # Accept if query explicitly contains the irrelevant keyword
            return any(kw in query_lower for kw in irrelevant_keywords)

        # Accept if job title matches query terms
        return has_query_match

    def search_postgres_jobs(
        self,
        query: str,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        try:
            with connection.cursor() as cursor:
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
                results = []
                for row in cursor.fetchall():
                    job = dict(zip(columns, row))
                    job['source'] = 'dataset'
                    results.append(job)

                logger.info("Found %s PostgreSQL jobs for query: %s", len(results), query)
                return results
        except Exception as e:
            logger.error("Error searching PostgreSQL jobs: %s", str(e))
            return []

    def search_live_jobs(
        self,
        query: str,
        location: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        try:
            app_id = os.getenv('ADZUNA_APP_ID')
            app_key = os.getenv('ADZUNA_APP_KEY')

            if not app_id or not app_key:
                logger.info("Adzuna API credentials not configured")
                return []

            base_url = "https://api.adzuna.com/v1/api/jobs/in/search/1"
            params = {
                'app_id': app_id,
                'app_key': app_key,
                'what': query,
                'results_per_page': limit,
            }

            if location:
                params['where'] = location

            logger.info("Searching Adzuna API for: %s (location=%s)", query, location)
            response = requests.get(base_url, params=params, timeout=10)

            if response.status_code == 200:
                data = response.json()
                jobs = []
                for job in data.get('results', []):
                    job_title = job.get('title', '')
                    # Apply relevance filtering
                    if self._is_job_title_relevant(job_title, query):
                        jobs.append({
                            'title': job_title,
                            'company': job.get('company', {}).get('display_name'),
                            'location': job.get('location', {}).get('display_name'),
                            'description': (job.get('description') or '')[:500],
                            'salary': job.get('salary_min'),
                            'url': job.get('redirect_url'),
                            'contract_time': job.get('contract_time'),
                            'source': 'live',
                        })
                logger.info("Found %s relevant live jobs from Adzuna (filtered from %s total)", len(jobs), len(data.get('results', [])))
                return jobs

            logger.warning("Adzuna API error: %s", response.status_code)
            return []

        except Exception as e:
            logger.error("Error searching live jobs: %s", str(e))
            return []

    def get_relevant_jobs(
        self,
        user_profile: Dict[str, Any],
        query: str,
        limit: int = 10,
        source_preference: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Enforce source selection. source_preference: 'live', 'dataset', 'both', or None.
        """
        filters: Dict[str, Any] = {}
        preferred_city = user_profile.get('preferred_city')

        if preferred_city:
            filters['location'] = preferred_city
        if user_profile.get('job_type'):
            filters['job_type'] = user_profile['job_type']

        dataset_jobs: List[Dict[str, Any]] = []
        live_jobs: List[Dict[str, Any]] = []

        normalized_source = source_preference or 'both'

        if normalized_source == 'dataset':
            logger.info("Enforcing dataset-only retrieval")
            dataset_jobs = self.search_postgres_jobs(
                query=query,
                limit=limit,
                filters=filters,
            )
        elif normalized_source == 'live':
            logger.info("Enforcing live-only retrieval")
            live_jobs = self.search_live_jobs(
                query=query,
                location=preferred_city,
                limit=limit,
            )
        else:
            logger.info("Retrieving from both live and dataset sources")
            per_source_limit = max(limit // 2, 1)
            dataset_jobs = self.search_postgres_jobs(
                query=query,
                limit=per_source_limit,
                filters=filters,
            )
            live_jobs = self.search_live_jobs(
                query=query,
                location=preferred_city,
                limit=per_source_limit,
            )

        result = {
            'dataset_jobs': dataset_jobs,
            'live_jobs': live_jobs,
            'total': len(dataset_jobs) + len(live_jobs),
            'source_preference': normalized_source,
        }
        logger.info(
            "Retrieved %s jobs (dataset=%s, live=%s, source=%s)",
            result['total'],
            len(dataset_jobs),
            len(live_jobs),
            normalized_source,
        )
        return result


job_retriever = JobRetriever()
