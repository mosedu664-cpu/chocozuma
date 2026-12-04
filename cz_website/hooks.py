def post_init_hook(env):
    """New installs start with the brand homepage on (decided 4 Dec 2026).
    Switching it off in Website settings brings back the old homepage."""
    env['website'].search([], order='id', limit=1).cz_new_home = True
