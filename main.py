#!/usr/bin/env python3
"""
Facebook Marketplace Scraper - CLI Interface

A command-line tool for scraping Facebook Marketplace listings.
Supports search by location, category, price range, and keywords.
"""

import argparse
import logging
import os
import sys
from datetime import datetime

from config import ScraperConfig
from scraper import FacebookMarketplaceScraper
from storage import ListingStorage

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('scraper.log'),
    ]
)

logger = logging.getLogger(__name__)


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Scrape Facebook Marketplace listings",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic search
  python main.py --location "new-york" --query "bicycle"

  # Search with price range
  python main.py --location "los-angeles" --query "laptop" --min-price 100 --max-price 500

  # Search specific category
  python main.py --location "chicago" --category "vehicles"

  # Use config file
  python main.py --config config.json

  # Scrape specific URLs
  python main.py --urls "https://facebook.com/marketplace/item/123" "https://facebook.com/marketplace/item/456"

  # Output to CSV
  python main.py --location "seattle" --query "furniture" --format csv
        """
    )

    # Search parameters
    search_group = parser.add_argument_group('Search Parameters')
    search_group.add_argument(
        '--location', '-l',
        default='new-york',
        help='Location/city for marketplace search (default: new-york)'
    )
    search_group.add_argument(
        '--query', '-q',
        default='',
        help='Search keywords'
    )
    search_group.add_argument(
        '--category', '-c',
        default='',
        help='Category filter (e.g., vehicles, electronics, furniture)'
    )
    search_group.add_argument(
        '--min-price',
        type=int,
        default=None,
        help='Minimum price filter'
    )
    search_group.add_argument(
        '--max-price',
        type=int,
        default=None,
        help='Maximum price filter'
    )

    # Scraping parameters
    scrape_group = parser.add_argument_group('Scraping Parameters')
    scrape_group.add_argument(
        '--pages', '-p',
        type=int,
        default=5,
        help='Maximum number of pages to scrape (default: 5)'
    )
    scrape_group.add_argument(
        '--delay-min',
        type=float,
        default=2.0,
        help='Minimum delay between requests in seconds (default: 2.0)'
    )
    scrape_group.add_argument(
        '--delay-max',
        type=float,
        default=5.0,
        help='Maximum delay between requests in seconds (default: 5.0)'
    )
    scrape_group.add_argument(
        '--timeout',
        type=int,
        default=30,
        help='Page load timeout in seconds (default: 30)'
    )
    scrape_group.add_argument(
        '--details',
        action='store_true',
        help='Fetch detailed info for each listing (slower)'
    )

    # Output parameters
    output_group = parser.add_argument_group('Output Parameters')
    output_group.add_argument(
        '--format', '-f',
        choices=['json', 'csv'],
        default='json',
        help='Output format (default: json)'
    )
    output_group.add_argument(
        '--output', '-o',
        default='listings',
        help='Output filename without extension (default: listings)'
    )
    output_group.add_argument(
        '--output-dir',
        default='output',
        help='Output directory (default: output)'
    )

    # Browser parameters
    browser_group = parser.add_argument_group('Browser Parameters')
    browser_group.add_argument(
        '--no-headless',
        action='store_true',
        help='Show browser window (disable headless mode)'
    )
    browser_group.add_argument(
        '--user-agent',
        default=None,
        help='Custom user agent string'
    )

    # Filter parameters
    filter_group = parser.add_argument_group('Filter Parameters')
    filter_group.add_argument(
        '--condition',
        nargs='+',
        default=[],
        help='Filter by condition (e.g., new "like new" used)'
    )
    filter_group.add_argument(
        '--exclude',
        nargs='+',
        default=[],
        help='Exclude listings containing these keywords'
    )

    # Other parameters
    other_group = parser.add_argument_group('Other Parameters')
    other_group.add_argument(
        '--config',
        default=None,
        help='Path to JSON config file'
    )
    other_group.add_argument(
        '--urls',
        nargs='+',
        default=[],
        help='Specific marketplace URLs to scrape'
    )
    other_group.add_argument(
        '--no-dedup',
        action='store_true',
        help='Disable deduplication'
    )
    other_group.add_argument(
        '--clear-history',
        action='store_true',
        help='Clear deduplication history before scraping'
    )
    other_group.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose/debug logging'
    )
    other_group.add_argument(
        '--stats',
        action='store_true',
        help='Show statistics about stored listings and exit'
    )

    return parser.parse_args()


def create_config_from_args(args: argparse.Namespace) -> ScraperConfig:
    """Create ScraperConfig from command-line arguments."""
    # Load from config file if specified
    if args.config and os.path.exists(args.config):
        config = ScraperConfig.from_file(args.config)
        logger.info(f"Loaded configuration from {args.config}")
    else:
        config = ScraperConfig()

    # Override with command-line arguments
    if args.location:
        config.location = args.location
    if args.query:
        config.search_query = args.query
    if args.category:
        config.category = args.category
    if args.min_price is not None:
        config.min_price = args.min_price
    if args.max_price is not None:
        config.max_price = args.max_price
    if args.pages:
        config.max_pages = args.pages
    if args.delay_min:
        config.delay_min = args.delay_min
    if args.delay_max:
        config.delay_max = args.delay_max
    if args.timeout:
        config.timeout = args.timeout
    if args.format:
        config.output_format = args.format
    if args.output:
        config.output_file = args.output
    if args.output_dir:
        config.output_dir = args.output_dir
    if args.no_headless:
        config.headless = False
    if args.user_agent:
        config.user_agent = args.user_agent
    if args.condition:
        config.condition_filter = args.condition
    if args.exclude:
        config.exclude_keywords = args.exclude
    if args.no_dedup:
        config.deduplicate = False
    if args.urls:
        config.urls = args.urls

    return config


def main():
    """Main entry point for the scraper."""
    args = parse_arguments()

    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    logger.info("=" * 60)
    logger.info("Facebook Marketplace Scraper")
    logger.info("=" * 60)

    # Create configuration
    config = create_config_from_args(args)

    # Initialize storage
    storage = ListingStorage(
        output_dir=config.output_dir,
        output_file=config.output_file,
        output_format=config.output_format,
        dedup_file=config.dedup_file,
    )

    # Handle stats request
    if args.stats:
        stats = storage.get_stats()
        print("\nStorage Statistics:")
        print(f"  Total listings: {stats['total_listings']}")
        print(f"  Unique listings tracked: {stats['unique_listings']}")
        print(f"  File size: {stats['file_size']} bytes")
        if stats.get('output_path'):
            print(f"  Output path: {stats['output_path']}")
        return

    # Clear dedup history if requested
    if args.clear_history:
        storage.clear_dedup_history()
        logger.info("Deduplication history cleared")

    # Log configuration
    logger.info(f"Location: {config.location}")
    logger.info(f"Search query: {config.search_query or '(none)'}")
    logger.info(f"Category: {config.category or '(all)'}")
    if config.min_price or config.max_price:
        logger.info(f"Price range: ${config.min_price or 0} - ${config.max_price or 'unlimited'}")
    logger.info(f"Max pages: {config.max_pages}")
    logger.info(f"Output: {config.output_format.upper()} -> {config.output_dir}/{config.output_file}")
    logger.info(f"Headless: {config.headless}")
    logger.info(f"Deduplication: {config.deduplicate}")

    # Initialize and run scraper
    scraper = FacebookMarketplaceScraper(config)

    try:
        # Collect all listings
        listings = []
        for listing in scraper.scrape(get_details=args.details):
            listings.append(listing)
            logger.debug(f"Scraped: {listing.title[:50]}... - {listing.price}")

        if not listings:
            logger.warning("No listings found!")
            return

        logger.info(f"Total listings scraped: {len(listings)}")

        # Save listings
        saved, skipped = storage.save_listings(
            listings,
            deduplicate=config.deduplicate,
            condition_filter=config.condition_filter,
            exclude_keywords=config.exclude_keywords,
        )

        logger.info(f"Saved: {saved}, Skipped (duplicates/filtered): {skipped}")

        # Print summary
        print("\n" + "=" * 60)
        print("SCRAPING COMPLETE")
        print("=" * 60)
        print(f"Total scraped: {len(listings)}")
        print(f"Saved: {saved}")
        print(f"Skipped: {skipped}")
        print(f"Output file: {storage._get_output_path()}")
        print("=" * 60)

    except KeyboardInterrupt:
        logger.info("\nScraping interrupted by user")
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        raise
    finally:
        scraper.close()


def create_sample_config():
    """Create a sample configuration file."""
    config = ScraperConfig(
        location="new-york",
        search_query="laptop",
        category="electronics",
        min_price=100,
        max_price=1000,
        max_pages=3,
        output_format="json",
        output_file="laptop_listings",
    )
    config.save("sample_config.json")
    print("Sample configuration saved to sample_config.json")


if __name__ == "__main__":
    # Create sample config if requested
    if len(sys.argv) > 1 and sys.argv[1] == "--create-sample-config":
        create_sample_config()
    else:
        main()
