"""First-party public website research. No Similarweb, Apollo or search API required."""
import ipaddress
import re
import socket
import time
from xml.etree import ElementTree
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import urllib3
from bs4 import BeautifulSoup
from django.utils import timezone

from .services import EmailVerifier

USER_AGENT = 'LeadGenResearch/1.0'
MAX_BYTES = 600_000


class ResearchError(Exception):
    """Readable public-site research failure."""


def public_url(value):
    value = str(value or '').strip()
    if '://' not in value:
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or '').encode('idna').decode('ascii').lower()
        if (parsed.scheme not in ('http', 'https') or parsed.username or parsed.password
                or parsed.port not in (None, 80, 443) or '.' not in host
                or not re.fullmatch(r'[a-z0-9.-]+', host)):
            raise ValueError()
        if host == 'linkedin.com' or host.endswith('.linkedin.com'):
            raise ResearchError('Enter the company website, rather than a LinkedIn profile.')
        return urlunsplit((parsed.scheme, host + (f':{parsed.port}' if parsed.port else ''), parsed.path or '/', parsed.query, ''))
    except (ValueError, UnicodeError) as exc:
        raise ResearchError('Enter a public HTTP or HTTPS company website.') from exc


def resolve_public(host, port):
    try:
        addresses = list(dict.fromkeys(item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)))
        if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
            raise ResearchError('Private, local and reserved network addresses cannot be researched.')
        return addresses[0]
    except socket.gaierror as exc:
        raise ResearchError('The website domain could not be resolved.') from exc


def fetch_page(url, timeout=6, redirects=2):
    """Pin the connection to the validated IP, retaining TLS hostname verification."""
    url = public_url(url)
    started = time.monotonic()
    for _ in range(redirects + 1):
        parsed = urlsplit(url)
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
        address = resolve_public(parsed.hostname, port)
        pool_class = urllib3.HTTPSConnectionPool if parsed.scheme == 'https' else urllib3.HTTPConnectionPool
        options = {'server_hostname': parsed.hostname, 'assert_hostname': parsed.hostname} if parsed.scheme == 'https' else {}
        pool = pool_class(address, port=port, timeout=urllib3.Timeout(total=timeout, connect=timeout, read=timeout), retries=False, **options)
        response = None
        try:
            target = urlunsplit(('', '', parsed.path or '/', parsed.query, ''))
            response = pool.urlopen('GET', target, headers={'Host': parsed.netloc, 'User-Agent': USER_AGENT,
                                    'Accept': 'text/html,text/plain;q=0.9', 'Accept-Encoding': 'identity'},
                                    redirect=False, preload_content=False)
            if response.status in (301, 302, 303, 307, 308):
                location = response.headers.get('location')
                if not location:
                    raise ResearchError('Website returned an invalid redirect.')
                url = public_url(urljoin(url, location))
                continue
            if response.status != 200:
                raise ResearchError(f'Website returned HTTP {response.status}; it may restrict automated access.')
            content_type = response.headers.get('content-type', '').lower()
            if not any(kind in content_type for kind in ('text/html', 'application/xhtml+xml', 'text/plain', 'text/xml', 'application/rss+xml', 'application/xml')):
                raise ResearchError('The URL did not return a readable web page.')
            raw = response.read(MAX_BYTES + 1, decode_content=True)
            if len(raw) > MAX_BYTES:
                raise ResearchError('Page exceeds the research size limit. Try a smaller company page.')
            return {'url': url, 'html': raw.decode('utf-8', errors='replace'),
                    'headers': dict(response.headers), 'bytes': len(raw),
                    'fetch_ms': round((time.monotonic() - started) * 1000)}
        except (urllib3.exceptions.HTTPError, OSError) as exc:
            raise ResearchError('Website could not be read securely. Check the URL or retry later.') from exc
        finally:
            if response is not None:
                response.close()
            pool.close()
    raise ResearchError('Website redirected too many times.')


def page_facts(page):
    soup = BeautifulSoup(page['html'], 'html.parser')
    title = soup.title.get_text(' ', strip=True)[:250] if soup.title else ''
    meta = soup.find('meta', attrs={'name': re.compile('^description$', re.I)})
    description = str(meta.get('content', ''))[:600] if meta else ''
    headings = [node.get_text(' ', strip=True)[:200] for node in soup.select('h1,h2,h3')][:20]
    links = [{'url': urljoin(page['url'], node.get('href', '')), 'label': node.get_text(' ', strip=True)[:100]}
             for node in soup.select('a[href]')][:500]
    mailto = [node.get('href', '')[7:].split('?')[0] for node in soup.select('a[href^="mailto:"]')]
    for node in soup.select('script,style,noscript,svg'):
        node.decompose()
    text = soup.get_text(' ', strip=True)
    emails = sorted({email.lower() for email in mailto + re.findall(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,63}', text)
                     if EmailVerifier.is_valid_syntax(email)})[:20]
    return {'url': page['url'], 'title': title, 'description': description, 'headings': headings,
            'text_excerpt': text[:2200], 'emails': emails, 'links': links,
            'h1_count': len(soup.select('h1')), 'images': len(soup.select('img')),
            'images_missing_alt': len(soup.select('img:not([alt]),img[alt=""]')),
            'canonical': bool(soup.select('link[rel="canonical"]'))}


def analyze(website):
    website = public_url(website)
    deadline = time.monotonic() + 24
    warnings = []
    robots = RobotFileParser()
    robots_available = False
    try:
        robot_page = fetch_page(urljoin(website, '/robots.txt'), timeout=4, redirects=1)
        robots.parse(robot_page['html'].splitlines())
        robots_available = True
        if not robots.can_fetch(USER_AGENT, website):
            raise ResearchError('This website disallows automated research in robots.txt.')
    except ResearchError as exc:
        if 'disallows' in str(exc):
            raise
        warnings.append('robots.txt was unavailable; only public pages were requested.')
    homepage = fetch_page(website)
    root = page_facts(homepage)
    pages = [root]
    origin = urlsplit(homepage['url']).hostname
    seen = {homepage['url']}
    for link in root['links']:
        if len(pages) >= 3 or time.monotonic() >= deadline:
            break
        url = link['url']
        if (url in seen or urlsplit(url).hostname != origin
                or not re.search(r'contact|about|services', urlsplit(url).path, re.I)):
            continue
        seen.add(url)
        if robots_available and not robots.can_fetch(USER_AGENT, url):
            continue
        try:
            pages.append(page_facts(fetch_page(url, timeout=4, redirects=1)))
        except ResearchError:
            warnings.append(f'An additional company page could not be read: {url}')
    html = homepage['html'].lower()
    technologies = [name for name, marker in [('WordPress', 'wp-content/'), ('Shopify', 'cdn.shopify.com'),
                    ('Wix', 'wixstatic.com'), ('Squarespace', 'squarespace.com'), ('Next.js', '/_next/'),
                    ('Google Analytics', 'googletagmanager.com'), ('HubSpot', 'hs-scripts.com')]
                    if marker in html]
    text = ' '.join([root['title'], root['description']] + root['headings']).lower()
    industries = [name for name, words in [('Software', ('software', 'saas', 'developer')),
                  ('Healthcare', ('dental', 'clinic', 'healthcare')), ('Retail', ('shop', 'store', 'ecommerce')),
                  ('Professional services', ('consulting', 'agency', 'legal', 'accounting')),
                  ('Construction and trades', ('plumbing', 'construction', 'electrician'))]
                  if any(re.search(r'\b' + word + r'\b', text) for word in words)]
    headers = {key.lower(): value for key, value in homepage['headers'].items()}
    social = sorted({item['url'] for item in root['links'] if urlsplit(item['url']).hostname in
                     ('linkedin.com', 'www.linkedin.com', 'facebook.com', 'www.facebook.com',
                      'instagram.com', 'www.instagram.com', 'x.com', 'www.youtube.com')})[:10]
    return {'source': 'public_website', 'website': homepage['url'], 'domain': origin,
            'retrieved_at': timezone.now().isoformat(), 'title': root['title'], 'description': root['description'],
            'industry_signals': industries, 'service_signals': root['headings'], 'technologies': technologies,
            'public_emails': [{'email': email, 'source_url': page['url'], 'verification': 'published_only'}
                              for page in pages for email in page['emails']], 'social_links': social,
            'seo': {key: root[key] for key in ('h1_count', 'images', 'images_missing_alt', 'canonical')},
            'security': {'https': homepage['url'].startswith('https://'),
                         'hsts': 'strict-transport-security' in headers,
                         'content_security_policy': 'content-security-policy' in headers},
            'fetch': {'duration_ms': homepage['fetch_ms'], 'bytes': homepage['bytes'],
                      'note': 'One server fetch; not visitor analytics or a browser speed score.'},
            'traffic': {'status': 'unavailable', 'note': 'Public pages do not disclose reliable visitor counts, traffic sources or audience demographics.'},
            'sources': [{key: page[key] for key in ('url', 'title', 'description', 'headings', 'text_excerpt')} for page in pages],
            'competitors': [], 'warnings': warnings}


def competitors(website, query):
    """Public search results are candidates, never claimed as verified competitors."""
    domain = urlsplit(public_url(website)).hostname
    query = query.strip()[:200]
    if not query:
        raise ResearchError('Enter a product category or service to search for competitors.')
    search_url = 'https://www.bing.com/search?' + urlencode({'q': f'{query} -site:{domain}', 'format': 'rss'})
    try:
        page = fetch_page(search_url, timeout=6, redirects=1)
    except ResearchError:
        search_url = 'https://html.duckduckgo.com/html/?' + urlencode({'q': f'{query} -site:{domain}'})
        page = fetch_page(search_url, timeout=6, redirects=1)
    try:
        rss = ElementTree.fromstring(page['html'])
        is_rss = rss.tag == 'rss'
        items = [{'title': item.findtext('title', ''), 'url': item.findtext('link', ''),
                  'snippet': item.findtext('description', '')} for item in rss.findall('./channel/item')]
    except ElementTree.ParseError:
        items = []
        is_rss = False
    soup = BeautifulSoup('' if is_rss else page['html'], 'html.parser')
    for item in soup.select('.result'):
        anchor = item.select_one('.result__a')
        if anchor is None:
            continue
        url = urljoin(page['url'], anchor.get('href', ''))
        url = parse_qs(urlsplit(url).query).get('uddg', [url])[0]
        snippet = item.select_one('.result__snippet')
        items.append({'title': anchor.get_text(' ', strip=True), 'url': url,
                      'snippet': snippet.get_text(' ', strip=True) if snippet else ''})
    results, seen = [], set()
    for item in items:
        try:
            url = public_url(item['url'])
        except ResearchError:
            continue
        host = urlsplit(url).hostname
        if host in seen or host == domain or host.endswith('.duckduckgo.com') or host in ('www.bing.com', 'bing.com'):
            continue
        seen.add(host)
        results.append({'title': item['title'][:250], 'url': url,
                        'snippet': BeautifulSoup(item['snippet'], 'html.parser').get_text(' ', strip=True)[:500],
                        'status': 'search_candidate'})
        if len(results) == 5:
            break
    return {'query': query, 'source_url': search_url, 'results': results,
            'note': 'Search candidates need your review.' if results else 'Public search returned no readable results. It may be rate limited; try again later.'}
