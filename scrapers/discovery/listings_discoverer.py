"""
Listings Discoverer - Find new property URLs from listing pages
================================================================
Each source has different listing page structures. This module handles
discovering new URLs from each source's search/listing pages.
"""
import asyncio
import logging
from typing import List, Set
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)


class ListingsDiscoverer:
    """Base class for discovering new property listings."""

    def __init__(self, existing_urls: Set[str]):
        self.existing_urls = existing_urls
        self.new_urls = []

    def is_new(self, url: str) -> bool:
        """Check if URL is new (not in existing set)."""
        return url not in self.existing_urls


class PlusvalDiscoverer(ListingsDiscoverer):
    """Discover new properties from Plusval listing pages."""

    BASE_URL = "https://www.plusval.do"
    LISTING_URLS = [
        "/en-venta/apartamento",
        "/en-venta/casa",
        "/en-venta/villa",
        "/en-alquiler/apartamento",
        "/en-alquiler/casa",
    ]

    async def discover(self) -> List[str]:
        """Discover new property URLs from Plusval."""
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for listing_url in self.LISTING_URLS:
                try:
                    full_url = urljoin(self.BASE_URL, listing_url)
                    logger.info(f"[Plusval] Scanning: {full_url}")

                    # Plusval usually has pagination
                    for page in range(1, 6):  # Scan first 5 pages
                        url = f"{full_url}?page={page}"
                        resp = await client.get(url)

                        if resp.status_code != 200:
                            break

                        soup = BeautifulSoup(resp.text, 'html.parser')

                        # Extract property links
                        # Adjust selectors based on actual Plusval HTML structure
                        property_links = soup.select('a[href*="/propiedad/"]')

                        for link in property_links:
                            prop_url = urljoin(self.BASE_URL, link.get('href'))
                            if self.is_new(prop_url):
                                self.new_urls.append(prop_url)
                                logger.info(f"[Plusval] ✓ New: {prop_url}")

                        # Stop if no more properties on page
                        if not property_links:
                            break

                        await asyncio.sleep(1)  # Rate limiting

                except Exception as e:
                    logger.error(f"[Plusval] Error scanning {listing_url}: {e}")

        logger.info(f"[Plusval] Found {len(self.new_urls)} new properties")
        return self.new_urls


class TuCasaRDDiscoverer(ListingsDiscoverer):
    """Discover new properties from TuCasaRD (requires Playwright for dynamic content)."""

    BASE_URL = "https://www.tucasard.com"
    LISTING_URLS = [
        "/propiedades-en-venta",
        "/propiedades-en-alquiler",
    ]

    async def discover(self) -> List[str]:
        """Discover new property URLs from TuCasaRD."""
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()

            for listing_url in self.LISTING_URLS:
                try:
                    full_url = urljoin(self.BASE_URL, listing_url)
                    logger.info(f"[TuCasaRD] Scanning: {full_url}")

                    await page.goto(full_url, wait_until='networkidle')

                    # Scroll to load lazy-loaded content
                    for _ in range(5):
                        await page.evaluate('window.scrollBy(0, window.innerHeight)')
                        await asyncio.sleep(0.5)

                    # Extract property links
                    # Adjust selector based on actual TuCasaRD HTML
                    links = await page.query_selector_all('a[href*="/propiedad/"]')

                    for link in links:
                        href = await link.get_attribute('href')
                        if href:
                            prop_url = urljoin(self.BASE_URL, href)
                            if self.is_new(prop_url):
                                self.new_urls.append(prop_url)
                                logger.info(f"[TuCasaRD] ✓ New: {prop_url}")

                except Exception as e:
                    logger.error(f"[TuCasaRD] Error scanning {listing_url}: {e}")

            await browser.close()

        logger.info(f"[TuCasaRD] Found {len(self.new_urls)} new properties")
        return self.new_urls


class GrupalDiscoverer(ListingsDiscoverer):
    """Discover new properties from InmobiliariaGrupal."""

    BASE_URL = "https://www.inmobiliariagrupal.com"
    LISTING_URLS = [
        "/propiedades/venta",
        "/propiedades/alquiler",
    ]

    async def discover(self) -> List[str]:
        """Discover new property URLs from Grupal."""
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for listing_url in self.LISTING_URLS:
                try:
                    full_url = urljoin(self.BASE_URL, listing_url)
                    logger.info(f"[Grupal] Scanning: {full_url}")

                    # Scan first few pages
                    for page in range(1, 6):
                        url = f"{full_url}?page={page}"
                        resp = await client.get(url)

                        if resp.status_code != 200:
                            break

                        soup = BeautifulSoup(resp.text, 'html.parser')

                        # Extract property links
                        property_links = soup.select('a[href*="/propiedad/"]')

                        for link in property_links:
                            prop_url = urljoin(self.BASE_URL, link.get('href'))
                            if self.is_new(prop_url):
                                self.new_urls.append(prop_url)
                                logger.info(f"[Grupal] ✓ New: {prop_url}")

                        if not property_links:
                            break

                        await asyncio.sleep(1)

                except Exception as e:
                    logger.error(f"[Grupal] Error scanning {listing_url}: {e}")

        logger.info(f"[Grupal] Found {len(self.new_urls)} new properties")
        return self.new_urls


class SuperCasasDiscoverer(ListingsDiscoverer):
    """Discover new properties from SuperCasas."""

    BASE_URL = "https://www.supercasas.com"
    LISTING_URLS = [
        "/venta/apartamento/republica-dominicana",
        "/venta/casa/republica-dominicana",
        "/alquiler/apartamento/republica-dominicana",
        "/alquiler/casa/republica-dominicana",
    ]

    async def discover(self) -> List[str]:
        """Discover new property URLs from SuperCasas."""
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for listing_url in self.LISTING_URLS:
                try:
                    full_url = urljoin(self.BASE_URL, listing_url)
                    logger.info(f"[SuperCasas] Scanning: {full_url}")

                    for page in range(1, 6):
                        url = f"{full_url}?page={page}"
                        resp = await client.get(url)

                        if resp.status_code != 200:
                            break

                        soup = BeautifulSoup(resp.text, 'html.parser')

                        # Extract property links
                        property_links = soup.select('a.property-link, a[href*="/inmueble/"]')

                        for link in property_links:
                            prop_url = urljoin(self.BASE_URL, link.get('href'))
                            if self.is_new(prop_url):
                                self.new_urls.append(prop_url)
                                logger.info(f"[SuperCasas] ✓ New: {prop_url}")

                        if not property_links:
                            break

                        await asyncio.sleep(1)

                except Exception as e:
                    logger.error(f"[SuperCasas] Error scanning {listing_url}: {e}")

        logger.info(f"[SuperCasas] Found {len(self.new_urls)} new properties")
        return self.new_urls


class RemaxRDDiscoverer(ListingsDiscoverer):
    """Discover new properties from RemaxRD."""

    BASE_URL = "https://www.remax.com.do"
    LISTING_URLS = [
        "/venta",
        "/alquiler",
    ]

    async def discover(self) -> List[str]:
        """Discover new property URLs from RemaxRD."""
        # RemaxRD often uses dynamic loading, may need Playwright
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for listing_url in self.LISTING_URLS:
                try:
                    full_url = urljoin(self.BASE_URL, listing_url)
                    logger.info(f"[RemaxRD] Scanning: {full_url}")

                    for page in range(1, 6):
                        url = f"{full_url}?page={page}"
                        resp = await client.get(url)

                        if resp.status_code != 200:
                            break

                        soup = BeautifulSoup(resp.text, 'html.parser')

                        # Extract property links
                        property_links = soup.select('a[href*="/propiedad/"], a[href*="/property/"]')

                        for link in property_links:
                            prop_url = urljoin(self.BASE_URL, link.get('href'))
                            if self.is_new(prop_url):
                                self.new_urls.append(prop_url)
                                logger.info(f"[RemaxRD] ✓ New: {prop_url}")

                        if not property_links:
                            break

                        await asyncio.sleep(1)

                except Exception as e:
                    logger.error(f"[RemaxRD] Error scanning {listing_url}: {e}")

        logger.info(f"[RemaxRD] Found {len(self.new_urls)} new properties")
        return self.new_urls
