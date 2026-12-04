def post_init_hook(env):
    """New installs start with the brand homepage on only on staging (neutralized
    database). Production switches it on by hand on the domain day."""
    if env['ir.config_parameter'].sudo().get_param('database.is_neutralized'):
        env['website'].search([], order='id', limit=1).cz_new_home = True
