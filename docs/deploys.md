# Deploys

App `caninecommunication` (`d1m5ak0dlruma5`) builds `main`. Custom rules, in order:

1. `https://www.k9-communication.com` to `https://k9-communication.com`, 301.
2. `/<*>` to `/404.html`, status `404-200`: serves `layouts/404.html` with a real 404 for any missing path. (A plain `404` status redirects with a 302 instead.)

Renamed or removed pages keep their old URL as a Hugo `aliases` entry, so Search Console sees a redirect instead of a 404.
