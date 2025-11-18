"""
Facebook Marketplace Scraper using Selenium.
Handles dynamic content loading, pagination, and data extraction.
"""

import logging
import random
import re
import time
from typing import Generator, Optional
from urllib.parse import urljoin, urlparse, parse_qs, urlencode

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
    WebDriverException,
)
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

from config import ScraperConfig
from models import Listing

logger = logging.getLogger(__name__)


class FacebookMarketplaceScraper:
    """
    Scraper for Facebook Marketplace listings.

    Uses Selenium to handle JavaScript-rendered content and
    implements rate limiting to avoid detection.
    """

    BASE_URL = "https://www.facebook.com/marketplace"

    def __init__(self, config: ScraperConfig):
        """
        Initialize the scraper with the given configuration.

        Args:
            config: ScraperConfig object with scraping parameters
        """
        self.config = config
        self.driver = None
        self.listings_scraped = 0

    def _setup_driver(self) -> webdriver.Chrome:
        """
        Set up and configure the Chrome WebDriver.

        Returns:
            Configured Chrome WebDriver instance
        """
        options = Options()

        if self.config.headless:
            options.add_argument("--headless=new")

        # Anti-detection measures
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")

        # Set user agent
        if self.config.user_agent:
            options.add_argument(f"--user-agent={self.config.user_agent}")
        else:
            # Default user agent to appear as a regular browser
            default_ua = (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
            options.add_argument(f"--user-agent={default_ua}")

        # Disable automation flags
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        # Initialize driver with webdriver-manager
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)

        # Additional anti-detection
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {
                "source": """
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    })
                """
            },
        )

        driver.set_page_load_timeout(self.config.timeout)

        return driver

    def _random_delay(self) -> None:
        """Apply a random delay between requests to avoid detection."""
        delay = random.uniform(self.config.delay_min, self.config.delay_max)
        logger.debug(f"Waiting {delay:.2f} seconds...")
        time.sleep(delay)

    def _build_search_url(self, page: int = 1) -> str:
        """
        Build the search URL with the configured parameters.

        Args:
            page: Page number for pagination

        Returns:
            Complete search URL
        """
        # Build base URL with location
        if self.config.location:
            url = f"{self.BASE_URL}/{self.config.location}"
        else:
            url = self.BASE_URL

        # Add category if specified
        if self.config.category:
            url = f"{url}/{self.config.category}"
        else:
            url = f"{url}/search"

        # Build query parameters
        params = {}

        if self.config.search_query:
            params["query"] = self.config.search_query

        if self.config.min_price is not None:
            params["minPrice"] = str(self.config.min_price)

        if self.config.max_price is not None:
            params["maxPrice"] = str(self.config.max_price)

        # Add parameters to URL
        if params:
            url = f"{url}?{urlencode(params)}"

        return url

    def _scroll_page(self, scroll_pause: float = 1.0, max_scrolls: int = 5) -> None:
        """
        Scroll down the page to load more content.

        Args:
            scroll_pause: Time to wait between scrolls
            max_scrolls: Maximum number of scroll actions
        """
        last_height = self.driver.execute_script("return document.body.scrollHeight")

        for i in range(max_scrolls):
            # Scroll down
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(scroll_pause)

            # Check if we've reached the bottom
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height

        logger.debug(f"Scrolled page {i + 1} times")

    def _extract_listing_id(self, url: str) -> str:
        """
        Extract the listing ID from a Facebook Marketplace URL.

        Args:
            url: Listing URL

        Returns:
            Listing ID string
        """
        # Pattern: /marketplace/item/123456789/
        match = re.search(r'/item/(\d+)', url)
        if match:
            return match.group(1)

        # Fallback: use the full URL as ID
        return url

    def _parse_price(self, price_text: str) -> tuple[str, Optional[float]]:
        """
        Parse price text into display format and numeric value.

        Args:
            price_text: Raw price text from listing

        Returns:
            Tuple of (display_price, numeric_price)
        """
        if not price_text:
            return ("", None)

        # Clean up the price text
        price_text = price_text.strip()

        # Check for free items
        if "free" in price_text.lower():
            return (price_text, 0.0)

        # Extract numeric value
        numeric_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
        if numeric_match:
            try:
                numeric_price = float(numeric_match.group().replace(',', ''))
                return (price_text, numeric_price)
            except ValueError:
                pass

        return (price_text, None)

    def _extract_listings_from_page(self) -> list[dict]:
        """
        Extract listing data from the current page.

        Returns:
            List of dictionaries with raw listing data
        """
        listings = []

        # Wait for listings to load
        try:
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='marketplace_feed_item']"))
            )
        except TimeoutException:
            # Try alternative selectors
            logger.warning("Primary selector not found, trying alternatives...")

        # Get page source and parse with BeautifulSoup for more reliable extraction
        soup = BeautifulSoup(self.driver.page_source, 'html.parser')

        # Find all listing containers - Facebook uses various class patterns
        # These selectors may need adjustment as Facebook updates their site
        listing_containers = soup.find_all('div', {'data-testid': 'marketplace_feed_item'})

        if not listing_containers:
            # Fallback: look for links to marketplace items
            listing_links = soup.find_all('a', href=re.compile(r'/marketplace/item/\d+'))
            logger.info(f"Found {len(listing_links)} listing links using fallback method")

            seen_ids = set()
            for link in listing_links:
                href = link.get('href', '')
                listing_id = self._extract_listing_id(href)

                if listing_id in seen_ids:
                    continue
                seen_ids.add(listing_id)

                # Try to extract data from the link's parent elements
                listing_data = self._extract_from_link(link)
                if listing_data:
                    listings.append(listing_data)
        else:
            logger.info(f"Found {len(listing_containers)} listing containers")
            for container in listing_containers:
                listing_data = self._extract_from_container(container)
                if listing_data:
                    listings.append(listing_data)

        return listings

    def _extract_from_link(self, link_element) -> Optional[dict]:
        """
        Extract listing data from a link element and its parents.

        Args:
            link_element: BeautifulSoup element for the listing link

        Returns:
            Dictionary with listing data or None
        """
        try:
            href = link_element.get('href', '')
            listing_id = self._extract_listing_id(href)
            url = urljoin("https://www.facebook.com", href)

            # Navigate up to find the container with more data
            container = link_element
            for _ in range(10):  # Go up max 10 levels
                parent = container.parent
                if parent is None:
                    break
                container = parent

            # Extract text content
            text_content = container.get_text(separator='\n', strip=True)
            lines = [line.strip() for line in text_content.split('\n') if line.strip()]

            # Try to identify price, title, location from the text
            price = ""
            title = ""
            location = ""

            for line in lines:
                # Price usually starts with $ or contains currency
                if re.match(r'^[\$£€]', line) or 'free' in line.lower():
                    if not price:
                        price = line
                # Location often contains city names or "miles away"
                elif 'miles' in line.lower() or ',' in line:
                    if not location:
                        location = line
                # Title is usually one of the first non-price lines
                elif not title and len(line) > 3 and not line.isdigit():
                    title = line

            # Extract image
            img = link_element.find('img')
            image_url = img.get('src', '') if img else ''

            if not title:
                title = "Unknown Title"

            return {
                'listing_id': listing_id,
                'title': title,
                'price': price,
                'location': location,
                'url': url,
                'image_url': image_url,
            }

        except Exception as e:
            logger.debug(f"Error extracting from link: {e}")
            return None

    def _extract_from_container(self, container) -> Optional[dict]:
        """
        Extract listing data from a container element.

        Args:
            container: BeautifulSoup element for the listing container

        Returns:
            Dictionary with listing data or None
        """
        try:
            # Find the main link
            link = container.find('a', href=re.compile(r'/marketplace/item/\d+'))
            if not link:
                return None

            href = link.get('href', '')
            listing_id = self._extract_listing_id(href)
            url = urljoin("https://www.facebook.com", href)

            # Extract image
            img = container.find('img')
            image_url = img.get('src', '') if img else ''

            # Extract text elements
            spans = container.find_all('span')
            texts = [span.get_text(strip=True) for span in spans if span.get_text(strip=True)]

            # Parse the extracted texts
            price = ""
            title = ""
            location = ""

            for text in texts:
                if re.match(r'^[\$£€][\d,]+', text) or text.lower() == 'free':
                    price = text
                elif 'miles' in text.lower() or (len(text) < 50 and ',' in text):
                    location = text
                elif len(text) > 5 and not price:
                    if not title:
                        title = text

            return {
                'listing_id': listing_id,
                'title': title or "Unknown Title",
                'price': price,
                'location': location,
                'url': url,
                'image_url': image_url,
            }

        except Exception as e:
            logger.debug(f"Error extracting from container: {e}")
            return None

    def _get_listing_details(self, url: str) -> dict:
        """
        Get detailed information from an individual listing page.

        Args:
            url: URL of the listing

        Returns:
            Dictionary with detailed listing data
        """
        details = {}

        try:
            self.driver.get(url)
            self._random_delay()

            # Wait for content to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )

            soup = BeautifulSoup(self.driver.page_source, 'html.parser')

            # Extract description
            # Facebook's description is usually in a specific container
            desc_elements = soup.find_all('span', {'dir': 'auto'})
            for elem in desc_elements:
                text = elem.get_text(strip=True)
                if len(text) > 100:  # Description is usually longer
                    details['description'] = text
                    break

            # Extract condition
            condition_patterns = ['new', 'used', 'like new', 'good', 'fair']
            page_text = soup.get_text().lower()
            for condition in condition_patterns:
                if condition in page_text:
                    details['condition'] = condition.title()
                    break

            # Extract seller info
            seller_links = soup.find_all('a', href=re.compile(r'/profile\.php|/[\w.]+/?$'))
            for link in seller_links:
                href = link.get('href', '')
                if '/marketplace' not in href:
                    details['seller_profile_url'] = urljoin("https://www.facebook.com", href)
                    details['seller_name'] = link.get_text(strip=True)
                    break

            # Extract all images
            images = soup.find_all('img', src=re.compile(r'scontent'))
            details['image_urls'] = list(set(img.get('src', '') for img in images if img.get('src')))

            # Extract posted date
            time_patterns = ['just now', 'hour', 'day', 'week', 'month', 'ago']
            for elem in soup.find_all(['span', 'div']):
                text = elem.get_text(strip=True).lower()
                if any(pattern in text for pattern in time_patterns) and len(text) < 50:
                    details['posted_date'] = elem.get_text(strip=True)
                    break

        except Exception as e:
            logger.warning(f"Error getting listing details from {url}: {e}")

        return details

    def scrape(self, get_details: bool = False) -> Generator[Listing, None, None]:
        """
        Main scraping method. Yields Listing objects.

        Args:
            get_details: Whether to fetch detailed info for each listing

        Yields:
            Listing objects with scraped data
        """
        logger.info("Starting Facebook Marketplace scraper...")

        try:
            self.driver = self._setup_driver()
            logger.info("WebDriver initialized successfully")

            # Determine URLs to scrape
            urls_to_scrape = self.config.urls if self.config.urls else [self._build_search_url()]

            for base_url in urls_to_scrape:
                logger.info(f"Scraping URL: {base_url}")

                for page in range(1, self.config.max_pages + 1):
                    logger.info(f"Processing page {page}/{self.config.max_pages}")

                    try:
                        # Load the page
                        if page == 1:
                            self.driver.get(base_url)
                        else:
                            # Facebook uses infinite scroll, so we scroll to load more
                            pass

                        self._random_delay()

                        # Scroll to load content
                        self._scroll_page(max_scrolls=3 + page)

                        # Extract listings from current page
                        raw_listings = self._extract_listings_from_page()
                        logger.info(f"Found {len(raw_listings)} listings on page {page}")

                        for raw_data in raw_listings:
                            # Get additional details if requested
                            if get_details:
                                details = self._get_listing_details(raw_data['url'])
                                raw_data.update(details)

                            # Parse price
                            price_display, price_numeric = self._parse_price(raw_data.get('price', ''))

                            # Create Listing object
                            listing = Listing(
                                listing_id=raw_data.get('listing_id', ''),
                                title=raw_data.get('title', ''),
                                price=price_display,
                                price_numeric=price_numeric,
                                location=raw_data.get('location', ''),
                                url=raw_data.get('url', ''),
                                description=raw_data.get('description', ''),
                                condition=raw_data.get('condition', ''),
                                seller_name=raw_data.get('seller_name', ''),
                                seller_id=raw_data.get('seller_id', ''),
                                seller_profile_url=raw_data.get('seller_profile_url', ''),
                                posted_date=raw_data.get('posted_date', ''),
                                image_url=raw_data.get('image_url', ''),
                                image_urls=raw_data.get('image_urls', []),
                                category=self.config.category,
                            )

                            self.listings_scraped += 1
                            yield listing

                        # Continue scrolling for more results (Facebook uses infinite scroll)
                        if page < self.config.max_pages:
                            self._scroll_page(max_scrolls=5)

                    except TimeoutException:
                        logger.error(f"Timeout loading page {page}")
                        continue
                    except WebDriverException as e:
                        logger.error(f"WebDriver error on page {page}: {e}")
                        break

        except Exception as e:
            logger.error(f"Scraping error: {e}")
            raise
        finally:
            self.close()

        logger.info(f"Scraping complete. Total listings scraped: {self.listings_scraped}")

    def scrape_url(self, url: str, get_details: bool = True) -> Optional[Listing]:
        """
        Scrape a single listing URL.

        Args:
            url: Direct URL to a marketplace listing
            get_details: Whether to fetch detailed info

        Returns:
            Listing object or None if scraping failed
        """
        try:
            if not self.driver:
                self.driver = self._setup_driver()

            self.driver.get(url)
            self._random_delay()

            soup = BeautifulSoup(self.driver.page_source, 'html.parser')

            listing_id = self._extract_listing_id(url)

            # Extract basic info
            title = ""
            price = ""

            # Try to find title - usually in h1 or specific spans
            title_elem = soup.find('h1') or soup.find('span', {'class': re.compile(r'title', re.I)})
            if title_elem:
                title = title_elem.get_text(strip=True)

            # Get additional details
            details = self._get_listing_details(url) if get_details else {}

            price_display, price_numeric = self._parse_price(price)

            return Listing(
                listing_id=listing_id,
                title=title or "Unknown Title",
                price=price_display,
                price_numeric=price_numeric,
                location=details.get('location', ''),
                url=url,
                description=details.get('description', ''),
                condition=details.get('condition', ''),
                seller_name=details.get('seller_name', ''),
                seller_id=details.get('seller_id', ''),
                seller_profile_url=details.get('seller_profile_url', ''),
                posted_date=details.get('posted_date', ''),
                image_url=details.get('image_url', ''),
                image_urls=details.get('image_urls', []),
            )

        except Exception as e:
            logger.error(f"Error scraping URL {url}: {e}")
            return None

    def close(self) -> None:
        """Close the WebDriver and clean up resources."""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("WebDriver closed successfully")
            except Exception as e:
                logger.warning(f"Error closing WebDriver: {e}")
            finally:
                self.driver = None
