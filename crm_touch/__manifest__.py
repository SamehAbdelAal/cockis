{
    'name': 'CRM Touch',
    'version': '18.0.1.0.0',
    'category': 'CRM',
    'summary': 'Auto-move leads to Design Phase on attachment upload',
    'description': """
        Automatically transitions a Lead/Opportunity to the Design Phase stage
        when an attachment is uploaded while the lead is in the "طلب معاينة" stage.

        Features:
        - Adds an "Is Design Phase" flag to CRM stages.
        - Overrides ir.attachment.create to detect uploads on CRM leads.
        - Auto-creates the Design Phase stage if none is configured.
        - Posts a chatter note on every automatic stage transition.
    """,
    'author': 'Pearl Pixels',
    'depends': ['crm', 'mail', 'bus', 'sale'],
    'data': [
        'security/ir.model.access.csv',
        'views/views.xml',
        'views/crm_meeting_wizard_view.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'crm_touch/static/src/js/crm_touch.js',
        ],
    },
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
