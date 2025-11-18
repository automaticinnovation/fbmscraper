"""
Data models for Facebook Marketplace listings.
"""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional


@dataclass
class Listing:
    """Represents a single Facebook Marketplace listing."""

    # Core fields
    listing_id: str  # Unique identifier for the listing
    title: str  # Listing title
    price: str  # Price as displayed (may include currency symbol)
    price_numeric: Optional[float]  # Numeric price value
    location: str  # Item location
    url: str  # Direct URL to the listing

    # Additional details
    description: str = ""  # Full description
    condition: str = ""  # Item condition (new, used, etc.)
    seller_name: str = ""  # Seller's name
    seller_id: str = ""  # Seller's ID
    seller_profile_url: str = ""  # URL to seller's profile

    # Timestamps
    posted_date: str = ""  # When the item was posted
    scraped_at: str = ""  # When we scraped this listing

    # Media
    image_url: str = ""  # Primary image URL
    image_urls: list = None  # All image URLs

    # Metadata
    category: str = ""  # Item category

    def __post_init__(self):
        """Initialize default values after creation."""
        if self.image_urls is None:
            self.image_urls = []
        if not self.scraped_at:
            self.scraped_at = datetime.now().isoformat()

    def to_dict(self) -> dict:
        """Convert listing to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Listing":
        """Create listing from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def matches_filters(self, condition_filter: list = None, exclude_keywords: list = None) -> bool:
        """Check if listing matches the given filters."""
        # Check condition filter
        if condition_filter:
            if self.condition.lower() not in [c.lower() for c in condition_filter]:
                return False

        # Check exclude keywords
        if exclude_keywords:
            text = f"{self.title} {self.description}".lower()
            for keyword in exclude_keywords:
                if keyword.lower() in text:
                    return False

        return True
