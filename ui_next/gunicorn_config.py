"""Gunicorn configuration for the new site. Gunicorn is started in the root of the
deployment, like that of the current site, whose configuration this is separate from."""

import os

DIR = os.getcwd()

pythonpath = os.path.join(DIR, "ui_next")
bind = "unix:" + os.path.join(DIR, "ui_next.sock")
pidfile = os.path.join(DIR, "ui_next.pid")

# Threads rather than gevent: psycopg2 and the parser would block a gevent worker, and
# all its other visitors with it
worker_class = "gthread"
workers = 2
threads = 8
timeout = 120

# A backstop against leaks, with jitter so that the workers don't restart together
max_requests = 20000
max_requests_jitter = 2000
