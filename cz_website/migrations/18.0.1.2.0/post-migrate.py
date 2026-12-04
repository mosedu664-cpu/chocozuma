"""Only Kayasehir and Metrokent stay on the website.

The branch data file is noupdate, so records removed from it stay in the
database: delete them here. Their old /sube/<slug> URLs redirect to
/subelerimiz (unknown slug, see controllers/main.py).
"""

REMOVED = ('branch_golet', 'branch_atakent')


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api

    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in REMOVED:
        branch = env.ref(f'cz_website.{xmlid}', raise_if_not_found=False)
        if branch:
            branch.unlink()
