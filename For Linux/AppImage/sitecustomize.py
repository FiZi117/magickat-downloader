"""Keeps packages that somebody installed for their own Python out of the app."""
import site
import sys

if site.USER_SITE in sys.path:
    sys.path.remove(site.USER_SITE)
