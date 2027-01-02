# The new site on staging

staging.greynir.is shows the new site in place of the current one, as a step towards
doing the same on greynir.is. Both run there, in the same directory and with the same
Python environment: nginx sends the addresses of the old API (`/query.api` and the like)
to the current site, and everything else to the new one.

They can't share a process, since the new site's connections to the database are
read-only.

`scripts/deploy.sh staging` builds the front end, copies `ui_next/` and restarts both.
It doesn't deploy the new site to production.

## Setting it up, once

1. Node 24 or later and pnpm for the user `greynir`, in `~greynir/.local/bin`. They are
   only used to build the front end.
2. Deploy to staging.
3. The service. It restarts whenever `staging` does:

   ```bash
   sudo cp ui_next/deploy/ui-next-staging.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now ui-next-staging
   ```

4. nginx, when the service has started:

   ```bash
   cd /usr/share/nginx/staging.greynir.is
   sudo cp -p staging.greynir.is.conf staging.greynir.is.conf.old
   sudo cp <checkout>/ui_next/deploy/staging.greynir.is.conf .
   sudo nginx -t && sudo systemctl reload nginx
   ```

   To get the current site back, restore the old file and reload nginx.

## Questions to GPT

These are off unless the service has `UI_NEXT_GPT=1` in its environment. `Quota` in
`backend/questions.py` limits their number per day. It counts them in
`/var/lib/ui-next-staging/quota.sqlite`, which all worker processes share.
