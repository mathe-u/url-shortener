# URL Shortener API

A simple, feature-rich URL shortening service built with Flask and SQLite. This application allows users to shorten URLs, customize aliases, set expiration dates and click limits, track clicks, and manage shortened URLs via a RESTful API.

## Features

- **URL Shortening**: Generate short codes for long URLs.
- **Custom Aliases**: Optionally provide a custom alias for the short URL (up to 16 characters, alphanumeric with hyphen/underscore).
- **Expiration**: Set an expiration period (default: 30 days).
- **Click Limits**: Optional maximum number of clicks before the URL becomes inactive.
- **Click Tracking**: Log clicks with IP and user agent, and provide stats including recent daily click counts.
- **Duplicate Detection**: Uses SHA-256 hashing to avoid shortening the same URL multiple times.
- **Alias Suggestions**: If a custom alias is taken, suggest alternatives.
- **Management**: List all active URLs, get stats for a specific URL, and delete (deactivate) URLs.
- **Health Check**: Endpoint to verify API status.
- **Database**: Uses SQLite for persistence, with tables for URLs and clicks.

## Requirements

- Python 3.6+
- Flask (`pip install flask`)
- No external dependencies beyond standard libraries (urllib, datetime, string, random, re, sqlite3, hashlib, json).

## Installation

1. Clone the repository:
   ```
   git clone <repository-url>
   cd <repository-directory>
   ```

2. Install dependencies:
   ```
   pip install flask
   ```

3. Run the application:
   ```
   python app.py
   ```
   This initializes the SQLite database (`urls.db`) and starts the Flask server in debug mode on `http://127.0.0.1:5000`.

## Configuration

- **Database**: Configured via `app.config['DATABASE'] = 'urls.db'`. Change this to use a different database file.
- **Defaults**:
  - Expiration: 30 days (`DEFAULT_EXPIRATION_DAYS`).
  - Max Clicks: Unlimited (`DEFAULT_MAX_CLICKS = None`).
  - Short Code Length: 6 characters (`SHORT_URL_LENGTH`).
  - Custom Alias Max Length: 16 characters (`CUSTOM_URL_MAX_LENGTH`).
- Modify these constants in the code as needed.

## Usage

### API Endpoints

All endpoints return JSON responses.

- **POST /api/shorten**: Shorten a URL.
  - Request Body:
    ```json
    {
      "url": "https://www.example.com",  // Required
      "custom_alias": "meu-link",        // Optional
      "expiration_days": 30,             // Optional, default: 30
      "max_clicks": 1000                 // Optional, default: null (unlimited)
    }
    ```
  - Response (201 Created):
    ```json
    {
      "id": 1,
      "short_url": "http://127.0.0.1:5000/meu-link",
      "original_url": "https://www.example.com",
      "expires_at": "2023-10-01T00:00:00",
      "max_clicks": 1000,
      "created_at": "2023-09-01T00:00:00"
    }
    ```
  - Errors: 400 (Invalid URL/JSON/Alias), 409 (Alias taken, with suggestions).

- **GET /<short_url>**: Redirect to the original URL.
  - Increments click count and logs the click.
  - Errors: 404 (Not found), 410 (Expired or click limit reached).

- **GET /api/shorten**: List all active shortened URLs.
  - Response:
    ```json
    [
      {
        "id": 1,
        "original_url": "https://www.example.com",
        "short_url": "http://127.0.0.1:5000/meu-link",
        "short_code": "abc123",
        "custom_alias": "meu-link",
        "created_at": "2023-09-01T00:00:00",
        "expires_at": "2023-10-01T00:00:00",
        "max_clicks": 1000,
        "click_count": 5,
        "is_expired": false,
        "is_click_limit_reached": false
      },
      ...
    ]
    ```

- **GET /api/shorten/<short_url>**: Get stats for a specific shortened URL.
  - Response:
    ```json
    {
      "id": 1,
      "original_url": "https://www.example.com",
      "short_code": "abc123",
      "custom_alias": "meu-link",
      "created_at": "2023-09-01T00:00:00",
      "expires_at": "2023-10-01T00:00:00",
      "max_clicks": 1000,
      "click_count": 5,
      "is_expired": false,
      "is_click_limit_reached": false,
      "recent_clicks": [
        {"date": "2023-09-05", "count": 2},
        {"date": "2023-09-04", "count": 3}
      ]
    }
    ```
  - Errors: 404 (Not found).

- **DELETE /api/shorten/<short_url>**: Deactivate (delete) a shortened URL.
  - Response: 200 OK with message.
  - Errors: 404 (Not found).

- **GET /api/health**: Health check.
  - Response:
    ```json
    {
      "status": "healthy",
      "timestamp": "2023-09-01T00:00:00",
      "version": "1.0.0"
    }
    ```

- **GET /**: API overview.
  - Returns a JSON with message, version, endpoints, and example.

### Database Schema

- **urls** Table:
  - id (INTEGER PRIMARY KEY)
  - original_url (TEXT NOT NULL)
  - short_code (TEXT UNIQUE NOT NULL)
  - custom_alias (TEXT UNIQUE)
  - created_at (TIMESTAMP DEFAULT CURRENT_TIMESTAMP)
  - expires_at (TIMESTAMP)
  - max_clicks (INTEGER)
  - click_count (INTEGER DEFAULT 0)
  - is_active (BOOLEAN DEFAULT 1)
  - url_hash (TEXT)

- **clicks** Table:
  - id (INTEGER PRIMARY KEY)
  - url_id (INTEGER FOREIGN KEY REFERENCES urls(id))
  - clicked_at (TIMESTAMP DEFAULT CURRENT_TIMESTAMP)
  - ip_address (TEXT)
  - user_agent (TEXT)

Indexes: On short_code, custom_alias, url_hash.

## Development

- **Initialization**: The database is initialized on startup via `init_db()`.
- **Debug Mode**: Enabled by default (`app.run(debug=True)`).
- **Error Handling**: Basic try-except blocks with 500 errors; logs to console.
- **Validation**: URLs validated with `urlparse`; aliases with regex.

## Contributing

Contributions are welcome! Please fork the repository and submit a pull request.

## License

MIT License. See [LICENSE](LICENSE) for details.