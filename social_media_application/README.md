# Orbit Social — Social Media Application

A responsive social networking web application built with **Python Flask, SQLite, HTML, CSS and JavaScript**. The design is inspired by the uploaded sample screenshots: a welcome/profile area, user search, follower/following relationships, image posts, and chat.

## Features
- User registration and login (passwords are stored as secure hashes)
- Responsive landing page and social feed
- Create text posts, upload images (PNG/JPG/JPEG/GIF/WEBP, max 5 MB), or attach an image URL
- Like/unlike posts and add comments
- Search users by username or bio; follow/unfollow users
- User profiles with post and follower counts
- Direct messages between registered demo users
- Edit bio and toggle a two-factor-authentication preference
- SQLite database is created automatically on first run; demo content is seeded automatically

## Requirements
- Python 3.10 or newer
- Internet connection on first run to install Flask (and for externally hosted demo images/fonts)

## Run on Windows
1. Extract the ZIP file to a normal folder.
2. Open the extracted `social_media_application` folder.
3. Double-click `run.bat` (or open Command Prompt in that folder).
4. Wait for dependencies to install, then open **http://127.0.0.1:5000** in your browser.
5. Keep the terminal open while using the app. Press `Ctrl+C` in the terminal to stop it.

Alternative in a terminal:
```bash
python -m pip install -r requirements.txt
python app.py
```

## Run on macOS / Linux
```bash
python3 -m pip install -r requirements.txt
python3 app.py
```
Then open http://127.0.0.1:5000.

## Demo accounts
The first launch creates these sample users, each with password `demo123`:
- `amrutha`
- `aarav`
- `meera`

You can also register your own account. **Change the demo passwords before using this app beyond a classroom demonstration.**

## Database and uploaded images
- `social.db` is created in this folder when the app starts.
- Uploaded images are saved under `static/uploads/`.
- To reset the demo database, stop the server and delete `social.db`; it will be recreated on the next run. This also deletes accounts, posts, likes, comments and messages in that database.

## Important notes
- The two-factor authentication switch is a demonstration preference only; no SMS/email verification codes are sent.
- This is a student/demo project, not a production-hardened public service. Before deployment, set a strong `SOCIAL_APP_SECRET`, disable Flask debug mode, add CSRF protection, rate limits, email verification, moderation/reporting and production file-storage controls.
- Profile pictures are represented by initials to keep setup simple and reliable.

## Project structure
```text
social_media_application/
├── app.py
├── requirements.txt
├── run.bat
├── run.sh
├── README.md
├── templates/
│   ├── base.html
│   ├── landing.html
│   ├── auth.html
│   ├── feed.html
│   ├── explore.html
│   ├── profile.html
│   ├── settings.html
│   ├── chat.html
│   └── 404.html
└── static/
    ├── style.css
    └── uploads/
```
