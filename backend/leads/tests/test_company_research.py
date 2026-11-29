from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from leads import company_research as research


def page(url='https://dental.co.uk/', html=None):
    return {'url': url, 'html': html or '<html><title>ABC Dental</title><meta name="description" content="Dental clinic in Leeds"><h1>Dental clinic</h1><h2>Implants</h2><a href="/contact">Contact</a><img src="a.png"><script src="/wp-content/a.js"></script></html>',
            'headers': {'Content-Type': 'text/html', 'Strict-Transport-Security': 'max-age=31536000'},
            'bytes': 300, 'fetch_ms': 100}


class WebsiteResearchTests(SimpleTestCase):
    def test_rejects_nonweb_private_and_linkedin_urls(self):
        for url in ('file:///etc/passwd', 'http://user:pass@company.com', 'https://company.com:444/', 'https://linkedin.com/in/name'):
            with self.assertRaises(research.ResearchError):
                research.public_url(url)
        with patch('leads.company_research.socket.getaddrinfo', return_value=[(None, None, None, None, ('127.0.0.1', 443))]):
            with self.assertRaises(research.ResearchError):
                research.resolve_public('company.com', 443)

    @patch('leads.company_research.resolve_public', return_value='8.8.8.8')
    @patch('leads.company_research.urllib3.HTTPSConnectionPool')
    def test_pins_public_ip_and_keeps_tls_hostname_verification(self, pool, _resolve):
        response = Mock(status=200, headers={'content-type': 'text/html'})
        response.read.return_value = b'<html>Example</html>'
        pool.return_value.urlopen.return_value = response
        result = research.fetch_page('https://company.com/')
        self.assertIn('Example', result['html'])
        self.assertEqual(pool.call_args.args[0], '8.8.8.8')
        self.assertEqual(pool.call_args.kwargs['assert_hostname'], 'company.com')
        self.assertEqual(pool.call_args.kwargs['server_hostname'], 'company.com')
        self.assertFalse(pool.return_value.urlopen.call_args.kwargs['redirect'])

    @patch('leads.company_research.resolve_public')
    @patch('leads.company_research.urllib3.HTTPSConnectionPool')
    def test_redirect_is_checked_and_oversize_page_is_rejected(self, pool, resolve):
        resolve.side_effect = ['8.8.8.8', research.ResearchError('Blocked private IP')]
        pool.return_value.urlopen.return_value = Mock(status=302, headers={'location': 'https://127.0.0.1/'})
        with self.assertRaises(research.ResearchError):
            research.fetch_page('https://company.com')
        self.assertEqual(resolve.call_count, 2)
        resolve.side_effect = None
        resolve.return_value = '8.8.8.8'
        response = Mock(status=200, headers={'content-type': 'text/html'})
        response.read.return_value = b'x' * (research.MAX_BYTES + 1)
        pool.return_value.urlopen.return_value = response
        with self.assertRaises(research.ResearchError):
            research.fetch_page('https://company.com')

    @patch('leads.company_research.fetch_page')
    def test_extracts_evidence_and_published_emails_without_inventing_traffic(self, fetch):
        fetch.side_effect = [research.ResearchError('HTTP 404'), page(),
                             page('https://dental.co.uk/contact', '<title>Contact</title><a href="mailto:office@dental.co.uk">Email</a>')]
        report = research.analyze('dental.co.uk')
        self.assertEqual(report['source'], 'public_website')
        self.assertIn('Healthcare', report['industry_signals'])
        self.assertIn('WordPress', report['technologies'])
        self.assertEqual(report['public_emails'][0]['email'], 'office@dental.co.uk')
        self.assertEqual(report['public_emails'][0]['source_url'], 'https://dental.co.uk/contact')
        self.assertEqual(report['traffic']['status'], 'unavailable')
        self.assertEqual(report['seo']['images_missing_alt'], 1)
        self.assertEqual(len(report['sources']), 2)

    @patch('leads.company_research.fetch_page')
    def test_respects_robots_exclusion(self, fetch):
        fetch.return_value = page(html='User-agent: *\nDisallow: /')
        with self.assertRaisesRegex(research.ResearchError, 'disallows'):
            research.analyze('https://dental.co.uk/')
        self.assertEqual(fetch.call_count, 1)

    @patch('leads.company_research.fetch_page')
    def test_competitors_are_sourced_candidates_not_fabricated(self, fetch):
        fetch.return_value = page('https://html.duckduckgo.com/html/', '<div class="result"><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fother.co.uk">Other Dental</a><div class="result__snippet">A dental clinic</div></div>')
        report = research.competitors('dental.co.uk', 'dental clinics Leeds')
        self.assertEqual(report['results'][0]['url'], 'https://other.co.uk/')
        self.assertEqual(report['results'][0]['status'], 'search_candidate')
        fetch.return_value = page(html='<html>Challenge page</html>')
        self.assertEqual(research.competitors('dental.co.uk', 'dental clinics')['results'], [])
