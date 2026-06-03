import logging
from markupsafe import Markup
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class CrmStage(models.Model):
    _inherit = 'crm.stage'

    is_design_phase = fields.Boolean(
        string='Design Phase',
        default=False,
        help='Check this if this stage represents the Design Phase.',
    )

    is_preview_uploaded = fields.Boolean(
        string='Preview Uploaded',
        default=False,
        help='Check this if uploading an attachment in this stage should automatically '
             'move the lead to the Design Phase stage.',
    )

    is_meeting_access = fields.Boolean(
        string='Meeting with Client',
        default=False,
        help='Check this if this stage requires a meeting with the client before proceeding.',
    )

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_place_equipped = fields.Boolean(
        string='The Place is Equipped',
        default=False,
    )
    is_place_not_equipped = fields.Boolean(
        string='The Place is Not Equipped',
        default=False,
    )
    crm_lead_id = fields.Many2one(
        comodel_name='crm.lead',
        string='CRM Lead',
        ondelete='set null',
    )

    @api.onchange('is_place_equipped')
    def _onchange_is_place_equipped(self):
        if self.is_place_equipped:
            self.is_place_not_equipped = False

    @api.onchange('is_place_not_equipped')
    def _onchange_is_place_not_equipped(self):
        if self.is_place_not_equipped:
            self.is_place_equipped = False

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        won_stage = None
        for order in records:
            if not order.crm_lead_id:
                continue
            if won_stage is None:
                won_stage = self.env['crm.stage'].search(
                    [('is_won', '=', True)], limit=1
                )
            if not won_stage:
                continue
            order.crm_lead_id.write({
                'stage_id': won_stage.id,
                'probability': 100,
            })
            order.crm_lead_id.message_post(
                body=_(
                    'Lead marked as <strong>Won</strong> automatically '
                    'after Sales Order <strong>%s</strong> was created.'
                ) % order.name,
                message_type='notification',
                subtype_xmlid='mail.mt_note',
            )
            # Push reload so the lead form updates to Won instantly
            self.env['bus.bus']._sendone(
                self.env.user.partner_id,
                'crm_touch/reload_form',
                {'res_model': 'crm.lead', 'res_id': order.crm_lead_id.id},
            )
        return records


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    @api.model_create_multi
    def create(self, vals_list):
        # Save attachment first so it exists in DB when constrains fires
        attachments = super().create(vals_list)
        for attachment in attachments:
            if attachment.res_model == 'crm.lead' and attachment.res_id:
                lead = self.env['crm.lead'].browse(attachment.res_id)
                if lead.exists() and lead.stage_id.is_preview_uploaded:
                    self._handle_design_phase_transition(lead)
        return attachments

    def _handle_design_phase_transition(self, lead):
        """Move lead to a Design Phase stage; create one if none exists."""
        CrmStage = self.env['crm.stage']
        design_stage = False

        # 1. Prefer a team-specific design stage
        if lead.team_id:
            design_stage = CrmStage.search([
                ('is_design_phase', '=', True),
                ('team_id', '=', lead.team_id.id),
            ], limit=1)

        # 2. Fall back to a global design stage
        if not design_stage:
            design_stage = CrmStage.search([
                ('is_design_phase', '=', True),
                ('team_id', '=', False),
            ], limit=1)

        # 3. Create the stage if still not found
        if not design_stage:
            design_stage = CrmStage.sudo().create({
                'name': 'Design Phase',
                'is_design_phase': True,
                'team_id': lead.team_id.id if lead.team_id else False,
            })
            _logger.info(
                'CRM Touch: Created new Design Phase stage (id=%s) for team: %s',
                design_stage.id,
                lead.team_id.name if lead.team_id else 'Global',
            )

        old_stage_name = lead.stage_id.name
        lead.write({
            'stage_id': design_stage.id,
            'user_id': False,
        })

        lead.message_post(
            body=Markup(_(
                '<p>'
                'The lead was automatically moved from stage '
                '<strong>%(old_stage)s</strong> to stage '
                '<strong>%(new_stage)s</strong> '
                'because an attachment was uploaded. '
                'The salesperson has been unassigned and is pending manager review.'
                '</p>'
            )) % {
                'old_stage': old_stage_name,
                'new_stage': design_stage.name,
            },
            message_type='notification',
            subtype_xmlid='mail.mt_note',
        )

        # Notify the uploader's browser to reload the form instantly (no page refresh)
        self.env['bus.bus']._sendone(
            self.env.user.partner_id,
            'crm_touch/reload_form',
            {'res_model': 'crm.lead', 'res_id': lead.id},
        )
