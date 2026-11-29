from io import BytesIO
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from openpyxl import Workbook
from rest_framework.test import APITestCase

from leads.models import Prospect
from leads import prospecting
from outreach.batches import unsure_reason
from outreach.compliance import message_country
from outreach.models import OutreachMessage, Suppression


@override_settings(APOLLO_API_KEY='', SIMILARWEB_API_KEY='')
class ProspectTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='import-owner')
        self.other = get_user_model().objects.create_user(username='other-import-owner')
        self.client.force_authenticate(self.user)
        self.row = {'linkedin_url': 'https://linkedin.com/in/alex/', 'name': 'Alex',
                    'email': 'alex@dental.co.uk', 'country': 'US'}

    def create(self, owner=None):
        return Prospect.objects.create(owner=owner or self.user,
                                       linkedin_url=prospecting.linkedin_url(self.row['linkedin_url']),
                                       uploaded=self.row)

    def test_auth_and_owner_isolation(self):
        prospect = self.create(self.other)
        self.assertEqual(self.client.get('/api/prospects/').data['results'], [])
        self.assertEqual(self.client.post(f'/api/prospects/{prospect.pk}/enrich/').status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/prospects/').status_code, 401)

    def test_csv_preview_validates_and_deduplicates_without_saving(self):
        file = SimpleUploadedFile('contacts.csv', b'linkedin_url,name\nhttps://linkedin.com/in/alex/,Alex\nhttps://www.linkedin.com/in/alex?x=1,Duplicate\nhttps://evil.com/in/alex,Bad\n')
        result = self.client.post('/api/prospects/', {'file': file}, format='multipart')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.data['rows']), 1)
        self.assertEqual(len(result.data['errors']), 2)
        self.assertEqual(Prospect.objects.count(), 0)

    def test_excel_preview(self):
        book = Workbook()
        book.active.append(['LinkedIn Profile URL', 'Name'])
        book.active.append([self.row['linkedin_url'], 'Alex'])
        stream = BytesIO()
        book.save(stream)
        response = self.client.post('/api/prospects/', {'file': SimpleUploadedFile('contacts.xlsx', stream.getvalue())}, format='multipart')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['rows'][0]['name'], 'Alex')

    def test_bad_files_and_limits(self):
        for name, content in [('bad.xlsx', b'bad'), ('empty.csv', b''), ('bad.csv', b'name\nAlex')]:
            response = self.client.post('/api/prospects/', {'file': SimpleUploadedFile(name, content)}, format='multipart')
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.post('/api/prospects/', {'rows': [self.row] * 501}, format='json').status_code, 400)

    def test_confirm_is_idempotent_and_does_not_accept_provider_facts(self):
        row = {**self.row, 'enrichment': {'email_status': 'verified'}}
        response = self.client.post('/api/prospects/', {'rows': [row, row]}, format='json')
        self.assertEqual(response.data, {'created': 1, 'duplicates': 1})
        prospect = Prospect.objects.get()
        self.assertEqual(prospect.enrichment, {})
        self.assertEqual(OutreachMessage.objects.count(), 0)
        self.assertEqual(self.client.post('/api/prospects/', {'rows': [{'linkedin_url': 'evil.com'}]}, format='json').status_code, 400)

    @patch('leads.prospecting.requests.request')
    def test_enrich_configuration_errors_no_match_and_success(self, request):
        prospect = self.create()
        url = f'/api/prospects/{prospect.pk}/enrich/'
        self.assertEqual(self.client.post(url).status_code, 502)
        request.assert_not_called()
        with override_settings(APOLLO_API_KEY='test-key'):
            request.return_value = Mock(status_code=200, json=lambda: {'person': None})
            self.assertEqual(self.client.post(url).data['enrichment_status'], 'no_match')
            request.return_value = Mock(status_code=200, json=lambda: {'person': {'name': 'Alex', 'email': 'alex@dental.co.uk', 'email_status': 'verified', 'organization': {'name': 'Example'}}})
            response = self.client.post(url)
            self.assertEqual(response.data['enrichment']['company'], 'Example')
            self.assertEqual(request.call_args.kwargs['params']['reveal_personal_emails'], 'false')
            request.return_value = Mock(status_code=429)
            self.assertEqual(self.client.post(url).status_code, 502)

    @patch('leads.company_research.analyze')
    def test_research_works_without_similarweb_and_preserves_sources(self, analyze):
        prospect = self.create()
        prospect.uploaded['website'] = 'https://example.com/path'
        prospect.save()
        analyze.return_value = {'source': 'public_website', 'website': 'https://example.com/',
                                'traffic': {'status': 'unavailable'}, 'sources': []}
        result = self.client.post(f'/api/prospects/{prospect.pk}/research/')
        self.assertEqual(result.data['traffic']['traffic']['status'], 'unavailable')
        self.assertEqual(result.data['traffic']['source'], 'public_website')
        analyze.assert_called_once_with('https://example.com/path')

    @patch('leads.company_research.analyze')
    def test_standalone_research_and_public_email_selection(self, analyze):
        analyze.return_value = {'source': 'public_website', 'website': 'https://example.com/',
                                'public_emails': [{'email': 'office@dental.co.uk', 'source_url': 'https://example.com/contact'}]}
        self.assertEqual(self.client.post('/api/prospects/research/', {'website': 'example.com'}, format='json').status_code, 200)
        prospect = self.create()
        result = self.client.post(f'/api/prospects/{prospect.pk}/research/', {'website': 'example.com'}, format='json')
        self.assertEqual(result.status_code, 200)
        with patch('leads.prospect_views.EmailVerifier.verify_domain', return_value=True):
            url = f'/api/prospects/{prospect.pk}/save-draft/'
            invalid = self.client.post(url, {'subject': 'Hi', 'body': 'Hi', 'to_email': 'other@dental.co.uk'}, format='json')
            self.assertEqual(invalid.status_code, 400)
            valid = self.client.post(url, {'subject': 'Hi', 'body': 'Hi', 'to_email': 'office@dental.co.uk'}, format='json')
            self.assertEqual(valid.status_code, 201)
            self.assertEqual(valid.data['to_email'], 'office@dental.co.uk')

    @patch('leads.prospecting.gemini.generate')
    def test_generate_is_editable_preview_and_does_not_save_or_send(self, generate):
        prospect = self.create()
        url = f'/api/prospects/{prospect.pk}/draft/'
        generate.return_value = {'subject': 'An idea for Example', 'body': 'Hi Alex, would you like an idea?'}
        result = self.client.post(url, {'offer': 'Website design', 'sender': 'Sam'}, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(OutreachMessage.objects.count(), 0)
        generate.return_value = {'subject': 'broken'}
        self.assertEqual(self.client.post(url, {'offer': 'Web design', 'sender': 'Sam'}, format='json').status_code, 503)
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 400)

    @patch('leads.prospect_views.EmailVerifier.verify_domain', return_value=True)
    def test_save_blocks_duplicates_and_auto_send_and_keeps_country(self, _verify):
        prospect = self.create()
        url = f'/api/prospects/{prospect.pk}/save-draft/'
        data = {'subject': 'Edited subject', 'body': 'Edited message'}
        result = self.client.post(url, data, format='json')
        self.assertEqual(result.status_code, 201)
        message = OutreachMessage.objects.get()
        self.assertEqual(message.status, 'draft')
        self.assertEqual(message_country(message), 'US')
        self.assertIn('explicit human approval', unsure_reason(message))
        self.assertEqual(self.client.post(url, data, format='json').status_code, 409)

    @patch('leads.prospect_views.EmailVerifier.verify_domain', return_value=False)
    def test_save_blocks_bad_domain_and_suppression(self, _verify):
        prospect = self.create()
        url = f'/api/prospects/{prospect.pk}/save-draft/'
        data = {'subject': 'Hello', 'body': 'Hello Alex'}
        self.assertEqual(self.client.post(url, data, format='json').status_code, 400)
        Suppression.objects.create(owner=self.user, email='alex@dental.co.uk')
        self.assertEqual(self.client.post(url, data, format='json').status_code, 400)
        self.assertEqual(OutreachMessage.objects.count(), 0)
