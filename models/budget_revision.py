# -*- coding: utf-8 -*-
from openerp import models, fields, api
from openerp.exceptions import ValidationError


class BudgetLineRevision(models.Model):
    _name = 'budget.line.revision'
    _description = u"Révision d'une ligne budgétaire"
    _order = 'date desc, id desc'

    budget_id = fields.Many2one('crossovered.budget', string=u'Budget', required=True, index=True)
    line_id = fields.Many2one('crossovered.budget.lines', string=u'Ligne budget', required=True, ondelete='cascade', index=True)
    budget_position_id = fields.Many2one('account.budget.post', string=u'Poste budgétaire',
                                         related='line_id.general_budget_id', store=True, readonly=True)
    budget_position_code = fields.Char(string=u'Code Poste', compute='_compute_budget_position_code', store=False, readonly=True)
    date = fields.Date(string=u'Date', required=True, default=fields.Date.context_today, index=True)
    user_id = fields.Many2one('res.users', string=u'Utilisateur', required=True, default=lambda self: self.env.user, readonly=True)
    reason = fields.Text(string=u'Raison de la révision', required=True)
    amount_new = fields.Float(string=u'Nouveau montant', required=True)

    amount_previous = fields.Float(string=u'Montant précédent', compute='_compute_previous_and_delta', store=False)
    amount_delta = fields.Float(string=u'Variation', compute='_compute_previous_and_delta', store=False,
                                help=u'Variation par rapport au montant précédent (ou au montant initial si première révision).')

    @api.depends('line_id', 'line_id.planned_amount')
    def _compute_previous_and_delta(self):
        for rev in self:
            previous_amount = rev._get_previous_amount()
            rev.amount_previous = previous_amount
            rev.amount_delta = (rev.amount_new or 0.0) - (previous_amount or 0.0)

    def _get_previous_amount(self):
        """Return the previous amount for the same line before this revision's date, or the line's original planned amount if none."""
        self.ensure_one()
        if not self.line_id:
            return 0.0
        domain = [
            ('line_id', '=', self.line_id.id),
            '|',
            ('date', '<', self.date or fields.Date.context_today(self)),
            '&', ('date', '=', self.date or fields.Date.context_today(self)), ('id', '<', self.id or 0),
        ]
        prev = self.search(domain, limit=1, order='date desc, id desc')
        if prev:
            return prev.amount_new or 0.0
        if self.line_id.revision_ids:
            latest = self.env['budget.line.revision'].search([
                ('line_id', '=', self.line_id.id)
            ], limit=1, order='date desc, id desc')
            if latest:
                return latest.amount_new or 0.0
        return self.line_id.planned_amount or 0.0

    @api.onchange('budget_id')
    def _onchange_budget_id(self):
        if self.budget_id and self.line_id and self.line_id.crossovered_budget_id != self.budget_id:
            self.line_id = False
            self.budget_position_code = False

    @api.onchange('line_id')
    def _onchange_line_id(self):
        if self.line_id:
            if not self.budget_id:
                self.budget_id = self.line_id.crossovered_budget_id
            self.budget_position_code = (self.line_id.general_budget_id and self.line_id.general_budget_id.code) or False
        else:
            self.budget_position_code = False

    @api.constrains('amount_new')
    def _check_amount_new(self):
        """Vérifier que le nouveau montant n'est pas négatif."""
        for revision in self:
            if revision.amount_new < 0:
                raise ValidationError(u"Le montant de révision ne peut pas être négatif.")
    
    @api.constrains('line_id', 'budget_id')
    def _check_line_budget_coherence(self):
        """Vérifier que la ligne de budget appartient bien au budget sélectionné."""
        for revision in self:
            if revision.line_id and revision.budget_id:
                if revision.line_id.crossovered_budget_id.id != revision.budget_id.id:
                    raise ValidationError(
                        u"La ligne de budget sélectionnée n'appartient pas au budget '%s'." 
                        % (revision.budget_id.name or '')
                    )
    
    @api.constrains('date', 'line_id')
    def _check_revision_date(self):
        """Vérifier que la date de révision est dans la période du budget."""
        for revision in self:
            if revision.line_id and revision.date:
                budget = revision.line_id.crossovered_budget_id
                if budget and budget.date_from and budget.date_to:
                    if revision.date < budget.date_from or revision.date > budget.date_to:
                        raise ValidationError(
                            u"La date de révision doit être comprise entre %s et %s (période du budget)." 
                            % (budget.date_from, budget.date_to)
                        )

    @api.model
    def create(self, vals):
        """When creating a revision, update the target budget line planned amount and preserve initial value on first change."""
        if 'amount_new' in vals and vals.get('amount_new') and vals['amount_new'] < 0:
            raise ValidationError(u"Le montant de révision ne peut pas être négatif.")
        
        rec = super(BudgetLineRevision, self).create(vals)
        line = rec.line_id
        if line:
            if not getattr(line, 'initial_planned_captured', False):
                line.initial_planned_amount = line.planned_amount or 0.0
                line.initial_planned_captured = True
            
        return rec

    @api.depends('line_id', 'line_id.general_budget_id', 'budget_position_id')
    def _compute_budget_position_code(self):
        for rec in self:
            code = False
            if rec.line_id and rec.line_id.general_budget_id:
                code = rec.line_id.general_budget_id.code
            elif rec.budget_position_id:
                code = rec.budget_position_id.code
            rec.budget_position_code = code or False


class CrossoveredBudgetLinesRevisionMixin(models.Model):
    _inherit = 'crossovered.budget.lines'

    revision_ids = fields.One2many('budget.line.revision', 'line_id', string=u'Révisions')
    last_revision_id = fields.Many2one('budget.line.revision', string=u'Dernière révision', compute='_compute_revised_amount', store=False)
    revised_planned_amount = fields.Float(string=u'Montant planifié (révisé)', compute='_compute_revised_amount', store=False,
                                          help=u'Dernier montant révisé s’il existe, sinon le montant initial.')
    planned_delta = fields.Float(string=u'Écart vs initial', compute='_compute_revised_amount', store=False)
    revision_count = fields.Integer(string=u"Nb révisions", compute='_compute_revised_amount', store=False)
    initial_planned_amount = fields.Float(string=u'Montant initial', help=u'Montant planifié avant toute révision.')
    initial_planned_captured = fields.Boolean(string=u'Initial capturé', help=u'Indique si le montant initial a été enregistré lors de la première révision.', default=False)

    @api.depends('planned_amount', 'revision_ids.amount_new', 'revision_ids.date')
    def _compute_revised_amount(self):
        for line in self:
            last_rev = False
            if line.revision_ids:
                last_rev = self.env['budget.line.revision'].search([
                    ('line_id', '=', line.id)
                ], limit=1, order='date desc, id desc')
            if last_rev:
                revised = last_rev.amount_new or 0.0
            else:
                revised = line.planned_amount or 0.0
            line.last_revision_id = last_rev and last_rev.id or False
            line.revised_planned_amount = revised
            if line.initial_planned_captured:
                base_initial = line.initial_planned_amount or 0.0
                line.planned_delta = (revised or 0.0) - base_initial
            else:
                line.planned_delta = 0.0
            line.revision_count = len(line.revision_ids)

    @api.multi
    def action_open_revisions(self):
        self.ensure_one()
        action = {
            'type': 'ir.actions.act_window',
            'name': u'Révisions du poste',
            'res_model': 'budget.line.revision',
            'view_type': 'form',
            'view_mode': 'tree,form',
            'domain': [('line_id', '=', self.id)],
            'context': {
                'default_line_id': self.id,
                'default_budget_id': self.crossovered_budget_id.id,
            },
            'target': 'current',
        }
        return action
