# SuprLane Instagram poster

`post.py` publishes the next unposted entry in `queue.json` to @suprlane.in (first run: post 1)
through Instagram's official API.

## Post once from this Mac
Needed: an access token and `brew install cloudflared`. Either kind of token works:
- **Facebook login** (this app): link a SuprLane Facebook Page to @suprlane.in, then in
  https://developers.facebook.com/tools/explorer pick the SuprLane app, add `instagram_basic`,
  `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, and press Generate Access Token.
  That token is short-lived (about an hour), enough for a test.
- **Instagram login**: the token from "Generate token" in the app.

Instagram downloads the image from a public link, so a temporary tunnel provides one.

Terminal 1:

    cd /Users/apple/Workstation/JaiRanjeet/SuprLane/instagram-poster/images
    python3 -m http.server 8000 --bind 127.0.0.1

Terminal 2 (copy the https://....trycloudflare.com address it prints):

    cloudflared tunnel --url http://127.0.0.1:8000

Terminal 3 (paste the token at the hidden prompt; use your own address in the last line):

    cd /Users/apple/Workstation/JaiRanjeet/SuprLane/instagram-poster
    read -s IG_ACCESS_TOKEN && export IG_ACCESS_TOKEN
    IMAGE_BASE_URL=https://YOUR-ADDRESS.trycloudflare.com python3 post.py --dry-run
    IMAGE_BASE_URL=https://YOUR-ADDRESS.trycloudflare.com python3 post.py

The last command publishes. Then close all three windows.
The script skips posting if the account already posted in the past 4 hours.
