from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
import sqlite3, os, re
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, 'social.db')
UPLOAD_DIR = os.path.join(BASE_DIR, 'static', 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)
app = Flask(__name__)
app.secret_key = os.environ.get('SOCIAL_APP_SECRET', 'change-this-secret-for-production')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, bio TEXT DEFAULT '', avatar TEXT DEFAULT '', twofa INTEGER DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, body TEXT NOT NULL, image TEXT DEFAULT '', created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS follows(follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, followed_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, PRIMARY KEY(follower_id, followed_id));
        CREATE TABLE IF NOT EXISTS likes(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE, PRIMARY KEY(user_id, post_id));
        CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE, body TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, body TEXT NOT NULL, created_at TEXT NOT NULL);
        ''')
        # A few sample accounts/posts make the first launch feel alive.
        if c.execute('SELECT COUNT(*) FROM users').fetchone()[0] == 0:
            sample = [
                ('amrutha', 'amrutha@example.com', 'A little creativity every day ✨', 'demo123'),
                ('aarav', 'aarav@example.com', 'Coffee, code and sunsets ☕', 'demo123'),
                ('meera', 'meera@example.com', 'Collecting moments, not things 🌿', 'demo123')]
            for u,e,b,p in sample:
                c.execute('INSERT INTO users(username,email,password,bio,created_at) VALUES(?,?,?,?,?)', (u,e,generate_password_hash(p),b,datetime.now().isoformat(timespec='minutes')))
            ids = {r['username']:r['id'] for r in c.execute('SELECT id,username FROM users')}
            c.execute('INSERT INTO follows VALUES(?,?)', (ids['amrutha'], ids['aarav']))
            c.execute('INSERT INTO follows VALUES(?,?)', (ids['aarav'], ids['amrutha']))
            c.execute('INSERT INTO posts(user_id,body,image,created_at) VALUES(?,?,?,?)', (ids['aarav'], 'Small steps every day add up to big things. 🌱', 'https://images.unsplash.com/photo-1470770841072-f978cf4d019e?w=1000', datetime.now().isoformat(timespec='minutes')))
            c.execute('INSERT INTO posts(user_id,body,image,created_at) VALUES(?,?,?,?)', (ids['meera'], 'A little colour for your timeline 🎨', 'https://images.unsplash.com/photo-1470252649378-9c29740c9fa8?w=1000', datetime.now().isoformat(timespec='minutes')))

def current_user():
    if 'user_id' not in session: return None
    with db() as c: return c.execute('SELECT * FROM users WHERE id=?', (session['user_id'],)).fetchone()

def allowed_file(filename): return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

def get_posts(viewer_id, user_id=None):
    with db() as c:
        if user_id:
            rows = c.execute('''SELECT p.*,u.username,u.avatar,(SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id) likes,
                EXISTS(SELECT 1 FROM likes l WHERE l.post_id=p.id AND l.user_id=?) liked FROM posts p JOIN users u ON u.id=p.user_id WHERE p.user_id=? ORDER BY p.id DESC''',(viewer_id,user_id)).fetchall()
        else:
            rows = c.execute('''SELECT p.*,u.username,u.avatar,(SELECT COUNT(*) FROM likes l WHERE l.post_id=p.id) likes,
                EXISTS(SELECT 1 FROM likes l WHERE l.post_id=p.id AND l.user_id=?) liked FROM posts p JOIN users u ON u.id=p.user_id ORDER BY p.id DESC''',(viewer_id,)).fetchall()
        result=[]
        for row in rows:
            d=dict(row); d['comments']=c.execute('SELECT comments.*,users.username FROM comments JOIN users ON users.id=comments.user_id WHERE post_id=? ORDER BY comments.id LIMIT 3',(row['id'],)).fetchall(); result.append(d)
        return result

@app.route('/')
def index():
    user=current_user()
    if not user: return render_template('landing.html')
    return redirect(url_for('feed'))

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method=='POST':
        username=request.form.get('username','').strip().lower(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        if not re.fullmatch(r'[a-z0-9_.]{3,20}',username): flash('Username must be 3–20 characters (letters, numbers, _ or .).','error')
        elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): flash('Enter a valid email address.','error')
        elif len(password)<6: flash('Password must contain at least 6 characters.','error')
        else:
            try:
                with db() as c: c.execute('INSERT INTO users(username,email,password,created_at) VALUES(?,?,?,?)',(username,email,generate_password_hash(password),datetime.now().isoformat(timespec='minutes')))
                flash('Account created! Sign in to start connecting.','success'); return redirect(url_for('login'))
            except sqlite3.IntegrityError: flash('That username or email is already registered.','error')
    return render_template('auth.html', mode='register')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        identity=request.form.get('identity','').strip().lower(); password=request.form.get('password','')
        with db() as c: user=c.execute('SELECT * FROM users WHERE username=? OR email=?',(identity,identity)).fetchone()
        if user and check_password_hash(user['password'],password):
            session.clear(); session['user_id']=user['id']; flash('Welcome back, @'+user['username']+'!','success'); return redirect(url_for('feed'))
        flash('Invalid username/email or password. Please try again.','error')
    return render_template('auth.html', mode='login')

@app.route('/logout')
def logout(): session.clear(); flash('You have been signed out.','success'); return redirect(url_for('index'))

@app.route('/feed')
def feed():
    user=current_user()
    if not user: return redirect(url_for('login'))
    return render_template('feed.html', user=user, posts=get_posts(user['id']), page='feed')

@app.route('/post', methods=['POST'])
def create_post():
    user=current_user()
    if not user: return redirect(url_for('login'))
    body=request.form.get('body','').strip(); image_url=request.form.get('image_url','').strip(); image=''
    file=request.files.get('image')
    if file and file.filename:
        if not allowed_file(file.filename): flash('Image must be PNG, JPG, JPEG, GIF or WEBP.','error'); return redirect(url_for('feed'))
        name=secure_filename(file.filename); name=f"{user['id']}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{name}"; file.save(os.path.join(UPLOAD_DIR,name)); image=url_for('static',filename='uploads/'+name)
    elif image_url and image_url.startswith(('https://','http://')): image=image_url
    if not body and not image: flash('Write something or add an image before posting.','error')
    elif len(body)>1000: flash('Post text must be 1000 characters or fewer.','error')
    else:
        with db() as c: c.execute('INSERT INTO posts(user_id,body,image,created_at) VALUES(?,?,?,?)',(user['id'],body,image,datetime.now().isoformat(timespec='minutes')))
        flash('Your post is live!','success')
    return redirect(url_for('feed'))

@app.route('/like/<int:post_id>', methods=['POST'])
def like(post_id):
    user=current_user()
    if not user: return redirect(url_for('login'))
    with db() as c:
        exists=c.execute('SELECT 1 FROM likes WHERE user_id=? AND post_id=?',(user['id'],post_id)).fetchone()
        if exists: c.execute('DELETE FROM likes WHERE user_id=? AND post_id=?',(user['id'],post_id))
        else: c.execute('INSERT OR IGNORE INTO likes VALUES(?,?)',(user['id'],post_id))
    return redirect(request.referrer or url_for('feed'))

@app.route('/comment/<int:post_id>', methods=['POST'])
def comment(post_id):
    user=current_user()
    if not user: return redirect(url_for('login'))
    body=request.form.get('body','').strip()
    if body and len(body)<=300:
        with db() as c:
            if c.execute('SELECT 1 FROM posts WHERE id=?',(post_id,)).fetchone(): c.execute('INSERT INTO comments(user_id,post_id,body,created_at) VALUES(?,?,?,?)',(user['id'],post_id,body,datetime.now().isoformat(timespec='minutes')))
    else: flash('Comment must be between 1 and 300 characters.','error')
    return redirect(request.referrer or url_for('feed'))

@app.route('/explore')
def explore():
    user=current_user()
    if not user: return redirect(url_for('login'))
    q=request.args.get('q','').strip()
    with db() as c:
        users=c.execute('SELECT u.*, (SELECT COUNT(*) FROM follows f WHERE f.followed_id=u.id) followers, EXISTS(SELECT 1 FROM follows f WHERE f.follower_id=? AND f.followed_id=u.id) following FROM users u WHERE u.id!=? AND (u.username LIKE ? OR u.bio LIKE ?) ORDER BY u.username',(user['id'],user['id'],f'%{q}%',f'%{q}%')).fetchall()
    return render_template('explore.html',user=user,users=users,q=q,page='explore')

@app.route('/follow/<int:user_id>', methods=['POST'])
def follow(user_id):
    user=current_user()
    if not user: return redirect(url_for('login'))
    if user_id==user['id']: flash('You cannot follow yourself.','error'); return redirect(request.referrer or url_for('explore'))
    with db() as c:
        if not c.execute('SELECT 1 FROM users WHERE id=?',(user_id,)).fetchone(): abort(404)
        if c.execute('SELECT 1 FROM follows WHERE follower_id=? AND followed_id=?',(user['id'],user_id)).fetchone(): c.execute('DELETE FROM follows WHERE follower_id=? AND followed_id=?',(user['id'],user_id))
        else: c.execute('INSERT OR IGNORE INTO follows VALUES(?,?)',(user['id'],user_id))
    return redirect(request.referrer or url_for('explore'))

@app.route('/profile')
def profile():
    user=current_user()
    if not user: return redirect(url_for('login'))
    return redirect(url_for('user_profile',username=user['username']))

@app.route('/u/<username>')
def user_profile(username):
    viewer=current_user()
    if not viewer: return redirect(url_for('login'))
    with db() as c:
        target=c.execute('SELECT * FROM users WHERE username=?',(username.lower(),)).fetchone()
        if not target: abort(404)
        followers=c.execute('SELECT COUNT(*) FROM follows WHERE followed_id=?',(target['id'],)).fetchone()[0]
        following=c.execute('SELECT COUNT(*) FROM follows WHERE follower_id=?',(target['id'],)).fetchone()[0]
        is_following=bool(c.execute('SELECT 1 FROM follows WHERE follower_id=? AND followed_id=?',(viewer['id'],target['id'])).fetchone())
    return render_template('profile.html',user=viewer,target=target,followers=followers,following=following,is_following=is_following,posts=get_posts(viewer['id'],target['id']),page='profile',own=viewer['id']==target['id'])

@app.route('/settings', methods=['GET','POST'])
def settings():
    user=current_user()
    if not user: return redirect(url_for('login'))
    if request.method=='POST':
        bio=request.form.get('bio','').strip()[:160]; twofa=1 if request.form.get('twofa')=='on' else 0
        with db() as c: c.execute('UPDATE users SET bio=?,twofa=? WHERE id=?',(bio,twofa,user['id']))
        flash('Profile settings saved.','success'); return redirect(url_for('settings'))
    return render_template('settings.html',user=user,page='settings')

@app.route('/chat', methods=['GET','POST'])
def chat():
    user=current_user()
    if not user: return redirect(url_for('login'))
    with db() as c:
        people=c.execute('SELECT id,username,avatar FROM users WHERE id!=? ORDER BY username',(user['id'],)).fetchall()
        selected=request.args.get('with', type=int)
        if not selected and people: selected=people[0]['id']
        partner=c.execute('SELECT id,username FROM users WHERE id=?',(selected,)).fetchone() if selected else None
        if request.method=='POST':
            selected=request.form.get('receiver_id',type=int); body=request.form.get('body','').strip()
            if selected and body and len(body)<=1000 and c.execute('SELECT 1 FROM users WHERE id=?',(selected,)).fetchone():
                c.execute('INSERT INTO messages(sender_id,receiver_id,body,created_at) VALUES(?,?,?,?)',(user['id'],selected,body,datetime.now().isoformat(timespec='minutes')))
            return redirect(url_for('chat') + '?with=' + str(selected))
        messages=[]
        if partner: messages=c.execute('''SELECT m.*,u.username FROM messages m JOIN users u ON u.id=m.sender_id WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?) ORDER BY m.id''',(user['id'],partner['id'],partner['id'],user['id'])).fetchall()
    return render_template('chat.html',user=user,people=people,partner=partner,messages=messages,page='chat')

@app.errorhandler(404)
def not_found(e): return render_template('404.html'),404

init_db()
if __name__=='__main__': app.run(debug=True)
