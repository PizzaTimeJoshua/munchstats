"""The code app.py builds the site from, and the data jobs in scripts/ share.

Each module is imported by name (from munchstats import mobile_api). Nothing
is imported here: workflows check out only the modules their job needs, so
the package must not pull in the rest.
"""
