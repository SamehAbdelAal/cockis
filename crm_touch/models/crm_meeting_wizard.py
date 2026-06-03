from odoo import models, fields, api, _
from odoo.exceptions import UserError


class CrmMeetingActionWizard(models.TransientModel):
    _name = 'crm.meeting.action.wizard'
    _description = 'CRM Meeting Action Wizard'

    lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string='Lead / Opportunity',
        required=True,
        ondelete='cascade',
    )
    is_meeting_access = fields.Boolean(
        string='Meeting Access',
        default=False,
    )
    action_type = fields.Selection(
        selection=[
            ('contract', 'Contract — Create Sales Order'),
            ('followup', 'Follow-up — Schedule Meeting'),
            ('cancel', 'Cancel Opportunity'),
        ],
        string='Action',
    )
    next_followup_date = fields.Datetime(
        string='Next Follow-up Date',
    )
    lost_reason_id = fields.Many2one(
        comodel_name='crm.lost.reason',
        string='Lost Reason',
    )

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #

    def _get_or_create_stage(self, name):
        stage = self.env['crm.stage'].search([('name', '=', name)], limit=1)
        if not stage:
            stage = self.env['crm.stage'].sudo().create({'name': name})
        return stage

    # ------------------------------------------------------------------ #
    #  Main action                                                         #
    # ------------------------------------------------------------------ #

    def action_apply(self):
        self.ensure_one()

        if not self.is_meeting_access:
            raise UserError(_('Meeting actions are not available for this stage.'))
        if not self.action_type:
            raise UserError(_('Please select an action type.'))

        lead = self.lead_id

        # ── CONTRACT ────────────────────────────────────────────────── #
        if self.action_type == 'contract':
            if not lead.partner_id:
                raise UserError(_(
                    'The lead must have a customer set before creating a Sales Order.'
                ))

            stage = self._get_or_create_stage('Contract')
            lead.write({'stage_id': stage.id})

            ctx = {
                'default_partner_id': lead.partner_id.id,
                'default_origin': lead.name,
                'default_crm_lead_id': lead.id,
            }
            if 'opportunity_id' in self.env['sale.order']._fields:
                ctx['default_opportunity_id'] = lead.id

            # Single notification: JS will await reload → open SO → reload again
            self.env['bus.bus']._sendone(
                self.env.user.partner_id,
                'crm_touch/open_sale_order',
                {'lead_id': lead.id, 'context': ctx},
            )

            return {'type': 'ir.actions.act_window_close'}

        # ── FOLLOW-UP ───────────────────────────────────────────────── #
        elif self.action_type == 'followup':
            if not self.next_followup_date:
                raise UserError(_('Please set the next follow-up date.'))

            stage = self._get_or_create_stage('Follow-up')
            lead.write({'stage_id': stage.id})

            activity_type = (
                self.env.ref('mail.mail_activity_data_meeting', raise_if_not_found=False)
                or self.env['mail.activity.type'].search([('category', '=', 'meeting')], limit=1)
                or self.env['mail.activity.type'].search([], limit=1)
            )

            self.env['mail.activity'].create({
                'res_model_id': self.env['ir.model']._get_id('crm.lead'),
                'res_id': lead.id,
                'activity_type_id': activity_type.id,
                'date_deadline': self.next_followup_date.date(),
                'summary': _('Follow-up with client'),
                'user_id': self.env.uid,
            })

            return {'type': 'ir.actions.act_window_close'}

        # ── CANCEL / LOST ───────────────────────────────────────────── #
        elif self.action_type == 'cancel':
            if not self.lost_reason_id:
                raise UserError(_('Please select a lost reason before cancelling.'))

            lead.write({'lost_reason_id': self.lost_reason_id.id})
            lead.action_archive()

            return {'type': 'ir.actions.act_window_close'}
