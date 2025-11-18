"""
Storage utilities for saving scraped listings to various formats.
Includes support for CSV, JSON, and deduplication.
"""

import csv
import json
import logging
import os
from datetime import datetime
from typing import Optional

from models import Listing

logger = logging.getLogger(__name__)


class ListingStorage:
    """
    Handles saving and loading of scraped listings.
    Supports CSV and JSON formats with deduplication.
    """

    def __init__(
        self,
        output_dir: str = "output",
        output_file: str = "listings",
        output_format: str = "json",
        dedup_file: str = "seen_listings.json",
    ):
        """
        Initialize the storage handler.

        Args:
            output_dir: Directory to save output files
            output_file: Base filename (without extension)
            output_format: Output format ("json" or "csv")
            dedup_file: Filename for deduplication tracking
        """
        self.output_dir = output_dir
        self.output_file = output_file
        self.output_format = output_format.lower()
        self.dedup_file = dedup_file

        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)

        # Load seen listings for deduplication
        self.seen_listings = self._load_seen_listings()

    def _get_output_path(self) -> str:
        """Get the full path for the output file."""
        extension = "json" if self.output_format == "json" else "csv"
        return os.path.join(self.output_dir, f"{self.output_file}.{extension}")

    def _get_dedup_path(self) -> str:
        """Get the full path for the deduplication file."""
        return os.path.join(self.output_dir, self.dedup_file)

    def _load_seen_listings(self) -> set:
        """Load previously seen listing IDs for deduplication."""
        dedup_path = self._get_dedup_path()
        if os.path.exists(dedup_path):
            try:
                with open(dedup_path, 'r') as f:
                    data = json.load(f)
                    return set(data.get('listing_ids', []))
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Error loading dedup file: {e}")
        return set()

    def _save_seen_listings(self) -> None:
        """Save seen listing IDs for future deduplication."""
        dedup_path = self._get_dedup_path()
        with open(dedup_path, 'w') as f:
            json.dump({
                'listing_ids': list(self.seen_listings),
                'last_updated': datetime.now().isoformat(),
            }, f, indent=2)

    def is_duplicate(self, listing: Listing) -> bool:
        """
        Check if a listing has been seen before.

        Args:
            listing: Listing to check

        Returns:
            True if listing is a duplicate
        """
        return listing.listing_id in self.seen_listings

    def mark_seen(self, listing: Listing) -> None:
        """
        Mark a listing as seen for deduplication.

        Args:
            listing: Listing to mark
        """
        self.seen_listings.add(listing.listing_id)

    def save_listings(
        self,
        listings: list[Listing],
        deduplicate: bool = True,
        condition_filter: list = None,
        exclude_keywords: list = None,
    ) -> tuple[int, int]:
        """
        Save listings to the configured output format.

        Args:
            listings: List of Listing objects to save
            deduplicate: Whether to skip duplicate listings
            condition_filter: List of conditions to include
            exclude_keywords: List of keywords to exclude

        Returns:
            Tuple of (saved_count, skipped_count)
        """
        saved_count = 0
        skipped_count = 0
        filtered_listings = []

        for listing in listings:
            # Check deduplication
            if deduplicate and self.is_duplicate(listing):
                logger.debug(f"Skipping duplicate: {listing.listing_id}")
                skipped_count += 1
                continue

            # Apply filters
            if not listing.matches_filters(condition_filter, exclude_keywords):
                logger.debug(f"Filtered out: {listing.listing_id}")
                skipped_count += 1
                continue

            filtered_listings.append(listing)
            self.mark_seen(listing)
            saved_count += 1

        # Save to file
        if filtered_listings:
            if self.output_format == "json":
                self._save_json(filtered_listings)
            else:
                self._save_csv(filtered_listings)

            logger.info(f"Saved {saved_count} listings to {self._get_output_path()}")

        # Update deduplication file
        self._save_seen_listings()

        return saved_count, skipped_count

    def _save_json(self, listings: list[Listing]) -> None:
        """
        Save listings to JSON format.

        Args:
            listings: List of Listing objects
        """
        output_path = self._get_output_path()

        # Load existing data if file exists
        existing_data = []
        if os.path.exists(output_path):
            try:
                with open(output_path, 'r') as f:
                    existing_data = json.load(f)
            except json.JSONDecodeError:
                logger.warning("Existing JSON file is corrupted, overwriting")

        # Append new listings
        for listing in listings:
            existing_data.append(listing.to_dict())

        # Save combined data
        with open(output_path, 'w') as f:
            json.dump(existing_data, f, indent=2, default=str)

    def _save_csv(self, listings: list[Listing]) -> None:
        """
        Save listings to CSV format.

        Args:
            listings: List of Listing objects
        """
        output_path = self._get_output_path()
        file_exists = os.path.exists(output_path)

        # Define CSV columns
        fieldnames = [
            'listing_id', 'title', 'price', 'price_numeric', 'location',
            'url', 'description', 'condition', 'seller_name', 'seller_id',
            'seller_profile_url', 'posted_date', 'scraped_at', 'image_url',
            'image_urls', 'category'
        ]

        with open(output_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)

            # Write header if file is new
            if not file_exists:
                writer.writeheader()

            for listing in listings:
                row = listing.to_dict()
                # Convert list to string for CSV
                row['image_urls'] = ';'.join(row.get('image_urls', []))
                writer.writerow(row)

    def load_listings(self) -> list[Listing]:
        """
        Load previously saved listings.

        Returns:
            List of Listing objects
        """
        output_path = self._get_output_path()

        if not os.path.exists(output_path):
            return []

        listings = []

        if self.output_format == "json":
            with open(output_path, 'r') as f:
                data = json.load(f)
                for item in data:
                    listings.append(Listing.from_dict(item))
        else:
            with open(output_path, 'r', newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Convert string back to list
                    if row.get('image_urls'):
                        row['image_urls'] = row['image_urls'].split(';')
                    else:
                        row['image_urls'] = []
                    # Convert price_numeric
                    if row.get('price_numeric'):
                        try:
                            row['price_numeric'] = float(row['price_numeric'])
                        except ValueError:
                            row['price_numeric'] = None
                    listings.append(Listing.from_dict(row))

        logger.info(f"Loaded {len(listings)} listings from {output_path}")
        return listings

    def clear_dedup_history(self) -> None:
        """Clear the deduplication history."""
        self.seen_listings = set()
        dedup_path = self._get_dedup_path()
        if os.path.exists(dedup_path):
            os.remove(dedup_path)
        logger.info("Deduplication history cleared")

    def get_stats(self) -> dict:
        """
        Get statistics about stored listings.

        Returns:
            Dictionary with statistics
        """
        output_path = self._get_output_path()

        if not os.path.exists(output_path):
            return {
                'total_listings': 0,
                'unique_listings': 0,
                'file_size': 0,
            }

        listings = self.load_listings()
        file_size = os.path.getsize(output_path)

        return {
            'total_listings': len(listings),
            'unique_listings': len(self.seen_listings),
            'file_size': file_size,
            'output_path': output_path,
        }
