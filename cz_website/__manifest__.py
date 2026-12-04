{
    'name': 'Choco Zuma Website',
    'version': '18.0.1.0.0',
    'category': 'Website',
    'summary': 'Choco Zuma public website: consumer homepage, B2B landing, branches',
    'author': 'Choco Zuma',
    'website': 'https://www.chocozuma.com',
    'depends': [
        'website',
        'website_sale',
        'crm',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/cz_website_data.xml',
        'data/cz_branch_data.xml',
        'data/cz_zone_data.xml',
        'views/cz_branch_views.xml',
        'views/res_config_settings_views.xml',
        'views/templates_common.xml',
        'views/templates_home.xml',
        'views/templates_b2b.xml',
        'views/templates_branch.xml',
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
