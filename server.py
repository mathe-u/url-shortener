from urllib.parse import urlparse
from flask import Flask, g, redirect, request, jsonify
from datetime import datetime, timedelta
import string
import random
import re
import sqlite3
import hashlib
import json

app = Flask(__name__)
app.config['DATABASE'] = 'urls.db'
url_mapping = {}

DEFAULT_EXPIRATION_DAYS = 30
DEFAULT_MAX_CLICKS = None
CUSTOM_URL_MAX_LENGTH = 16
SHORT_URL_LENGTH = 6

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(app.config['DATABASE'])
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


def init_db():
    with app.app_context():
        db = get_db()
        db.executescript('''
            CREATE TABLE IF NOT EXISTS urls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                original_url TEXT NOT NULL,
                short_code TEXT UNIQUE NOT NULL,
                custom_alias TEXT UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP,
                max_clicks INTEGER,
                click_count INTEGER DEFAULT 0,
                is_active BOOLEAN DEFAULT 1,
                url_hash TEXT
            );
            
            CREATE TABLE IF NOT EXISTS clicks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url_id INTEGER,
                clicked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ip_address TEXT,
                user_agent TEXT,
                FOREIGN KEY (url_id) REFERENCES urls (id)
            );
            
            CREATE INDEX IF NOT EXISTS idx_short_code ON urls(short_code);
            CREATE INDEX IF NOT EXISTS idx_custom_alias ON urls(custom_alias);
            CREATE INDEX IF NOT EXISTS idx_url_hash ON urls(url_hash);
        ''')
        db.commit()
        print("Database initialized successfully!")


def generate_short_code(length=SHORT_URL_LENGTH):
    characters = string.ascii_letters + string.digits
    return ''.join(random.choice(characters) for _ in range(length))


def is_valid_url(url):
    try:
        result = urlparse(url)
        return all([result.scheme in ['http', 'https'], result.netloc])
    except:
        return False


def is_expired(expires_at) -> bool:
    if not expires_at:
        return False
    return datetime.now() > datetime.fromisoformat(expires_at)


def is_click_limit_reached(click_count, max_clicks) -> bool:
    if not max_clicks:
        return False
    return click_count >= max_clicks


def get_url_hash(url):
    return hashlib.sha256(url.encode('utf-8')).hexdigest()


def get_existing_short_url(url_hash):
    db = get_db()
    existing = db.execute(
        'SELECT short_code, custom_alias FROM urls WHERE url_hash = ? AND is_active = 1',
        (url_hash)
    ).fetchone()

    if existing:
        return existing['custom_alias'] or existing['short_code']
    
    return None


def validate_custom_alias(custom_alias):
    if len(custom_alias) > CUSTOM_URL_MAX_LENGTH:
        return f'Alias must be at most {CUSTOM_URL_MAX_LENGTH} characters long'
    if not re.match(r'^[a-zA-Z0-9_-]+$', custom_alias):
        return 'Alias must contain only letters, numbers, hyphen and underscore'
    return None


def is_alias_available(alias):
    db = get_db()
    existing = db.execute(
        'SELECT id FROM urls WHERE (short_code = ? OR custom_alias = ?) AND is_active = 1',
        (alias, alias)
    ).fetchone()
    return not existing


def suggest_aliases(base_alias, num_suggestions=3):
    suggestions = []
    i = 1
    while len(suggestions) < num_suggestions:
        suggestion = f"{base_alias}{i}"
        if is_alias_available(suggestion):
            suggestions.append(suggestion)
        i += 1


def generate_unique_short_code():
    while True:
        short_code = generate_short_code()
        if is_alias_available(short_code):
            return short_code
        

def insert_new_url(original_url, short_code, custom_alias, expires_at, max_clicks, url_hash):
    db = get_db()
    cursor = db.execute('''
        INSERT INTO urls (original_url, short_code, custom_alias, expires_at, max_clicks, url_hash)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (original_url, short_code, custom_alias, expires_at, max_clicks, url_hash))
    db.commit()
    return cursor.lastrowid


def get_url_record(short_url):
    db = get_db()
    return db.execute('''
        SELECT id, original_url, expires_at, max_clicks, click_count, is_active
        FROM urls 
        WHERE (short_code = ? OR custom_alias = ?) AND is_active = 1
    ''', (short_url, short_url)).fetchone()


def log_click(url_id):
    db = get_db()
    db.execute('''
        INSERT INTO clicks (url_id, ip_address, user_agent)
        VALUES (?, ?, ?)
    ''', (url_id, request.remote_addr, request.headers.get('User-Agent', '')))
    db.execute('''
        UPDATE urls SET click_count = click_count + 1 WHERE id = ?
    ''', (url_id,))
    db.commit()


def get_all_active_urls():
    db = get_db()
    return db.execute('''
        SELECT id, original_url, short_code, custom_alias, created_at, expires_at, max_clicks, click_count
        FROM urls 
        WHERE is_active = 1
        ORDER BY created_at DESC
    ''').fetchall()


def get_url_record_full(short_url):
    db = get_db()
    return db.execute('''
        SELECT * FROM urls 
        WHERE (short_code = ? OR custom_alias = ?) AND is_active = 1
    ''', (short_url, short_url)).fetchone()


def get_recent_clicks(url_id, limit=30):
    db = get_db()
    return db.execute('''
        SELECT DATE(clicked_at) as date, COUNT(*) as count
        FROM clicks 
        WHERE url_id = ? 
        GROUP BY DATE(clicked_at)
        ORDER BY date DESC
        LIMIT ?
    ''', (url_id, limit)).fetchall()


def deactivate_url(short_url):
    db = get_db()
    url_record = db.execute('''
        SELECT id FROM urls 
        WHERE (short_code = ? OR custom_alias = ?) AND is_active = 1
    ''', (short_url, short_url)).fetchone()
    if not url_record:
        return False
    db.execute('UPDATE urls SET is_active = 0 WHERE id = ?', (url_record['id'],))
    db.commit()
    return True


@app.route('/api/shorten', methods=['POST'])
def shorten_url():
    try:
        data = request.get_json()

        if not data or 'url' not in data:
            return jsonify({'error': 'URL is required'}), 400

        original_url = data['url'].strip()
        custom_alias = data.get('custom_alias', '').strip()
        expiration_days = data.get('expiration_days', DEFAULT_EXPIRATION_DAYS)
        max_clicks = data.get('max_clicks', DEFAULT_MAX_CLICKS)

        if not is_valid_url(original_url):
            return jsonify({'error': 'Invalid URL'}), 400
        
        url_hash = get_url_hash(original_url)
        existing_short = get_existing_short_url(url_hash)

        if existing_short:
            return jsonify({
                'short_url': f"{request.host_url}{short_url}",
                'original_url': original_url,
                'message': 'URL has already been shortened previously'
            })
        
        if custom_alias:
            validation_error = validate_custom_alias(custom_alias)
            if validation_error:
                return jsonify({'error': validation_error}), 400
            
            if not is_alias_available(custom_alias):
                suggestions = suggest_aliases(custom_alias)
                return jsonify({
                    'error': 'Alias already exists',
                    'suggestions': suggestions
                }), 409
            
        short_code = generate_unique_short_code()

        expires_at = None
        if expiration_days:
            expires_at = (datetime.now() + timedelta(days=expiration_days)).isoformat()

        url_id = insert_new_url(original_url, short_code, custom_alias, expires_at, max_clicks, url_hash)

        short_url = custom_alias or short_code

        return jsonify({
            'id': url_id,
            'short_url': f"{request.host_url}{short_url}",
            'original_url': original_url,
            'expires_at': expires_at,
            'max_clicks': max_clicks,
            'created_at': datetime.now().isoformat()
        }), 201

    except json.decoder.JSONDecodeError as e:
        return jsonify({'error': f'Invalid JSON: {str(e)}'}), 400
    
    except Exception as e:
        print(f"Error in shorten_url: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/<path:short_url>')
def redirect_url(short_url):
    try:
        url_record = get_url_record(short_url)

        if not url_record:
            return jsonify({'error': 'URL not found'}), 404
        
        if is_expired(url_record['expires_at']):
            return jsonify({'error': 'expired URL'}), 410
        
        if is_click_limit_reached(url_record['click_count'], url_record['max_clicks']):
            return jsonify({'error': 'Click limit reached'}), 410
        
        log_click(url_record['id'])

        return redirect(url_record['original_url'], code=302)
    
    except Exception as e:
        print(f"Error in redirect_url: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/shorten', methods=['GET'])
def list_shorten_urls():
    try:
        urls = get_all_active_urls()
        
        return jsonify([{
            'id': row['id'],
            'original_url': row['original_url'],
            'short_url': f"{request.host_url}{row['custom_alias'] or row['short_code']}",
            'short_code': row['short_code'],
            'custom_alias': row['custom_alias'],
            'created_at': row['created_at'],
            'expires_at': row['expires_at'],
            'max_clicks': row['max_clicks'],
            'click_count': row['click_count'],
            'is_expired': is_expired(row['expires_at']),
            'is_click_limit_reached': is_click_limit_reached(row['click_count'], row['max_clicks'])
        } for row in urls])
    
    except Exception as e:
        print(f"Error in list_urls: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/shorten/<path:short_url>')
def get_url_stats(short_url):
    try:
        url_record = get_url_record_full(short_url)

        if not url_record:
            return jsonify({'error': 'URL not found'}), 404
        
        recent_clicks = get_recent_clicks(url_record['id'])

        return jsonify({
            'id': url_record['id'],
            'original_url': url_record['original_url'],
            'short_code': url_record['short_code'],
            'custom_alias': url_record['custom_alias'],
            'created_at': url_record['created_at'],
            'expires_at': url_record['expires_at'],
            'max_clicks': url_record['max_clicks'],
            'click_count': url_record['click_count'],
            'is_expired': is_expired(url_record['expires_at']),
            'is_click_limit_reached': is_click_limit_reached(url_record['click_count'], url_record['max_clicks']),
            'recent_clicks': [dict(row) for row in recent_clicks]
        })
    
    except Exception as e:
        print(f"Error in get_stats: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/shorten/<path:short_url>', methods=['DELETE'])
def delete_url(short_url):
    try:
        if not deactivate_url(short_url):
            return jsonify({'error': 'URL not found'}), 404

        return jsonify({'message': 'URL deleted successfully'})
    
    except Exception as e:
        print(f"Error in delete_url: {e}")
        return jsonify({'error': 'Internal server error'}), 500


@app.route('/api/health')
def health_check():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })


@app.route('/')
def index():
    return jsonify({
        'message': 'Link Shortening System API',
        'version': '1.0.0',
        'endpoints': {
            'POST /api/shorten': 'Shorten a URL',
            'GET /<short_url>': 'Redirect to original URL',
            'GET /api/shorten': 'List all active URLs',
            'GET /api/shorten/<short_url>': 'Get URL Stats',
            'DELETE /api/shorten/<short_url>': 'Delete URL',
            'GET /api/health': 'API Status'
        },
        'example': {
            'shorten': {
                'url': 'https://www.example.com',
                'custom_alias': 'meu-link',
                'expiration_days': 30,
                'max_clicks': 1000
            }
        }
    })


if __name__ == "__main__":
    init_db()
    app.run(debug=True)