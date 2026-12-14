# Consent-based picture link tracker

This Flask app lets an administrator upload a picture and share a link. Visitors see a clear disclosure and must check a consent box before the image appears and a visit is logged. The dashboard shows approximate city, region and country, and UTC opening time. No precise GPS data or raw IP address is saved.

## Local setup

```bash
pip install -r requirements.txt
export ADMIN_PASSWORD='replace-with-a-long-unique-password'
export SECRET_KEY='replace-with-a-long-random-secret'
python app.py
```

Visit http://localhost:5000/login. Upload an image, copy its share link, and test it in a separate browser.

## Deploy on Render

1. Create a private GitHub repository and upload `app.py` and `requirements.txt`.
2. In Render, select **New > Web Service**, connect the repository.
3. Set **Build Command** to `pip install -r requirements.txt`.
4. Set **Start Command** to `gunicorn app:app`.
5. Set environment variables `ADMIN_PASSWORD` and `SECRET_KEY` to long random values.
6. Deploy and use your `onrender.com` URL. Visit `/login` to manage pictures.

**Important:** Render's free web-service filesystem is ephemeral. Uploaded pictures and SQLite visit records can be lost on restart, spin-down, or redeployment. This is a **trial only**, not a reliable permanent tracker. For durable use, set `DATA_DIR` to a persistent disk on a paid Render service or migrate files and records to durable managed storage.

## Privacy and limitations

- The visitor sees a notice and actively agrees before logging occurs.
- The IP address is sent to third-party service `ipwho.is` for city-level geolocation. Check its terms, availability, privacy obligations, and rate limits before production use.
- The server does not save raw IP addresses. City-level estimates may be inaccurate, and a VPN can change the apparent city.
- Browser sessions may persist after the first consent; subsequent refreshes in the same session do not create new visit entries.
- The dashboard requires a password, but production deployments should add CSRF protection, rate limiting, and managed authentication.
- Comply with applicable privacy laws, including providing a suitable privacy notice and retention policy.
