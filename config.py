"""
Configuration handling for Facebook Marketplace Scraper.
Supports both config files and command-line arguments.
"""

import json
import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ScraperConfig:
    """Configuration for the Facebook Marketplace scraper."""

    # Search parameters
    location: str = "new-york"  # City or location slug
    search_query: str = ""  # Keywords to search for
    category: str = ""  # Category filter (e.g., "vehicles", "electronics")
    min_price: Optional[int] = None  # Minimum price filter
    max_price: Optional[int] = None  # Maximum price filter

    # Scraping parameters
    max_pages: int = 5  # Maximum number of pages to scrape
    delay_min: float = 2.0  # Minimum delay between requests (seconds)
    delay_max: float = 5.0  # Maximum delay between requests (seconds)
    timeout: int = 30  # Page load timeout (seconds)

    # Output parameters
    output_format: str = "json"  # Output format: "json" or "csv"
    output_file: str = "listings"  # Output filename (without extension)
    output_dir: str = "output"  # Output directory

    # Browser parameters
    headless: bool = True  # Run browser in headless mode
    user_agent: Optional[str] = None  # Custom user agent

    # Filter parameters (post-scrape filtering)
    condition_filter: list = field(default_factory=list)  # e.g., ["new", "like_new"]
    exclude_keywords: list = field(default_factory=list)  # Keywords to exclude

    # Deduplication
    deduplicate: bool = True  # Remove duplicate listings
    dedup_file: str = "seen_listings.json"  # File to track seen listings

    # Specific URLs to scrape
    urls: list = field(default_factory=list)  # List of specific marketplace URLs

    @classmethod
    def from_file(cls, filepath: str) -> "ScraperConfig":
        """Load configuration from a JSON file."""
        with open(filepath, 'r') as f:
            data = json.load(f)
        return cls(**data)

    @classmethod
    def from_dict(cls, data: dict) -> "ScraperConfig":
        """Create configuration from a dictionary."""
        return cls(**{k: v for k, v in data.items() if hasattr(cls, k) or k in cls.__dataclass_fields__})

    def to_dict(self) -> dict:
        """Convert configuration to dictionary."""
        return {
            "location": self.location,
            "search_query": self.search_query,
            "category": self.category,
            "min_price": self.min_price,
            "max_price": self.max_price,
            "max_pages": self.max_pages,
            "delay_min": self.delay_min,
            "delay_max": self.delay_max,
            "timeout": self.timeout,
            "output_format": self.output_format,
            "output_file": self.output_file,
            "output_dir": self.output_dir,
            "headless": self.headless,
            "user_agent": self.user_agent,
            "condition_filter": self.condition_filter,
            "exclude_keywords": self.exclude_keywords,
            "deduplicate": self.deduplicate,
            "dedup_file": self.dedup_file,
            "urls": self.urls,
        }

    def save(self, filepath: str) -> None:
        """Save configuration to a JSON file."""
        with open(filepath, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)


def get_default_config_path() -> str:
    """Get the default configuration file path."""
    return os.path.join(os.path.dirname(__file__), "config.json")
