# -*- coding: utf-8 -*-
from openerp import models, fields, api
from openerp.tools import DEFAULT_SERVER_DATE_FORMAT
from openerp.exceptions import Warning
from datetime import datetime, date


class BudgetNotificationSetting(models.Model):
    _name = 'budget.notification.setting'
    _description = u"Paramètres de notifications budgétaires"

    name = fields.Char('Nom', required=True)
    receive_notif = fields.Boolean('Recevoir notifications', default=True,
                                   help=u"Si décoché, aucune notification ne sera envoyée.")
    notify_scope = fields.Selection([
        ('budget', 'Budget global'),
        ('lines', 'Postes budgétaires'),
        ('both', 'Les deux')
    ], string=u'Type de notification', default='both', required=True)

    budget_id = fields.Many2one('crossovered.budget', string='Budget ciblé', required=True,
                                help=u"Obligatoire. Paramétrage spécifique à un budget (1 paramétrage par budget).")

    recipient_partner_ids = fields.Many2many('res.partner', 'budget_notif_setting_partner_rel', 'setting_id', 'partner_id',
                                             string='Destinataires (contacts)')
    extra_emails = fields.Char(u"Autres emails (séparés par ,)")

    threshold_ids = fields.One2many('budget.notification.threshold', 'setting_id', string='Seuils')
    last_run = fields.Datetime('Dernière exécution', readonly=True)

    _sql_constraints = [
        ('uniq_setting_per_budget', 'unique(budget_id)',
         u"Un seul paramétrage de notification est autorisé par budget."),
    ]

    @api.constrains('receive_notif', 'threshold_ids', 'recipient_partner_ids', 'extra_emails', 'budget_id')
    def _check_configuration(self):
        for rec in self:
            if not rec.budget_id:
                raise Warning(u"Veuillez sélectionner un budget pour ce paramétrage.")
            if rec.receive_notif:
                if not rec.threshold_ids:
                    raise Warning(u"Ajoutez au moins un seuil pour activer les notifications.")
                recipients = rec._collect_recipients()
                if not recipients:
                    raise Warning(u"Aucun destinataire: ajoutez des contacts ou des emails.")

    @api.model
    def _today_year(self):
        return datetime.today().year

    @api.model
    def _find_year_budget(self, year):
        Budget = self.env['crossovered.budget']
        start = '%04d-01-01' % int(year)
        end = '%04d-12-31' % int(year)
        budget = Budget.search([('date_from', '<=', end), ('date_to', '>=', start),
                                ('state', 'in', ['confirm', 'validate', 'done'])], limit=1)
        if not budget:
            budget = Budget.search([('date_from', '<=', end), ('date_to', '>=', start)], limit=1)
        return budget

    def _collect_recipients(self):
        emails = []
        for p in self.recipient_partner_ids:
            if p.email:
                emails.append(p.email)
        if self.extra_emails:
            for e in self.extra_emails.replace(';', ',').split(','):
                e = (e or '').strip()
                if e:
                    emails.append(e)
        seen = set()
        unique = []
        for e in emails:
            if e not in seen:
                unique.append(e)
                seen.add(e)
        return unique

    def _compute_budget_consumption(self, budget):
        """Return dict with total_planned, total_practical, rate (0-100), remaining.
        Uses the extended compute if available; otherwise recompute.
        """
        if not budget:
            return {'total_planned': 0.0, 'total_practical': 0.0, 'rate': 0.0, 'remaining': 0.0}
        try:
            tp = getattr(budget, 'total_planned_amount', 0.0) or 0.0
            tv = getattr(budget, 'total_practical_amount', 0.0) or 0.0
            rate = getattr(budget, 'consumption_rate', 0.0) or 0.0
            rem = getattr(budget, 'remaining_amount', (tp - tv))
            if tp and (rate is None or rate == 0.0):
                rate = (abs(tv) / tp) * 100.0
            return {'total_planned': tp, 'total_practical': abs(tv), 'rate': rate, 'remaining': (tp - abs(tv))}
        except Exception:
            total_planned = 0.0
            total_practical = 0.0
            for line in budget.crossovered_budget_line:
                planned = getattr(line, 'revised_planned_amount', line.planned_amount) or 0.0
                practical = abs(line.practical_amount or 0.0)
                total_planned += planned
                total_practical += practical
            rate = (total_practical / total_planned * 100.0) if total_planned else 0.0
            return {'total_planned': total_planned, 'total_practical': total_practical, 'rate': rate, 'remaining': (total_planned - total_practical)}

    def _compute_line_consumption(self, line):
        planned = getattr(line, 'revised_planned_amount', line.planned_amount) or 0.0
        practical = abs(line.practical_amount or 0.0)
        rate = (practical / planned * 100.0) if planned else 0.0
        return planned, practical, rate

    @api.multi
    def _run_notifications(self, force=False):
        """Core routine: evaluate thresholds and send emails.
        - force=True: ignore receive_notif flag and idempotence log checks (for manual tests).
        """
        now = fields.Datetime.now()
        Log = self.env['budget.notification.log']
        Mail = self.env['mail.mail']
        ICP = self.env['ir.config_parameter']
        for setting in self:
            if not force and not setting.receive_notif:
                setting.write({'last_run': now})
                continue
            budget = setting.budget_id
            if not budget:
                setting.write({'last_run': now})
                continue

            if not setting.threshold_ids:
                setting.write({'last_run': now})
                continue

            recipients = setting._collect_recipients()
            if not recipients:
                setting.write({'last_run': now})
                continue

            budget_hits = []
            line_hits = []

            if setting.notify_scope in ('budget', 'both'):
                for th in setting.threshold_ids.filtered(lambda t: t.apply_to == 'budget'):
                    stats = setting._compute_budget_consumption(budget)
                    if (stats.get('rate') or 0.0) >= (th.percent or 0.0):
                        exists = Log.search_count([('setting_id', '=', setting.id),
                                                   ('threshold_id', '=', th.id),
                                                   ('budget_id', '=', budget.id),
                                                   ('budget_line_id', '=', False)])
                        if force or not exists:
                            budget_hits.append((th, stats))

            if setting.notify_scope in ('lines', 'both'):
                for th in setting.threshold_ids.filtered(lambda t: t.apply_to == 'line'):
                    for line in budget.crossovered_budget_line:
                        if th.budget_post_id and line.general_budget_id.id != th.budget_post_id.id:
                            continue
                        planned, practical, rate = setting._compute_line_consumption(line)
                        if rate >= (th.percent or 0.0):
                            exists = Log.search_count([('setting_id', '=', setting.id),
                                                       ('threshold_id', '=', th.id),
                                                       ('budget_id', '=', budget.id),
                                                       ('budget_line_id', '=', line.id)])
                            if force or not exists:
                                line_hits.append((th, line, planned, practical, rate))

            if not budget_hits and not line_hits:
                setting.write({'last_run': now})
                continue

            company = budget.company_id if budget else False
            currency = company and getattr(company, 'currency_id', False) or False

            def _group2(v):
                try:
                    return u"{:,.2f}".format(float(v or 0.0)).replace(',', ' ')
                except Exception:
                    return u"%s" % (v,)

            def fmt_money(v):
                val = _group2(v)
                if currency:
                    sym = currency.symbol or u''
                    pos = currency.position or 'before'
                    if pos == 'after':
                        return u"%s %s" % (val, sym)
                    else:
                        return u"%s %s" % (sym, val)
                return val

            subject = u"Notification budget — %s" % (budget.name or u"Budget")
            lines_txt = []
            if budget_hits:
                stats = budget_hits[0][1]
                th_list = u", ".join([u"%s%%" % int(th.percent) for (th, _s) in budget_hits])
                lines_txt.append(u"Budget global: seuil(s) atteint(s) (%s) — Taux: %0.2f%%, Planifié: %s, Réalisé: %s, Restant: %s" % (
                    th_list,
                    stats.get('rate') or 0.0,
                    fmt_money(stats.get('total_planned')),
                    fmt_money(stats.get('total_practical')),
                    fmt_money(stats.get('remaining')),
                ))

            if line_hits:
                lines_txt.append(u"Postes budgétaires:")
                for (th, line, planned, practical, rate) in line_hits:
                    post = line.general_budget_id
                    lines_txt.append(u" - [%s] %s — Seuil %s%% atteint — Taux: %0.2f%%, Planifié: %s, Réalisé: %s" % (
                        (post.code or u''), (post.name or u''), int(th.percent or 0.0), rate,
                        fmt_money(planned), fmt_money(practical)))

            def esc(s):
                s = s or u''
                try:
                    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                except Exception:
                    return s

            table_style = "border-collapse:collapse;width:100%;border:1px solid #e5e5e5;"
            th_style = "border:1px solid #e5e5e5;padding:6px 8px;text-align:left;background:#f7f7f7;font-weight:bold;"
            td_style = "border:1px solid #e5e5e5;padding:6px 8px;text-align:left;"
            title_style = "font-size:16px;font-weight:bold;margin:0 0 10px;"
            small_style = "color:#666;font-size:12px;"
            container_style = "font-family:Arial,Helvetica,sans-serif;font-size:13px;color:#222;"

            base_url = ICP.get_param('web.base.url', '')
            budget_url = u"%s/web#id=%s&model=crossovered.budget&view_type=form" % (base_url, budget.id)

            budget_block = u""
            if budget_hits:
                stats = budget_hits[0][1]
                th_list = u", ".join([u"%s%%" % int(th.percent) for (th, _s) in budget_hits])
                budget_block = (
                    u"<div style='margin:12px 0'>"
                    u"<div style='%s'>Budget global — seuil(s) atteint(s): %s</div>"
                    u"<table style='%s'>"
                    u"<tr>"
                    u"<th style='%s'>Taux</th><th style='%s'>Planifié</th><th style='%s'>Réalisé</th><th style='%s'>Restant</th>"
                    u"</tr>"
                    u"<tr>"
                    u"<td style='%s'>%0.2f%%</td><td style='%s'>%s</td><td style='%s'>%s</td><td style='%s'>%s</td>"
                    u"</tr>"
                    u"</table>"
                    u"<div style='margin-top:8px'><a href='%s' style='color:#1a73e8;text-decoration:none'>Voir le budget dans Odoo →</a></div>"
                    u"</div>"
                ) % (
                    title_style,
                    esc(th_list),
                    table_style,
                    th_style, th_style, th_style, th_style,
                    td_style, (stats.get('rate') or 0.0), td_style, esc(fmt_money(stats.get('total_planned'))), td_style, esc(fmt_money(stats.get('total_practical'))), td_style, esc(fmt_money(stats.get('remaining'))),
                    esc(budget_url)
                )

            lines_block = u""
            if line_hits:
                rows = []
                for (th, line, planned, practical, rate) in line_hits:
                    post = line.general_budget_id
                    line_url = u"%s/web#id=%s&model=crossovered.budget.lines&view_type=form" % (base_url, line.id)
                    rows.append(
                        u"<tr>"
                        u"<td style='%s'>%s</td>"
                        u"<td style='%s'><a href='%s' style='color:#1a73e8;text-decoration:none'>%s</a></td>"
                        u"<td style='%s'>%s%%</td>"
                        u"<td style='%s'>%0.2f%%</td>"
                        u"<td style='%s'>%s</td>"
                        u"<td style='%s'>%s</td>"
                        u"</tr>" % (
                            td_style,
                            esc(post and (post.code or u'') or u''),
                            td_style,
                            esc(line_url),
                            esc(post and (post.name or u'') or u''),
                            td_style,
                            int(th.percent or 0.0),
                            td_style,
                            rate,
                            td_style,
                            esc(fmt_money(planned)),
                            td_style,
                            esc(fmt_money(practical))
                        )
                    )
                table = (
                    u"<table style='%s'>"
                    u"<tr>"
                    u"<th style='%s'>Code Poste</th><th style='%s'>Poste</th><th style='%s'>Seuil</th><th style='%s'>Taux</th><th style='%s'>Planifié</th><th style='%s'>Réalisé</th>"
                    u"</tr>"
                    u"%s"
                    u"</table>"
                ) % (table_style, th_style, th_style, th_style, th_style, th_style, th_style, u"".join(rows))
                lines_block = u"<div style='margin:12px 0'><div style='%s'>Postes budgétaires</div>%s</div>" % (title_style, table)

            period = u"%s → %s" % (esc(budget.date_from or ''), esc(budget.date_to or ''))
            header = (
                u"<div style='%s'>"
                u"<div style='%s'>%s</div>"
                u"<div style='%s'>Budget: <strong>%s</strong> — Période: %s</div>"
                u"</div>"
            ) % (container_style, title_style, esc(subject), small_style, esc(budget.name or u''), period)

            footer = u"<div style='margin-top:12px;%s'>Cet email a été généré automatiquement par Odoo.</div>" % small_style

            body_html = header + budget_block + lines_block + footer

            body_text = u"\n".join(lines_txt) if lines_txt else esc(subject)

            mail_vals = {
                'subject': subject,
                'body_html': body_html,
                'body': body_text,
                'email_to': ','.join(recipients),
                'email_from': (company and company.email) or False,
            }
            mail = Mail.create(mail_vals)
            if mail:
                try:
                    mail.send()
                except Exception:
                    Mail.send([mail.id])

            for (th, _stats) in budget_hits:
                Log.create({
                    'setting_id': setting.id,
                    'threshold_id': th.id,
                    'budget_id': budget.id,
                    'date_notified': fields.Datetime.now(),
                })
            for (th, line, _pl, _pr, _rt) in line_hits:
                Log.create({
                    'setting_id': setting.id,
                    'threshold_id': th.id,
                    'budget_id': budget.id,
                    'budget_line_id': line.id,
                    'date_notified': fields.Datetime.now(),
                })

            setting.write({'last_run': now})

    @api.model
    def cron_check_budget_notifications(self):
        """Scheduled job: run notifications for all active settings (idempotent)."""
        settings = self.search([('receive_notif', '=', True)])
        settings._run_notifications(force=False)

    @api.multi
    def action_check_and_notify_now(self):
        """Button handler: run check and send for selected settings (forced for testing)."""
        self._run_notifications(force=True)
        return True


class BudgetNotificationThreshold(models.Model):
    _name = 'budget.notification.threshold'
    _description = u"Seuil de notification budgétaire"
    _order = 'apply_to, percent'

    name = fields.Char('Libellé', compute='_compute_name', store=False)
    setting_id = fields.Many2one('budget.notification.setting', string='Paramétrage', ondelete='cascade', required=True)
    apply_to = fields.Selection([
        ('budget', 'Budget global'),
        ('line', 'Poste budgétaire'),
    ], string='S applique à', required=True, default='budget')
    percent = fields.Float('Seuil (%)', required=True, help=u"Taux de consommation à partir duquel on notifie.")
    budget_post_id = fields.Many2one('account.budget.post', 'Poste (optionnel)',
                                     help=u"Uniquement pour les seuils de type Poste: restreindre à ce poste.")

    @api.depends('apply_to', 'percent', 'budget_post_id')
    def _compute_name(self):
        for r in self:
            if r.apply_to == 'budget':
                r.name = u"Budget ≥ %s%%" % int(r.percent or 0.0)
            else:
                if r.budget_post_id:
                    r.name = u"Poste %s ≥ %s%%" % (r.budget_post_id.code or r.budget_post_id.name or '', int(r.percent or 0.0))
                else:
                    r.name = u"Tout poste ≥ %s%%" % int(r.percent or 0.0)


class BudgetNotificationLog(models.Model):
    _name = 'budget.notification.log'
    _description = u"Journal des notifications budgétaires"
    _order = 'date_notified desc'

    setting_id = fields.Many2one('budget.notification.setting', 'Paramétrage', required=True, ondelete='cascade')
    threshold_id = fields.Many2one('budget.notification.threshold', 'Seuil', required=True, ondelete='cascade')
    budget_id = fields.Many2one('crossovered.budget', 'Budget', required=True)
    budget_line_id = fields.Many2one('crossovered.budget.lines', 'Ligne de budget')
    date_notified = fields.Datetime('Date notification', required=True, default=fields.Datetime.now)

    _sql_constraints = [
        ('uniq_once_notification',
         'unique(setting_id, threshold_id, budget_id, budget_line_id)',
         u"Cette notification a déjà été envoyée pour ce seuil."),
    ]
