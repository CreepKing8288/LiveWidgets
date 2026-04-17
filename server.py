import os
import time
import json
from flask import Flask, render_template, redirect, request, jsonify, send_from_directory
from dotenv import load_dotenv
load_dotenv()
import spotipy
from spotipy.oauth2 import SpotifyOAuth, SpotifyOauthError
from config import *

app = Flask(__name__)
app.secret_key = os.urandom(24)

TOKEN_FILE = 'token.json'

def load_token():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, 'r') as f:
            return json.load(f)
    return None

def save_token(token_info):
    with open(TOKEN_FILE, 'w') as f:
        json.dump(token_info, f)

def is_token_expired(token_info):
    import time
    expires_at = token_info.get('expires_at', 0)
    return int(time.time()) >= expires_at

def get_spotify_client():
    token_info = load_token()
    if not token_info:
        return None
    if is_token_expired(token_info):
        auth_manager = SpotifyOAuth(
            client_id=SPOTIPY_CLIENT_ID,
            client_secret=SPOTIPY_CLIENT_SECRET,
            redirect_uri=SPOTIPY_REDIRECT_URI,
            scope=SCOPE
        )
        try:
            token_info = auth_manager.refresh_token_request(token_info['refresh_token'])
            save_token(token_info)
        except:
            return None
    return spotipy.Spotify(auth=token_info['access_token'])

@app.route('/')
def index():
    return '''
    <h1>Spotify Widget Server</h1>
    <p>Available routes:</p>
    <ul>
        <li><a href="/login">Login with Spotify</a></li>
        <li><a href="/widget">Widget (default)</a></li>
        <li><a href="/widget/compact">Compact widget</a></li>
        <li><a href="/widget/minimal">Minimal widget</a></li>
        <li><a href="/status">API Status</a></li>
    </ul>
    '''

@app.route('/login')
def login():
    if not SPOTIPY_CLIENT_ID:
        return 'Spotify not configured. Set SPOTIPY_CLIENT_ID in .env'
    auth_manager = SpotifyOAuth(
        client_id=SPOTIPY_CLIENT_ID,
        client_secret=SPOTIPY_CLIENT_SECRET,
        redirect_uri=SPOTIPY_REDIRECT_URI,
        scope=SCOPE
    )
    return redirect(auth_manager.get_authorize_url())

@app.route('/callback')
def callback():
    auth_manager = SpotifyOAuth(
        client_id=SPOTIPY_CLIENT_ID,
        client_secret=SPOTIPY_CLIENT_SECRET,
        redirect_uri=SPOTIPY_REDIRECT_URI,
        scope=SCOPE
    )
    code = request.args.get('code')
    token_info = auth_manager.get_access_token(code, as_dict=True)
    save_token(token_info)
    return '<h1>Logged in! You can now add the widget to OBS.</h1><p>URL: http://localhost:8888/widget</p>'

@app.route('/dvd')
def dvd():
    return render_template('widget_dvd.html')

@app.route('/widget')
@app.route('/widget/<style>')
def widget(style='default'):
    spotify = get_spotify_client()
    track = {'is_playing': False}
    
    if spotify:
        try:
            current = spotify.current_user_playing_track()
            if current and current.get('item'):
                item = current['item']
                track = {
                    'is_playing': current.get('is_playing', False),
                    'name': item.get('name', 'Unknown'),
                    'artist': ', '.join([a['name'] for a in item.get('artists', [])]),
                    'album': item.get('album', {}).get('name', 'Unknown'),
                    'album_art': item.get('album', {}).get('images', [{}])[0].get('url', ''),
                    'progress': current.get('progress_ms', 0),
                    'duration': item.get('duration_ms', 0),
                    'device': current.get('device', {}).get('name', 'Unknown')
                }
        except Exception as e:
            print(f"Error fetching track: {e}")
    
    if style == 'custom':
        return render_template('widget_custom.html', track=track)
    return render_template(f'widget_{style}.html', track=track)

@app.route('/css')
def custom_css():
    return send_from_directory('templates', 'custom.css', mimetype='text/css')

@app.route('/status')
def status():
    spotify = get_spotify_client()
    if spotify:
        try:
            user = spotify.current_user()
            return jsonify({'logged_in': True, 'user': user['display_name']})
        except:
            return jsonify({'logged_in': False})
    return jsonify({'logged_in': False})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8888, debug=False)