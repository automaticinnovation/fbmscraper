# Facebook Marketplace Scraper

A Python bot for scraping Facebook Marketplace listings with configurable search parameters, rate limiting, and multiple output formats.

## Features

- **Search-based scraping**: Filter by location, category, price range, and keywords
- **Data extraction**: Title, price, location, description, seller info, posting date, condition, URLs
- **Multiple output formats**: JSON and CSV support
- **Pagination handling**: Scrape multiple pages of results
- **Rate limiting**: Configurable delays to avoid detection
- **Deduplication**: Track seen listings across multiple runs
- **Post-scrape filtering**: Filter by condition or exclude keywords
- **Specific URL scraping**: Scrape individual listing URLs directly
- **Logging**: Detailed logs for monitoring scraping progress

## Important Notice

**Facebook Marketplace has anti-scraping measures** that may affect this tool's effectiveness:

1. **Login requirements**: Some marketplace features require authentication
2. **Dynamic content**: Facebook uses heavy JavaScript rendering
3. **Rate limiting**: Aggressive scraping may result in temporary blocks
4. **Changing structure**: Facebook frequently updates their HTML structure

This tool uses Selenium to handle dynamic content and implements anti-detection measures, but success is not guaranteed. Use responsibly and respect Facebook's terms of service.

## Installation

### Prerequisites

- Python 3.8+
- Chrome browser installed
- ChromeDriver (automatically managed by webdriver-manager)

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd fbmscraper
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

```bash
# Search for items in a location
python main.py --location "new-york" --query "bicycle"

# Search with price range
python main.py --location "los-angeles" --query "laptop" --min-price 100 --max-price 500

# Search specific category
python main.py --location "chicago" --category "vehicles"

# Get more pages of results
python main.py --location "seattle" --query "furniture" --pages 10
```

### Output Options

```bash
# Save as CSV instead of JSON
python main.py --location "boston" --query "phone" --format csv

# Custom output filename
python main.py --location "miami" --query "car" --output my_cars --output-dir results
```

### Advanced Options

```bash
# Show browser window (disable headless mode)
python main.py --location "denver" --query "bike" --no-headless

# Increase delays for safer scraping
python main.py --location "austin" --query "desk" --delay-min 3 --delay-max 7

# Fetch detailed info for each listing (slower)
python main.py --location "portland" --query "camera" --details

# Filter by condition
python main.py --location "phoenix" --query "laptop" --condition new "like new"

# Exclude certain keywords
python main.py --location "dallas" --query "iphone" --exclude cracked broken

# Enable verbose logging
python main.py --location "houston" --query "tv" --verbose
```

### Scrape Specific URLs

```bash
# Scrape individual listing URLs
python main.py --urls "https://www.facebook.com/marketplace/item/123456" "https://www.facebook.com/marketplace/item/789012"
```

### Configuration File

Create a JSON config file for reusable settings:

```bash
# Generate sample config
python main.py --create-sample-config
```

Then use it:

```bash
python main.py --config config.json
```

Example config file:
```json
{
  "location": "new-york",
  "search_query": "laptop",
  "category": "electronics",
  "min_price": 100,
  "max_price": 1000,
  "max_pages": 5,
  "delay_min": 2.0,
  "delay_max": 5.0,
  "output_format": "json",
  "output_file": "laptops",
  "output_dir": "output",
  "headless": true,
  "deduplicate": true,
  "condition_filter": ["new", "like new"],
  "exclude_keywords": ["broken", "parts"]
}
```

### Deduplication

The scraper tracks seen listings to avoid duplicates:

```bash
# View statistics
python main.py --stats

# Clear deduplication history
python main.py --clear-history

# Disable deduplication
python main.py --location "sf" --query "table" --no-dedup
```

## Command-Line Arguments

### Search Parameters
| Argument | Short | Description | Default |
|----------|-------|-------------|---------|
| `--location` | `-l` | City/location for search | new-york |
| `--query` | `-q` | Search keywords | (none) |
| `--category` | `-c` | Category filter | (all) |
| `--min-price` | | Minimum price | (none) |
| `--max-price` | | Maximum price | (none) |

### Scraping Parameters
| Argument | Description | Default |
|----------|-------------|---------|
| `--pages`, `-p` | Max pages to scrape | 5 |
| `--delay-min` | Min delay between requests (sec) | 2.0 |
| `--delay-max` | Max delay between requests (sec) | 5.0 |
| `--timeout` | Page load timeout (sec) | 30 |
| `--details` | Fetch detailed listing info | False |

### Output Parameters
| Argument | Short | Description | Default |
|----------|-------|-------------|---------|
| `--format` | `-f` | Output format (json/csv) | json |
| `--output` | `-o` | Output filename | listings |
| `--output-dir` | | Output directory | output |

### Browser Parameters
| Argument | Description | Default |
|----------|-------------|---------|
| `--no-headless` | Show browser window | False |
| `--user-agent` | Custom user agent | (default) |

### Filter Parameters
| Argument | Description | Default |
|----------|-------------|---------|
| `--condition` | Filter by condition | (all) |
| `--exclude` | Exclude keywords | (none) |

### Other Parameters
| Argument | Short | Description |
|----------|-------|-------------|
| `--config` | | Path to JSON config file |
| `--urls` | | Specific URLs to scrape |
| `--no-dedup` | | Disable deduplication |
| `--clear-history` | | Clear dedup history |
| `--verbose` | `-v` | Debug logging |
| `--stats` | | Show storage stats |

## Output Format

### JSON Output

```json
[
  {
    "listing_id": "123456789",
    "title": "Mountain Bike - Like New",
    "price": "$250",
    "price_numeric": 250.0,
    "location": "Brooklyn, NY",
    "url": "https://www.facebook.com/marketplace/item/123456789",
    "description": "Great condition mountain bike...",
    "condition": "Like New",
    "seller_name": "John D.",
    "seller_profile_url": "https://www.facebook.com/profile...",
    "posted_date": "2 days ago",
    "scraped_at": "2024-01-15T10:30:00",
    "image_url": "https://...",
    "image_urls": ["https://...", "https://..."],
    "category": "bicycles"
  }
]
```

### CSV Output

CSV files include all the same fields with image_urls joined by semicolons.

## Project Structure

```
fbmscraper/
├── main.py           # CLI entry point
├── scraper.py        # Main scraper class with Selenium
├── config.py         # Configuration handling
├── models.py         # Data models for listings
├── storage.py        # CSV/JSON storage and deduplication
├── requirements.txt  # Python dependencies
├── README.md         # This file
└── output/           # Default output directory
    ├── listings.json
    └── seen_listings.json
```

## Troubleshooting

### Common Issues

1. **"No listings found"**
   - Facebook may have changed their HTML structure
   - Try running with `--no-headless` to see the browser
   - Check if you're being rate-limited or blocked

2. **"ChromeDriver not found"**
   - Ensure Chrome browser is installed
   - webdriver-manager should auto-download the driver
   - Try: `pip install --upgrade webdriver-manager`

3. **Slow scraping**
   - This is intentional to avoid detection
   - Reduce `--delay-min` and `--delay-max` at your own risk

4. **Missing data fields**
   - Some fields may not be available on all listings
   - Use `--details` flag for more complete data

5. **Blocked or CAPTCHA**
   - Increase delays between requests
   - Try at different times
   - Consider using a VPN

### Logs

Check `scraper.log` for detailed information about the scraping process.

## Limitations

1. **No authentication**: This scraper doesn't log into Facebook, limiting access to some features
2. **Structure changes**: Facebook frequently updates their site, which may break selectors
3. **Detection**: Heavy use may trigger anti-bot measures
4. **Regional differences**: Marketplace structure may vary by region

## Legal Disclaimer

This tool is provided for educational purposes only. Web scraping may violate Facebook's Terms of Service. Users are responsible for ensuring their use complies with all applicable laws and terms of service. The authors are not responsible for any misuse of this tool.

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## License

MIT License - see LICENSE file for details.
