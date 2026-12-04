def post_init_hook(env):
    """Switch the new homepage on automatically only on neutralized
    databases (Odoo.sh staging). Production is switched on by hand from
    Website settings on go-live day."""
    neutralized = env['ir.config_parameter'].sudo().get_param('database.is_neutralized')
    if neutralized:
        env['website'].search([], limit=1).cz_new_home = True
