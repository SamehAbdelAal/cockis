from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    is_meeting_access = fields.Boolean(
        related='stage_id.is_meeting_access',
        string='Meeting Access',
    )

    @api.constrains('stage_id')
    def _check_stage_requires_attachment(self):
        for lead in self:
            stage = lead.stage_id
            if not (stage.is_design_phase or stage.is_meeting_access):
                continue
            has_attachment = self.env['ir.attachment'].search_count([
                ('res_model', '=', 'crm.lead'),
                ('res_id', '=', lead.id),
            ])
            if not has_attachment:
                raise ValidationError(_(
                    'A preview attachment must be uploaded before '
                    'moving the lead to stage "%s".'
                ) % stage.name)

    def action_open_meeting_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Meeting Actions'),
            'res_model': 'crm.meeting.action.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('crm_touch.crm_meeting_action_wizard_form_view').id,
            'target': 'new',
            'context': {
                'default_lead_id': self.id,
                'default_is_meeting_access': self.stage_id.is_meeting_access,
            },
        }
