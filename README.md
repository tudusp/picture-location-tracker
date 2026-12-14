# Picture link tracker v2

This update adds an IP address column and geolocation lookup status. Visitors must explicitly agree to storage and display of their IP address before opening the image.

## Deploy
Replace the `app.py` in your existing GitHub repository with this version and commit to `main`. Render normally redeploys automatically. Keep `requirements.txt` unchanged and keep `ADMIN_PASSWORD` and `SECRET_KEY` configured in Render.

## Testing
Open a **new** picture link in a private/incognito browser window and accept the updated notice. The dashboard will show IP and lookup status. Old rows will have Unknown IP because the original application never stored it. A proxy or local IP may not geolocate; an API outage may also cause Unknown.

## Privacy and reliability
Only share links with people who knowingly agree to the disclosed collection. IP address is personal data; set a retention policy, restrict admin access, and comply with applicable privacy laws. The service sends the visitor IP to ipwho.is. Free Render storage is temporary; files and visits may disappear after restarts. Do not use this for covert tracking.
