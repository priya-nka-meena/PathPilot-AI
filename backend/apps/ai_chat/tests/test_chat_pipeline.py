from django.test import SimpleTestCase
from unittest.mock import patch, MagicMock

from apps.ai_chat.services.chat_service import ChatService
from apps.ai_chat.services.response_formatter import ResponseFormatter
from apps.ai_chat.services.job_retriever import JobRetriever


class SourcePreferenceTests(SimpleTestCase):
    def setUp(self):
        self.service = ChatService()

    def test_negation_dataset_means_live_only(self):
        message = (
            "Find current software engineer jobs in Bangalore from live job listings only. "
            "Do not use the dataset."
        )
        self.assertEqual(self.service._detect_source_preference(message), 'live')

    def test_dataset_only_request(self):
        message = "Show me software engineer jobs from our historical dataset."
        self.assertEqual(self.service._detect_source_preference(message), 'dataset')

    def test_comparison_request(self):
        message = "Compare live software engineer jobs with our historical dataset."
        self.assertEqual(self.service._detect_source_preference(message), 'both')

    def test_live_only_request(self):
        message = "Find current live Software Engineer jobs in Delhi."
        self.assertEqual(self.service._detect_source_preference(message), 'live')


class LocationExtractionTests(SimpleTestCase):
    def setUp(self):
        self.service = ChatService()

    def test_extracts_bangalore_with_negation(self):
        message = (
            "Find current software engineer jobs in Bangalore from live job listings only. "
            "Do not use the dataset."
        )
        self.assertEqual(self.service._extract_location_from_message(message), 'Bangalore')

    def test_resolve_location_prefers_intent_over_profile(self):
        user_context = {
            'preferences': {'preferred_city': 'Delhi'},
            'basic_info': {'location': 'Delhi'},
        }
        search_intent = {'location': 'Bangalore', 'source': 'live'}
        location = self.service._resolve_location(
            "Find software engineer jobs in Bangalore.",
            user_context,
            search_intent,
        )
        self.assertEqual(location, 'Bangalore')


class SearchQueryTests(SimpleTestCase):
    def setUp(self):
        self.service = ChatService()

    def test_preserves_software_engineering_internship(self):
        message = "Find remote software engineering internships for a CSE student."
        query = self.service._extract_search_query(message, {'career': {}, 'skills': ['cse intern']})
        self.assertIn('software engineering internship', query)
        self.assertNotEqual(query, 'cse intern')

    def test_preserves_paid_remote_internship(self):
        message = "Find remote paid software engineering internships."
        query = self.service._extract_search_query(message, {})
        self.assertIn('software engineering internship', query)


class IntentValidationTests(SimpleTestCase):
    def setUp(self):
        self.service = ChatService()

    def test_validates_job_search_intent(self):
        intent = self.service._validate_search_intent({
            'intent': 'job_search',
            'query': 'software engineer',
            'location': 'Delhi',
            'source': 'live',
        })
        self.assertEqual(intent['source'], 'live')

    def test_invalid_source_becomes_none(self):
        intent = self.service._validate_search_intent({
            'intent': 'job_search',
            'query': 'software engineer',
            'location': 'Delhi',
            'source': 'invalid',
        })
        self.assertIsNone(intent['source'])


class ResponseFormatterTests(SimpleTestCase):
    def setUp(self):
        self.formatter = ResponseFormatter()

    def test_preserves_all_structured_jobs(self):
        job_data = {
            'live_jobs': [
                {'title': f'Job {i}', 'company': 'Co', 'location': 'Delhi', 'source': 'live'}
                for i in range(10)
            ],
            'dataset_jobs': [],
        }
        jobs = self.formatter.build_structured_jobs(job_data)
        self.assertEqual(len(jobs), 10)
        self.assertTrue(all(job['source'] == 'live' for job in jobs))
        self.assertTrue(all(job['source_label'] == 'Adzuna (Live)' for job in jobs))

    def test_source_labels_are_backend_controlled(self):
        job_data = {
            'live_jobs': [{'title': 'SE', 'company': 'A', 'location': 'Delhi', 'source': 'live'}],
            'dataset_jobs': [{'job_title': 'SE', 'company': 'B', 'job_location': 'Mumbai', 'source': 'dataset'}],
        }
        formatted = self.formatter.format_chat_response('answer', job_data)
        self.assertIn('Live Job API (Adzuna)', formatted['sources'])
        self.assertIn('Historical Job Dataset', formatted['sources'])
        self.assertEqual(len(formatted['jobs']), 2)


class JobRetrieverSourceEnforcementTests(SimpleTestCase):
    @patch.object(JobRetriever, 'search_postgres_jobs', return_value=[{'job_title': 'A'}])
    @patch.object(JobRetriever, 'search_live_jobs', return_value=[{'title': 'B'}])
    def test_live_only_skips_dataset(self, mock_live, mock_dataset):
        retriever = JobRetriever()
        result = retriever.get_relevant_jobs({}, 'software engineer', source_preference='live')
        mock_live.assert_called_once()
        mock_dataset.assert_not_called()
        self.assertEqual(len(result['live_jobs']), 1)
        self.assertEqual(result['dataset_jobs'], [])

    @patch.object(JobRetriever, 'search_postgres_jobs', return_value=[{'job_title': 'A'}])
    @patch.object(JobRetriever, 'search_live_jobs', return_value=[{'title': 'B'}])
    def test_dataset_only_skips_live(self, mock_live, mock_dataset):
        retriever = JobRetriever()
        result = retriever.get_relevant_jobs({}, 'software engineer', source_preference='dataset')
        mock_dataset.assert_called_once()
        mock_live.assert_not_called()
        self.assertEqual(len(result['dataset_jobs']), 1)
        self.assertEqual(result['live_jobs'], [])


class FallbackResponseTests(SimpleTestCase):
    def setUp(self):
        self.service = ChatService()

    def test_fallback_preserves_retrieved_jobs(self):
        job_data = {
            'live_jobs': [
                {'title': f'Job {i}', 'company': 'Co', 'location': 'Delhi', 'source': 'live'}
                for i in range(10)
            ],
            'dataset_jobs': [],
            'source_preference': 'live',
        }
        response = self.service._build_fallback_response(job_data, reason='quota exceeded')
        self.assertIn('Job 0', response)
        self.assertIn('Job 9', response)
        self.assertIn('Live (Adzuna)', response)
