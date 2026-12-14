import os, sqlite3, secrets, uuid, datetime, urllib.request, urllib.parse, json, ipaddress, logging
from pathlib import Path
from functools import wraps
from flask import Flask, request, redirect, url_for, session, abort, render_template_string, send_from_directory, flash
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD')
DATA = Path(os.environ.get('DATA_DIR', '/tmp/picture_tracker'))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / 'tracker.sqlite3'
MAX_SIZE = 5 * 1024 * 1024
app.config['MAX_CONTENT_LENGTH'] = MAX_SIZE

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c
with conn() as c:
    c.execute('CREATE TABLE IF NOT EXISTS pictures (id TEXT PRIMARY KEY, filename TEXT NOT NULL, created TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS visits (id INTEGER PRIMARY KEY AUTOINCREMENT, picture_id TEXT NOT NULL, opened TEXT NOT NULL, city TEXT, region TEXT, country TEXT)')
    columns = {r[1] for r in c.execute('PRAGMA table_info(visits)')}
    for column in ('ip_address', 'lookup_status'):
        if column not in columns:
            c.execute(f'ALTER TABLE visits ADD COLUMN {column} TEXT')

def admin_required(f):
    @wraps(f)
    def inner(*args, **kwargs):
        if not ADMIN_PASSWORD:
            return 'Set ADMIN_PASSWORD environment variable before using this app.', 503
        if not session.get('admin'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return inner

STYLE = '<style>body{font:16px system-ui;max-width:760px;margin:3rem auto;padding:0 1rem;line-height:1.5}button,input{padding:.65rem;margin:.3rem 0}img{max-width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:.5rem;word-break:break-word}.box{padding:1rem;border:1px solid #aaa;border-radius:8px}</style>'

def page(body):
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Picture sharing</title>'+STYLE+'<body>'+body+'</body></html>'

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST' and ADMIN_PASSWORD and secrets.compare_digest(request.form.get('password',''), ADMIN_PASSWORD):
        session['admin'] = True
        return redirect(url_for('dashboard'))
    return page('<h1>Admin login</h1><form method="post"><label>Password <input type="password" name="password" required></label><button>Sign in</button></form>')

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/', methods=['GET','POST'])
@admin_required
def dashboard():
    if request.method == 'POST':
        f = request.files.get('picture')
        if not f or not f.filename or not f.mimetype.startswith('image/'):
            return 'Choose an image file.', 400
        ext = Path(secure_filename(f.filename)).suffix.lower()
        if ext not in ('.jpg','.jpeg','.png','.webp','.gif'):
            return 'Only JPG, PNG, WEBP and GIF files are supported.', 400
        ident = uuid.uuid4().hex[:12]
        name = ident + ext
        f.save(DATA / name)
        with conn() as c:
            c.execute('INSERT INTO pictures VALUES (?,?,?)',(ident,name,datetime.datetime.now(datetime.timezone.utc).isoformat()))
        return redirect(url_for('dashboard'))
    with conn() as c:
        pics = c.execute('SELECT p.id,p.created,COUNT(v.id) AS visits FROM pictures p LEFT JOIN visits v ON v.picture_id=p.id GROUP BY p.id ORDER BY p.created DESC').fetchall()
        visits = c.execute('SELECT picture_id,opened,ip_address,city,region,country,lookup_status FROM visits ORDER BY id DESC LIMIT 100').fetchall()
    from markupsafe import escape
    rows = ''.join('<tr><td>'+str(escape(r['id']))+'</td><td><a href="'+url_for('view', ident=r['id'], _external=True)+'">'+url_for('view',ident=r['id'],_external=True)+'</a></td><td>'+str(r['visits'])+'</td></tr>' for r in pics)
    history = ''.join('<tr>'+''.join('<td>'+str(escape(str(r[k] or 'Unknown')))+'</td>' for k in ('picture_id','opened','ip_address','city','region','country','lookup_status'))+'</tr>' for r in visits)
    return page('<h1>Picture link dashboard</h1><form method="post" action="/logout"><button>Log out</button></form><form method="post" enctype="multipart/form-data"><label>Upload picture (max 5 MB): <input type="file" name="picture" accept="image/*" required></label><button>Generate link</button></form><h2>Links</h2><table><tr><th>ID</th><th>Shareable link</th><th>Consented views</th></tr>'+rows+'</table><h2>Recent views (UTC)</h2><table><tr><th>ID</th><th>Time</th><th>IP</th><th>City</th><th>Region</th><th>Country</th><th>Lookup status</th></tr>'+history+'</table><p>City is approximate, inferred from IP address. Do not interpret it as GPS location.</p>')

@app.route('/p/<ident>', methods=['GET','POST'])
def view(ident):
    with conn() as c:
        pic = c.execute('SELECT filename FROM pictures WHERE id=?',(ident,)).fetchone()
    if not pic: abort(404)
    if request.method == 'POST':
        if request.form.get('agree') != 'yes':
            return redirect(url_for('view', ident=ident))
        city=region=country='Unknown'
        ip = request.remote_addr or ''
        status = 'Not attempted'
        try:
            addr = ipaddress.ip_address(ip)
            if not addr.is_global:
                status = 'Non-public IP (proxy or local test)'
            else:
                api_url = 'https://ipwho.is/' + urllib.parse.quote(ip, safe=':')
                req = urllib.request.Request(api_url, headers={'User-Agent': 'PictureTracker/1.1'})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    geo = json.load(resp)
                if geo.get('success'):
                    city = str(geo.get('city') or 'Unknown')[:100]
                    region = str(geo.get('region') or 'Unknown')[:100]
                    country = str(geo.get('country') or 'Unknown')[:100]
                    status = 'OK'
                else:
                    status = 'API rejected lookup: ' + str(geo.get('message') or 'unknown')[:100]
        except ValueError:
            status = 'Invalid IP from proxy'
        except Exception as exc:
            status = 'Lookup failed: ' + type(exc).__name__
            app.logger.warning('Geolocation lookup failed: %s', type(exc).__name__)
        with conn() as c:
            c.execute('INSERT INTO visits(picture_id,opened,city,region,country,ip_address,lookup_status) VALUES(?,?,?,?,?,?,?)',
                      (ident,datetime.datetime.now(datetime.timezone.utc).isoformat(),city,region,country,ip,status))
        session['viewed_'+ident]=True
        return redirect(url_for('view',ident=ident))
    if session.get('viewed_'+ident):
        return page('<h1>Shared picture</h1><img alt="Shared picture" src="'+url_for('picture',ident=ident)+'"><p>Location shown to the sender is approximate, not GPS.</p>')
    return page('<h1>Shared picture</h1><div class="box"><p>Before viewing: this page records the opening time and estimates your city, region and country from your IP address. Your IP address is sent to the ipwho.is geolocation service for this lookup. No GPS location is requested. The sender can see your IP address, approximate location, opening time, and lookup status. This data is stored until the service owner deletes it. Do not continue if you do not agree.</p><form method="post"><label><input type="checkbox" name="agree" value="yes" required> I consent to my IP address, estimated location and opening time being stored and shown to the sender.</label><br><button>Agree and view picture</button></form></div>')

@app.route('/image/<ident>')
def picture(ident):
    if not session.get('viewed_'+ident): abort(403)
    with conn() as c:
        pic=c.execute('SELECT filename FROM pictures WHERE id=?',(ident,)).fetchone()
    if not pic: abort(404)
    return send_from_directory(DATA,pic['filename'])

if __name__ == '__main__':
    app.run(host='0.0.0.0',port=int(os.environ.get('PORT','5000')))
