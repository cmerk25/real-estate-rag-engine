import asyncio
import random
from abc import ABC, abstractmethod
from playwright.async_api import async_playwright, Page, BrowserContext
from fake_useragent import UserAgent
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BaseScraper(ABC):
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.ua = UserAgent()
        self.browser = None
        self.context = None
        self.page = None

    async def start_browser(self):
        """Initialize the browser instance"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        
        # Configure context with anti-detection headers
        self.context = await self.browser.new_context(
            user_agent=self.ua.random,
            viewport={'width': 1920, 'height': 1080},
            locale='en-US'
        )
        
        # Add init scripts to mask automation
        await self.context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        self.page = await self.context.new_page()
        logger.info("Browser started")

    async def close_browser(self):
        """Close browser resources"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        logger.info("Browser closed")

    async def safe_goto(self, url: str):
        """Navigate to URL with error handling and delays"""
        try:
            delay = random.uniform(2, 5)
            logger.info(f"Navigating to {url} (Waiting {delay:.2f}s)...")
            await asyncio.sleep(delay)
            
            await self.page.goto(url, timeout=60000, wait_until='domcontentloaded')
            return True
        except Exception as e:
            logger.error(f"Failed to load {url}: {e}")
            return False

    @abstractmethod
    async def parse(self, url: str):
        """Abstract method to implement site-specific parsing logic"""
        pass

    async def run(self, urls: list):
        """Main execution method"""
        await self.start_browser()
        try:
            for url in urls:
                logger.info(f"Processing: {url}")
                data = await self.parse(url)
                if data:
                    logger.info(f"Successfully scraped: {data.get('title', 'Unknown')}")
                    await self.save_data(data)
                else:
                    logger.warning(f"No data extracted for {url}")
        finally:
            await self.close_browser()

    async def save_data(self, data: dict):
        """Save extracted data to database"""
        # Logic to save to DB will be injected or imported here
        # For now, just print
        print(f"DTO SAVE: {data}")
