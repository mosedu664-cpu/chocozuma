{
    'name': 'Choco Zuma Website',
    'version': '18.0.1.8.0',
    'category': 'Website',
    'summary': 'Choco Zuma brand homepage with a B2B entrance, and branch pages',
    'author': 'Choco Zuma',
    'website': 'https://www.chocozuma.com',
    'depends': [
        'website',
        'website_sale',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/cz_branch_data.xml',
        'views/cz_branch_views.xml',
        'views/res_config_settings_views.xml',
        'views/templates_common.xml',
        'views/templates_home.xml',
        'views/templates_branch.xml',
        'views/cz_snapshot_views.xml',
        'views/res_partner_views.xml',
        'views/templates_fixes.xml',
        'views/templates_franchise.xml',
        'data/cz_live_site_data.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'cz_website/static/src/scss/cz_website.scss',
            'cz_website/static/src/js/cz_website.js',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'license': 'LGPL-3',
}
