# -*- coding: utf-8 -*-
from openerp import models, fields, api
from openerp.exceptions import Warning

from datetime import datetime, date
import base64
import io
import locale


class BudgetComparison(models.TransientModel):
	_name = 'budget.comparison'
	_description = u'Comparaison de Budget par Date et Année'

	def _default_date(self):
		return fields.Date.context_today(self)

	def _default_compare_year(self):
		try:
			d = self._default_date()
			if not d:
				d = fields.Date.today()
			y = fields.Date.from_string(d).year
			return y - 1
		except Exception:
			return date.today().year - 1

	date_reference = fields.Date('Date', required=True, default=_default_date)
	compare_year = fields.Integer("Année de comparaison", required=True, default=_default_compare_year,
								   help=u"Année à comparer, par défaut N-1 par rapport à la date choisie")

	budget_post_ids = fields.Many2many('account.budget.post', string='Postes budgétaires (filtre)')
	account_ids = fields.Many2many('account.account', 'budget_comparison_account_rel', 'comparison_id', 'account_id', string='Comptes comptables (filtre)')
	analytic_account_ids = fields.Many2many('account.analytic.account', 'budget_comparison_analytic_rel', 'comparison_id', 'analytic_id', string='Comptes analytiques (filtre)')
	rate_change_filter = fields.Selection([
		('all', 'Tous'),
		('increased', 'Taux en hausse (N > Nc)'),
		('decreased', 'Taux en baisse (N < Nc)'),
	], string='Variation du taux', default='all',
		help=u"Filtrer les postes dont le taux N a augmenté ou baissé par rapport à Nc")
	line_limit = fields.Integer('Nb lignes', default=50)
	line_offset = fields.Integer('Décalage', default=0)
	page_info = fields.Char('Page', readonly=True)
	total_items = fields.Integer('Total lignes', readonly=True)

	currency_id = fields.Many2one('res.currency', string='Devise', readonly=True, compute='_compute_currency')
	currency_symbol = fields.Char(string='Symbole Devise', readonly=True, compute='_compute_currency')

	total_planned_current = fields.Float('Planifié (année) N')
	total_practical_current = fields.Float('Réalisé (période) N')
	percent_current = fields.Float('Taux utilisé N (%)')

	total_planned_compare = fields.Float('Planifié (année) Nc')
	total_practical_compare = fields.Float('Réalisé (période) Nc')
	percent_compare = fields.Float('Taux utilisé Nc (%)')
	difference_percent = fields.Float('Écart de taux (%)', help="Différence de taux de consommation N - Nc")

	total_planned_current_fmt = fields.Char('Planifié N (formaté)', readonly=True, compute='_compute_formatted_amounts')
	total_practical_current_fmt = fields.Char('Réalisé N (formaté)', readonly=True, compute='_compute_formatted_amounts')
	total_planned_compare_fmt = fields.Char('Planifié Nc (formaté)', readonly=True, compute='_compute_formatted_amounts')
	total_practical_compare_fmt = fields.Char('Réalisé Nc (formaté)', readonly=True, compute='_compute_formatted_amounts')

	budget_current_id = fields.Many2one('crossovered.budget', 'Budget N', readonly=True)
	budget_compare_id = fields.Many2one('crossovered.budget', 'Budget Nc', readonly=True)

	line_ids = fields.One2many('budget.comparison.line', 'wizard_id', string='Détails par Poste')
	account_detail_ids = fields.One2many('budget.comparison.account.detail', 'wizard_id', string='Détails par Compte Comptable')
	analytic_detail_ids = fields.One2many('budget.comparison.analytic.detail', 'wizard_id', string='Détails par Compte Analytique')

	@api.depends('budget_current_id', 'budget_compare_id')
	def _compute_currency(self):
		"""Récupérer la devise depuis le budget ou la société"""
		for rec in self:
			budget = rec.budget_current_id or rec.budget_compare_id
			if budget and budget.company_id:
				rec.currency_id = budget.company_id.currency_id
				rec.currency_symbol = rec.currency_id.symbol or rec.currency_id.name or ''
			else:
				company = self.env.user.company_id
				rec.currency_id = company.currency_id
				rec.currency_symbol = company.currency_id.symbol or company.currency_id.name or ''

	@api.depends('total_planned_current', 'total_practical_current', 'total_planned_compare', 'total_practical_compare', 'currency_symbol')
	def _compute_formatted_amounts(self):
		"""Formater les montants au format français avec devise"""
		for rec in self:
			currency_symbol = rec.currency_symbol or ''
			rec.total_planned_current_fmt = rec._format_amount(rec.total_planned_current, currency_symbol)
			rec.total_practical_current_fmt = rec._format_amount(rec.total_practical_current, currency_symbol)
			rec.total_planned_compare_fmt = rec._format_amount(rec.total_planned_compare, currency_symbol)
			rec.total_practical_compare_fmt = rec._format_amount(rec.total_practical_compare, currency_symbol)

	def _format_amount(self, amount, currency_symbol=''):
		"""Formater un montant au format français (séparateur de milliers) avec devise"""
		try:
			formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
			if currency_symbol:
				return u'{} {}'.format(formatted, currency_symbol)
			return formatted
		except:
			return u'%.2f %s' % (amount or 0.0, currency_symbol)

	@api.onchange('date_reference', 'compare_year')
	def _onchange_inputs(self):
		if self.date_reference and self.compare_year:
			self._compute_comparison()

	@api.onchange('budget_post_ids', 'account_ids', 'analytic_account_ids', 'line_limit', 'rate_change_filter')
	def _onchange_filters(self):
		self.line_offset = 0
		if self.date_reference and self.compare_year:
			self._compute_comparison()

	@api.multi
	def action_compute(self):
		self.ensure_one()
		self._compute_comparison()
		return {
			'type': 'ir.actions.act_window',
			'res_model': self._name,
			'res_id': self.id,
			'view_type': 'form',
			'view_mode': 'form',
			'target': 'current',
		}

	@api.multi
	def _compute_comparison(self):
		for wiz in self:
			if not wiz.date_reference:
				continue

			wiz.line_ids.unlink()
			wiz.account_detail_ids.unlink()
			wiz.analytic_detail_ids.unlink()

			d_ref = fields.Date.from_string(wiz.date_reference)
			year_current = d_ref.year
			end_current = wiz._safe_date(year_current, d_ref.month, d_ref.day)
			end_compare = wiz._safe_date(wiz.compare_year, d_ref.month, d_ref.day)

			start_current = date(year_current, 1, 1)
			start_compare = date(wiz.compare_year, 1, 1)

			budget_current = wiz._find_year_budget(year_current)
			budget_compare = wiz._find_year_budget(wiz.compare_year)

			wiz.budget_current_id = budget_current and budget_current.id or False
			wiz.budget_compare_id = budget_compare and budget_compare.id or False

			agg = {}

			def add_post_value(post_id, key, value):
				if post_id not in agg:
					agg[post_id] = {
						'planned_current': 0.0,
						'practical_current': 0.0,
						'planned_compare': 0.0,
						'practical_compare': 0.0,
					}
				agg[post_id][key] += (value or 0.0)

			total_planned_current = total_practical_current = 0.0
			total_planned_compare = total_practical_compare = 0.0

			if budget_current:
				plan_by_post = wiz._planned_by_post_for_year(budget_current)
				prac_by_post = wiz._practical_by_post_for_period(budget_current, start_current, end_current)
				for post, plan in plan_by_post.items():
					add_post_value(post.id, 'planned_current', plan)
					total_planned_current += plan
				for post, prac in prac_by_post.items():
					add_post_value(post.id, 'practical_current', prac)
					total_practical_current += prac

			if budget_compare:
				plan_by_post_c = wiz._planned_by_post_for_year(budget_compare)
				prac_by_post_c = wiz._practical_by_post_for_period(budget_compare, start_compare, end_compare)
				for post, plan in plan_by_post_c.items():
					add_post_value(post.id, 'planned_compare', plan)
					total_planned_compare += plan
				for post, prac in prac_by_post_c.items():
					add_post_value(post.id, 'practical_compare', prac)
					total_practical_compare += prac

			wiz.total_planned_current = total_planned_current
			wiz.total_practical_current = total_practical_current
			wiz.percent_current = (total_practical_current / total_planned_current * 100.0) if total_planned_current else 0.0

			wiz.total_planned_compare = total_planned_compare
			wiz.total_practical_compare = total_practical_compare
			wiz.percent_compare = (total_practical_compare / total_planned_compare * 100.0) if total_planned_compare else 0.0

			wiz.difference_percent = wiz.percent_current - wiz.percent_compare

			lines_all = []
			budget_post_obj = self.env['account.budget.post']
			for post_id, vals in agg.items():
				post = budget_post_obj.browse(post_id)
				planned_current = vals['planned_current']
				practical_current = vals['practical_current']
				planned_compare = vals['planned_compare']
				practical_compare = vals['practical_compare']
				percent_current = (practical_current / planned_current * 100.0) if planned_current else 0.0
				percent_compare = (practical_compare / planned_compare * 100.0) if planned_compare else 0.0
				difference_percent = percent_current - percent_compare
				lines_all.append((post, {
					'budget_post_id': post.id,
					'planned_current': planned_current,
					'practical_current': practical_current,
					'percent_current': percent_current,
					'planned_compare': planned_compare,
					'practical_compare': practical_compare,
					'percent_compare': percent_compare,
					'difference_percent': difference_percent,
				}))


			if wiz.budget_post_ids:
				lines_all = [t for t in lines_all if t[0].id in wiz.budget_post_ids.ids]

			if wiz.rate_change_filter == 'increased':
				lines_all = [t for t in lines_all if (t[1].get('difference_percent') or 0.0) > 0.0]
			elif wiz.rate_change_filter == 'decreased':
				lines_all = [t for t in lines_all if (t[1].get('difference_percent') or 0.0) < 0.0]

			lines_all.sort(key=lambda t: abs(t[1].get('practical_current') or 0.0), reverse=True)

			total = len(lines_all)
			start = max(wiz.line_offset or 0, 0)
			limit = max(wiz.line_limit or 50, 1)
			page_slice = lines_all[start:start + limit]

			lines_vals = [(0, 0, vals) for (_post, vals) in page_slice]
			wiz.line_ids = lines_vals
			wiz.total_items = total
			if total:
				wiz.page_info = u"%d–%d / %d" % (min(start + 1, total), min(start + limit, total), total)
			else:
				wiz.page_info = u"0 / 0"
			
			wiz._compute_account_details(budget_current, budget_compare, start_current, end_current, start_compare, end_compare)
			wiz._compute_analytic_details(budget_current, budget_compare, start_current, end_current, start_compare, end_compare)

	@api.multi
	def action_prev(self):
		for wiz in self:
			new_offset = max((wiz.line_offset or 0) - max(wiz.line_limit or 50, 1), 0)
			wiz.write({'line_offset': new_offset})
			wiz._compute_comparison()
		return True

	@api.multi
	def action_next(self):
		for wiz in self:
			new_offset = (wiz.line_offset or 0) + max(wiz.line_limit or 50, 1)
			wiz.write({'line_offset': new_offset})
			wiz._compute_comparison()
		return True

	@api.multi
	def export_comparison_to_excel(self):
		"""Exporter la comparaison N vs Nc en Excel (toutes les lignes, ignore la pagination)."""
		self.ensure_one()
		try:
			import xlsxwriter
		except ImportError:
			raise Exception("Le module Python 'xlsxwriter' doit être installé sur le serveur.")

		if not self.date_reference:
			raise Warning(u"Veuillez renseigner une date de référence avant l'export.")

		d_ref = fields.Date.from_string(self.date_reference)
		year_current = d_ref.year
		end_current = self._safe_date(year_current, d_ref.month, d_ref.day)
		end_compare = self._safe_date(self.compare_year, d_ref.month, d_ref.day)

		start_current = date(year_current, 1, 1)
		start_compare = date(self.compare_year, 1, 1)

		budget_current = self._find_year_budget(year_current)
		budget_compare = self._find_year_budget(self.compare_year)

		agg = {}

		def add_post_value(post_id, key, value):
			if post_id not in agg:
				agg[post_id] = {
					'planned_current': 0.0,
					'practical_current': 0.0,
					'planned_compare': 0.0,
					'practical_compare': 0.0,
				}
			agg[post_id][key] += (value or 0.0)

		total_planned_current = total_practical_current = 0.0
		total_planned_compare = total_practical_compare = 0.0

		if budget_current:
			plan_by_post = self._planned_by_post_for_year(budget_current)
			prac_by_post = self._practical_by_post_for_period(budget_current, start_current, end_current)
			for post, plan in plan_by_post.items():
				add_post_value(post.id, 'planned_current', plan)
				total_planned_current += plan
			for post, prac in prac_by_post.items():
				add_post_value(post.id, 'practical_current', prac)
				total_practical_current += prac

		if budget_compare:
			plan_by_post_c = self._planned_by_post_for_year(budget_compare)
			prac_by_post_c = self._practical_by_post_for_period(budget_compare, start_compare, end_compare)
			for post, plan in plan_by_post_c.items():
				add_post_value(post.id, 'planned_compare', plan)
				total_planned_compare += plan
			for post, prac in prac_by_post_c.items():
				add_post_value(post.id, 'practical_compare', prac)
				total_practical_compare += prac

		percent_current = (total_practical_current / total_planned_current * 100.0) if total_planned_current else 0.0
		percent_compare = (total_practical_compare / total_planned_compare * 100.0) if total_planned_compare else 0.0
		difference_percent = percent_current - percent_compare

		BudgetPost = self.env['account.budget.post']
		lines_all = []
		for post_id, vals in agg.items():
			if self.budget_post_ids and post_id not in self.budget_post_ids.ids:
				continue
			post = BudgetPost.browse(post_id)
			planned_current = vals['planned_current']
			practical_current = vals['practical_current']
			planned_compare = vals['planned_compare']
			practical_compare = vals['practical_compare']
			percent_c = (practical_current / planned_current * 100.0) if planned_current else 0.0
			percent_cmp = (practical_compare / planned_compare * 100.0) if planned_compare else 0.0
			lines_all.append({
				'post': post,
				'planned_current': planned_current,
				'practical_current': practical_current,
				'percent_current': percent_c,
				'planned_compare': planned_compare,
				'practical_compare': practical_compare,
				'percent_compare': percent_cmp,
				'difference_percent': percent_c - percent_cmp,
			})

		lines_all.sort(key=lambda d: abs(d.get('practical_current') or 0.0), reverse=True)

		if self.rate_change_filter == 'increased':
			lines_all = [d for d in lines_all if (d.get('difference_percent') or 0.0) > 0.0]
		elif self.rate_change_filter == 'decreased':
			lines_all = [d for d in lines_all if (d.get('difference_percent') or 0.0) < 0.0]

		output = io.BytesIO()
		workbook = xlsxwriter.Workbook(output, {'in_memory': True})

		fmt_title = workbook.add_format({'bold': True, 'font_size': 14})
		fmt_bold = workbook.add_format({'bold': True})
		fmt_num = workbook.add_format({'num_format': '#,##0.00'})
		fmt_int = workbook.add_format({'num_format': '#,##0'})
		fmt_pct = workbook.add_format({'num_format': u'0.00%'})

		ws0 = workbook.add_worksheet(u'Résumé')
		ws0.write(0, 0, u"Comparaison budgétaire", fmt_title)
		row = 2
		ws0.write(row, 0, u'Date de référence', fmt_bold); ws0.write(row, 1, self.date_reference or u'-'); row += 1
		ws0.write(row, 0, u'Année N', fmt_bold); ws0.write_number(row, 1, year_current); row += 1
		ws0.write(row, 0, u'Année Nc', fmt_bold); ws0.write_number(row, 1, self.compare_year); row += 2
		ws0.write(row, 0, u'Total Planifié N', fmt_bold); ws0.write_number(row, 1, total_planned_current or 0.0, fmt_num); row += 1
		ws0.write(row, 0, u'Total Réalisé N', fmt_bold); ws0.write_number(row, 1, total_practical_current or 0.0, fmt_num); row += 1
		ws0.write(row, 0, u'Taux N (%)', fmt_bold); ws0.write_number(row, 1, percent_current or 0.0, fmt_num); row += 1
		row += 1
		ws0.write(row, 0, u'Total Planifié Nc', fmt_bold); ws0.write_number(row, 1, total_planned_compare or 0.0, fmt_num); row += 1
		ws0.write(row, 0, u'Total Réalisé Nc', fmt_bold); ws0.write_number(row, 1, total_practical_compare or 0.0, fmt_num); row += 1
		ws0.write(row, 0, u'Taux Nc (%)', fmt_bold); ws0.write_number(row, 1, percent_compare or 0.0, fmt_num); row += 1
		row += 1
		ws0.write(row, 0, u'Écart de taux (N - Nc) (%)', fmt_bold); ws0.write_number(row, 1, difference_percent or 0.0, fmt_num)
		ws0.set_column(0, 0, 32)
		ws0.set_column(1, 1, 22)

		ws1 = workbook.add_worksheet(u"Détails par Poste")
		headers = [
			u'Code Poste', u'Poste Budgétaire',
			u'Planifié N', u'Réalisé N', u'Taux N (%)',
			u'Planifié Nc', u'Réalisé Nc', u'Taux Nc (%)', u'Écart de taux (%)'
		]
		for col, head in enumerate(headers):
			ws1.write(0, col, head, fmt_bold)
		row = 1
		for line in lines_all:
			post = line['post']
			code = (post.code or u'') if post else u''
			name = (post.name or u'') if post else u''
			ws1.write(row, 0, code)
			ws1.write(row, 1, name)
			ws1.write_number(row, 2, line.get('planned_current', 0.0), fmt_num)
			ws1.write_number(row, 3, line.get('practical_current', 0.0), fmt_num)
			ws1.write_number(row, 4, line.get('percent_current', 0.0) or 0.0, fmt_num)
			ws1.write_number(row, 5, line.get('planned_compare', 0.0), fmt_num)
			ws1.write_number(row, 6, line.get('practical_compare', 0.0), fmt_num)
			ws1.write_number(row, 7, line.get('percent_compare', 0.0) or 0.0, fmt_num)
			ws1.write_number(row, 8, line.get('difference_percent', 0.0) or 0.0, fmt_num)
			row += 1

		ws1.set_column(0, 0, 14)
		ws1.set_column(1, 1, 34)
		ws1.set_column(2, 8, 18)

		ws2 = workbook.add_worksheet(u"Comptes Comptables")
		headers2 = [
			u'Code Poste', u'Nom Poste', u'Code Compte', u'Nom Compte',
			u'Réalisé N', u'Réalisé Nc', u'Écart Montant', u'Écart %'
		]
		for col, head in enumerate(headers2):
			ws2.write(0, col, head, fmt_bold)
		
		self._compute_account_details(budget_current, budget_compare, start_current, end_current, start_compare, end_compare)
		row = 1
		for detail in self.account_detail_ids:
			ws2.write(row, 0, detail.budget_post_code or '')
			ws2.write(row, 1, detail.budget_post_name or '')
			ws2.write(row, 2, detail.account_code or '')
			ws2.write(row, 3, detail.account_name or '')
			ws2.write_number(row, 4, detail.practical_current or 0.0, fmt_num)
			ws2.write_number(row, 5, detail.practical_compare or 0.0, fmt_num)
			ws2.write_number(row, 6, detail.difference_amount or 0.0, fmt_num)
			ws2.write_number(row, 7, detail.difference_percent or 0.0, fmt_num)
			row += 1
		
		ws2.set_column(0, 0, 12)
		ws2.set_column(1, 1, 30)
		ws2.set_column(2, 2, 14)
		ws2.set_column(3, 3, 35)
		ws2.set_column(4, 7, 18)

		ws3 = workbook.add_worksheet(u"Comptes Analytiques")
		headers3 = [
			u'Code Poste', u'Nom Poste', u'Code Analytique', u'Nom Analytique',
			u'Réalisé N', u'Réalisé Nc', u'Écart Montant', u'Écart %'
		]
		for col, head in enumerate(headers3):
			ws3.write(0, col, head, fmt_bold)
		
		self._compute_analytic_details(budget_current, budget_compare, start_current, end_current, start_compare, end_compare)
		row = 1
		for detail in self.analytic_detail_ids:
			ws3.write(row, 0, detail.budget_post_code or '')
			ws3.write(row, 1, detail.budget_post_name or '')
			ws3.write(row, 2, detail.analytic_account_code or '')
			ws3.write(row, 3, detail.analytic_account_name or '')
			ws3.write_number(row, 4, detail.practical_current or 0.0, fmt_num)
			ws3.write_number(row, 5, detail.practical_compare or 0.0, fmt_num)
			ws3.write_number(row, 6, detail.difference_amount or 0.0, fmt_num)
			ws3.write_number(row, 7, detail.difference_percent or 0.0, fmt_num)
			row += 1
		
		ws3.set_column(0, 0, 12)
		ws3.set_column(1, 1, 30)
		ws3.set_column(2, 2, 14)
		ws3.set_column(3, 3, 35)
		ws3.set_column(4, 7, 18)

		workbook.close()
		output.seek(0)
		file_data = output.read()
		output.close()

		file_name = 'comparaison_budget_%s_vs_%s_%s.xlsx' % (year_current, self.compare_year, self.date_reference)
		attachment = self.env['ir.attachment'].create({
			'name': file_name,
			'datas': base64.b64encode(file_data),
			'datas_fname': file_name,
			'res_model': self._name,
			'res_id': self.id,
			'type': 'binary',
			'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
		})

		url = '/web/binary/saveas?model=ir.attachment&field=datas&id=%s&filename_field=datas_fname' % attachment.id
		return {
			'type': 'ir.actions.act_url',
			'url': url,
			'target': 'new',  
		}

	# Helpers
	def _safe_date(self, y, m, d):
		try:
			return date(int(y), int(m), int(d))
		except Exception:
			# Handle 29 Feb on non-leap years fallback to 28
			if int(m) == 2 and int(d) >= 29:
				return date(int(y), 2, 28)
			# As a last resort, clamp within month
			return date(int(y), int(m), min(int(d), 28))

	def _find_year_budget(self, year):
		Budget = self.env['crossovered.budget']
		start = '%04d-01-01' % int(year)
		end = '%04d-12-31' % int(year)
		return Budget.search([('date_from', '<=', end), ('date_to', '>=', start)], limit=1)

	def _planned_by_post_for_year(self, budget):
		"""Return dict: {account.budget.post: planned_amount_for_full_year} summing planned amounts of lines in the budget."""
		res = {}
		for line in budget.crossovered_budget_line:
			post = line.general_budget_id
			if not post:
				continue
			amount = (getattr(line, 'revised_planned_amount', line.planned_amount) or 0.0)
			res[post] = res.get(post, 0.0) + amount
		return res

	def _expand_accounts(self, account_ids):
		if not account_ids:
			return []
		acc_obj = self.pool.get('account.account')
		acc_ids = acc_obj._get_children_and_consol(self._cr, self._uid, account_ids, context=self._context)
		return acc_ids or account_ids

	def _practical_by_post_for_period(self, budget, start_date, end_date):
		"""Return dict: {account.budget.post: abs(sum(amount))} using grouped queries on account.move.line.
		We consider debit/credit on accounts linked to each post within the period.
		Applique les filtres de comptes comptables et analytiques si définis.
		"""
		res = {}
		sd = start_date if isinstance(start_date, date) else fields.Date.from_string(start_date)
		ed = end_date if isinstance(end_date, date) else fields.Date.from_string(end_date)
		if ed < sd:
			return res

		filtered_account_ids = None
		if self.account_ids:
			filtered_account_ids = set(self._expand_accounts(self.account_ids.ids))

		post_accounts = {}
		for line in budget.crossovered_budget_line:
			post = line.general_budget_id
			if not post:
				continue
			
			if self.budget_post_ids and post.id not in self.budget_post_ids.ids:
				continue
				
			acc_ids = [a.id for a in post.account_ids]
			acc_ids = self._expand_accounts(acc_ids)
			
			if filtered_account_ids:
				acc_ids = [acc_id for acc_id in acc_ids if acc_id in filtered_account_ids]
			
			if not acc_ids:
				continue
			post_accounts.setdefault(post.id, set()).update(acc_ids)

		if not post_accounts:
			return res

		all_acc_ids = set()
		for s in post_accounts.values():
			all_acc_ids.update(s)
		
		# Utiliser une logique hybride :
		# - Périodes complètes avant la date de fin : utiliser period_id
		# - Période en cours contenant la date de fin : utiliser la date réelle
		cr = self.env.cr
		str_start = fields.Date.to_string(sd)
		str_end = fields.Date.to_string(ed)
		
		if self.analytic_account_ids:
			sql = """
				SELECT aal.general_account_id, SUM(aal.amount) AS total
				FROM account_analytic_line aal
				LEFT JOIN account_move_line aml ON aal.move_id = aml.id
				LEFT JOIN account_period ap ON aml.period_id = ap.id
				WHERE aal.general_account_id = ANY(%s)
				  AND aal.account_id = ANY(%s)
				  AND ap.date_start >= %s
				  AND (
					-- Périodes complètement closes avant la date de référence
					ap.date_stop < %s
					OR
					-- Période en cours : la période chevauche la date de fin, on filtre par date
					(ap.date_start <= %s AND ap.date_stop >= %s AND aal.date <= %s)
				  )
				GROUP BY aal.general_account_id
			"""
			cr.execute(sql, (list(all_acc_ids), self.analytic_account_ids.ids, 
						   str_start, str_end, str_end, str_end, str_end))
		else:
			sql = """
				SELECT aal.general_account_id, SUM(aal.amount) AS total
				FROM account_analytic_line aal
				LEFT JOIN account_move_line aml ON aal.move_id = aml.id
				LEFT JOIN account_period ap ON aml.period_id = ap.id
				WHERE aal.general_account_id = ANY(%s)
				  AND ap.date_start >= %s
				  AND (
					-- Périodes complètement closes avant la date de référence
					ap.date_stop < %s
					OR
					-- Période en cours : la période chevauche la date de fin, on filtre par date
					(ap.date_start <= %s AND ap.date_stop >= %s AND aal.date <= %s)
				  )
				GROUP BY aal.general_account_id
			"""
			cr.execute(sql, (list(all_acc_ids), str_start, str_end, str_end, str_end, str_end))
		
		rows = cr.fetchall() or []
		amount_by_account = {}
		for acc_id, total in rows:
			if acc_id:
				amount_by_account[acc_id] = (total or 0.0)

		Post = self.env['account.budget.post']
		for post_id, acc_ids in post_accounts.items():
			post_sum = sum([amount_by_account.get(acc_id, 0.0) for acc_id in acc_ids])
			res[Post.browse(post_id)] = abs(post_sum)
		return res

	def _compute_account_details(self, budget_current, budget_compare, start_current, end_current, start_compare, end_compare):
		"""Calcule les détails par comptes comptables pour la comparaison - OPTIMISÉ"""
		account_details = {}
		
		def get_post_account_mapping(budget):
			post_accounts = {}
			if not budget:
				return post_accounts
			
			for line in budget.crossovered_budget_line:
				post = line.general_budget_id
				if not post or not post.account_ids:
					continue
				
				if self.budget_post_ids and post.id not in self.budget_post_ids.ids:
					continue
				
				if post.id not in post_accounts:
					post_accounts[post.id] = {'post': post, 'accounts': []}
				
				for account in post.account_ids:
					post_accounts[post.id]['accounts'].append(account)
			
			return post_accounts
		
		def process_budget(budget, start_date, end_date, is_current=True):
			post_accounts = get_post_account_mapping(budget)
			if not post_accounts:
				return
			
			account_to_posts = {}
			all_account_ids = set()
			
			filtered_account_ids = None
			if self.account_ids:
				filtered_account_ids = set(self._expand_accounts(self.account_ids.ids))
			
			for post_id, data in post_accounts.items():
				for account in data['accounts']:
					acc_ids = self._expand_accounts([account.id])
					
					if filtered_account_ids:
						acc_ids = [acc_id for acc_id in acc_ids if acc_id in filtered_account_ids]
						if not acc_ids:
							continue
					
					all_account_ids.update(acc_ids)
					for acc_id in acc_ids:
						if acc_id not in account_to_posts:
							account_to_posts[acc_id] = []
						account_to_posts[acc_id].append((post_id, account.id))
			
			if not all_account_ids:
				return
			
			domain = [
				('general_account_id', 'in', list(all_account_ids)),
				('date', '>=', fields.Date.to_string(start_date)),
				('date', '<=', fields.Date.to_string(end_date)),
			]
			
			aal = self.env['account.analytic.line']
			rg = aal.read_group(domain, ['amount', 'general_account_id'], ['general_account_id'])
			
			for r in rg:
				general_acc = r.get('general_account_id')
				if not general_acc:
					continue
				
				acc_id = general_acc[0]
				amount = abs(r.get('amount', 0.0) or 0.0)
				
				for post_id, account_id in account_to_posts.get(acc_id, []):
					key = (post_id, account_id)
					if key not in account_details:
						account_details[key] = {
							'wizard_id': self.id,
							'budget_post_id': post_id,
							'account_id': account_id,
							'practical_current': 0.0,
							'practical_compare': 0.0,
						}
					
					if is_current:
						account_details[key]['practical_current'] += amount
					else:
						account_details[key]['practical_compare'] += amount
		
		process_budget(budget_current, start_current, end_current, is_current=True)
		process_budget(budget_compare, start_compare, end_compare, is_current=False)
		
		all_account_ids = set([key[1] for key in account_details.keys()])
		all_post_ids = set([key[0] for key in account_details.keys()])
		
		accounts_data = {}
		posts_data = {}
		
		if all_account_ids:
			accounts = self.env['account.account'].browse(list(all_account_ids))
			for account in accounts:
				accounts_data[account.id] = {'code': account.code or '', 'name': account.name or ''}
		
		if all_post_ids:
			posts = self.env['account.budget.post'].browse(list(all_post_ids))
			for post in posts:
				posts_data[post.id] = {'code': post.code or '', 'name': post.name or ''}
		
		detail_vals = []
		for (post_id, account_id), vals in account_details.items():
			practical_current = vals['practical_current']
			practical_compare = vals['practical_compare']
			
			if practical_current == 0.0 and practical_compare == 0.0:
				continue
			
			diff = practical_current - practical_compare
			diff_percent = ((practical_current - practical_compare) / practical_compare * 100.0) if practical_compare else 0.0
			
			post_info = posts_data.get(post_id, {'code': '', 'name': ''})
			account_info = accounts_data.get(account_id, {'code': '', 'name': ''})
			
			vals['budget_post_code'] = post_info['code']
			vals['budget_post_name'] = post_info['name']
			vals['account_code'] = account_info['code']
			vals['account_name'] = account_info['name']
			vals['difference_amount'] = diff
			vals['difference_percent'] = diff_percent
			detail_vals.append((0, 0, vals))
		
		self.account_detail_ids = detail_vals

	def _compute_analytic_details(self, budget_current, budget_compare, start_current, end_current, start_compare, end_compare):
		"""Calcule les détails par comptes analytiques pour la comparaison - OPTIMISÉ"""
		analytic_details = {}
		
		def get_post_account_mapping(budget):
			post_accounts = {}
			if not budget:
				return post_accounts
			
			for line in budget.crossovered_budget_line:
				post = line.general_budget_id
				if not post or not post.account_ids:
					continue
				
				if self.budget_post_ids and post.id not in self.budget_post_ids.ids:
					continue
				
				acc_ids = [a.id for a in post.account_ids]
				acc_ids = self._expand_accounts(acc_ids)
				
				if not acc_ids:
					continue
				
				if post.id not in post_accounts:
					post_accounts[post.id] = {'post': post, 'account_ids': set()}
				
				post_accounts[post.id]['account_ids'].update(acc_ids)
			
			return post_accounts
		
		def process_budget(budget, start_date, end_date, is_current=True):
			post_accounts = get_post_account_mapping(budget)
			if not post_accounts:
				return
			
			all_account_ids = set()
			account_to_posts = {}
			
			filtered_account_ids = None
			if self.account_ids:
				filtered_account_ids = set(self._expand_accounts(self.account_ids.ids))
			
			for post_id, data in post_accounts.items():
				acc_ids = data['account_ids']
				
				if filtered_account_ids:
					acc_ids = [acc_id for acc_id in acc_ids if acc_id in filtered_account_ids]
					if not acc_ids:
						continue
				
				all_account_ids.update(acc_ids)
				for acc_id in acc_ids:
					if acc_id not in account_to_posts:
						account_to_posts[acc_id] = []
					account_to_posts[acc_id].append(post_id)
			
			if not all_account_ids:
				return
			
			domain = [
				('general_account_id', 'in', list(all_account_ids)),
				('date', '>=', fields.Date.to_string(start_date)),
				('date', '<=', fields.Date.to_string(end_date)),
				('account_id', '!=', False), 
			]
			
			if self.analytic_account_ids:
				domain.append(('account_id', 'in', self.analytic_account_ids.ids))
			
			aal = self.env['account.analytic.line']
			rg = aal.read_group(domain, ['amount', 'general_account_id', 'account_id'], 
			                    ['general_account_id', 'account_id'], lazy=False)
			
			for r in rg:
				general_acc = r.get('general_account_id')
				analytic_acc = r.get('account_id')
				
				if not general_acc or not analytic_acc:
					continue
				
				general_acc_id = general_acc[0]
				analytic_acc_id = analytic_acc[0]
				amount = abs(r.get('amount', 0.0) or 0.0)
				
				for post_id in account_to_posts.get(general_acc_id, []):
					key = (post_id, analytic_acc_id)
					if key not in analytic_details:
						analytic_details[key] = {
							'wizard_id': self.id,
							'budget_post_id': post_id,
							'analytic_account_id': analytic_acc_id,
							'practical_current': 0.0,
							'practical_compare': 0.0,
						}
					
					if is_current:
						analytic_details[key]['practical_current'] += amount
					else:
						analytic_details[key]['practical_compare'] += amount
		
		process_budget(budget_current, start_current, end_current, is_current=True)
		process_budget(budget_compare, start_compare, end_compare, is_current=False)
		
		all_analytic_ids = set([key[1] for key in analytic_details.keys()])
		all_post_ids = set([key[0] for key in analytic_details.keys()])
		
		analytics_data = {}
		posts_data = {}
		
		if all_analytic_ids:
			analytics = self.env['account.analytic.account'].browse(list(all_analytic_ids))
			for analytic in analytics:
				analytics_data[analytic.id] = {'code': analytic.code or '', 'name': analytic.name or ''}
		
		if all_post_ids:
			posts = self.env['account.budget.post'].browse(list(all_post_ids))
			for post in posts:
				posts_data[post.id] = {'code': post.code or '', 'name': post.name or ''}
		
		detail_vals = []
		for (post_id, analytic_id), vals in analytic_details.items():
			practical_current = vals['practical_current']
			practical_compare = vals['practical_compare']
			
			if practical_current == 0.0 and practical_compare == 0.0:
				continue
			
			diff = practical_current - practical_compare
			diff_percent = ((practical_current - practical_compare) / practical_compare * 100.0) if practical_compare else 0.0
			
			# OPTIMISATION: Utiliser les données pré-chargées
			post_info = posts_data.get(post_id, {'code': '', 'name': ''})
			analytic_info = analytics_data.get(analytic_id, {'code': '', 'name': ''})
			
			vals['budget_post_code'] = post_info['code']
			vals['budget_post_name'] = post_info['name']
			vals['analytic_account_code'] = analytic_info['code']
			vals['analytic_account_name'] = analytic_info['name']
			vals['difference_amount'] = diff
			vals['difference_percent'] = diff_percent
			detail_vals.append((0, 0, vals))
		
		self.analytic_detail_ids = detail_vals



class BudgetComparisonLine(models.TransientModel):
	_name = 'budget.comparison.line'
	_description = u'Détail Comparaison par Poste'

	wizard_id = fields.Many2one('budget.comparison', string='Wizard', ondelete='cascade')
	budget_post_id = fields.Many2one('account.budget.post', string='Poste budgétaire', required=True)
	budget_post_code = fields.Char(string='Code Poste', related='budget_post_id.code', store=True, readonly=True)

	planned_current = fields.Float('Planifié N')
	practical_current = fields.Float('Réalisé N')
	percent_current = fields.Float('Taux N (%)')

	planned_compare = fields.Float('Planifié Nc')
	practical_compare = fields.Float('Réalisé Nc')
	percent_compare = fields.Float('Taux Nc (%)')
	difference_percent = fields.Float('Écart de taux (%)', help="Différence de taux de consommation N - Nc")

	currency_symbol = fields.Char(string='Symbole Devise', related='wizard_id.currency_symbol', readonly=True)
	planned_current_fmt = fields.Char('Planifié N (formaté)', compute='_compute_formatted_amounts', readonly=True)
	practical_current_fmt = fields.Char('Réalisé N (formaté)', compute='_compute_formatted_amounts', readonly=True)
	planned_compare_fmt = fields.Char('Planifié Nc (formaté)', compute='_compute_formatted_amounts', readonly=True)
	practical_compare_fmt = fields.Char('Réalisé Nc (formaté)', compute='_compute_formatted_amounts', readonly=True)

	@api.depends('planned_current', 'practical_current', 'planned_compare', 'practical_compare', 'currency_symbol')
	def _compute_formatted_amounts(self):
		"""Formater les montants au format français avec devise"""
		for rec in self:
			currency_symbol = rec.currency_symbol or ''
			rec.planned_current_fmt = rec._format_amount(rec.planned_current, currency_symbol)
			rec.practical_current_fmt = rec._format_amount(rec.practical_current, currency_symbol)
			rec.planned_compare_fmt = rec._format_amount(rec.planned_compare, currency_symbol)
			rec.practical_compare_fmt = rec._format_amount(rec.practical_compare, currency_symbol)

	def _format_amount(self, amount, currency_symbol=''):
		"""Formater un montant au format français (séparateur de milliers) avec devise"""
		try:
			formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
			if currency_symbol:
				return u'{} {}'.format(formatted, currency_symbol)
			return formatted
		except:
			return u'%.2f %s' % (amount or 0.0, currency_symbol)


class BudgetComparisonAccountDetail(models.TransientModel):
	_name = 'budget.comparison.account.detail'
	_description = u'Détail Comparaison par Compte Comptable'

	wizard_id = fields.Many2one('budget.comparison', string='Wizard', ondelete='cascade')
	budget_post_id = fields.Many2one('account.budget.post', string='Poste budgétaire', required=True)
	budget_post_code = fields.Char('Code Poste', readonly=True)
	budget_post_name = fields.Char('Nom Poste', readonly=True)
	
	account_id = fields.Many2one('account.account', 'Compte Comptable', required=True)
	account_code = fields.Char('Code Compte', readonly=True)
	account_name = fields.Char('Nom Compte', readonly=True)
	
	practical_current = fields.Float('Réalisé N')
	practical_compare = fields.Float('Réalisé Nc')
	difference_amount = fields.Float('Écart montant (N - Nc)')
	difference_percent = fields.Float('Écart (%)', help="(N - Nc) / Nc * 100")

	currency_symbol = fields.Char(string='Symbole Devise', related='wizard_id.currency_symbol', readonly=True)
	practical_current_fmt = fields.Char('Réalisé N (formaté)', compute='_compute_formatted_amounts', readonly=True)
	practical_compare_fmt = fields.Char('Réalisé Nc (formaté)', compute='_compute_formatted_amounts', readonly=True)
	difference_amount_fmt = fields.Char('Écart montant (formaté)', compute='_compute_formatted_amounts', readonly=True)

	@api.depends('practical_current', 'practical_compare', 'difference_amount', 'currency_symbol')
	def _compute_formatted_amounts(self):
		"""Formater les montants au format français avec devise"""
		for rec in self:
			currency_symbol = rec.currency_symbol or ''
			rec.practical_current_fmt = rec._format_amount(rec.practical_current, currency_symbol)
			rec.practical_compare_fmt = rec._format_amount(rec.practical_compare, currency_symbol)
			rec.difference_amount_fmt = rec._format_amount(rec.difference_amount, currency_symbol)

	def _format_amount(self, amount, currency_symbol=''):
		"""Formater un montant au format français (séparateur de milliers) avec devise"""
		try:
			formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
			if currency_symbol:
				return u'{} {}'.format(formatted, currency_symbol)
			return formatted
		except:
			return u'%.2f %s' % (amount or 0.0, currency_symbol)


class BudgetComparisonAnalyticDetail(models.TransientModel):
	_name = 'budget.comparison.analytic.detail'
	_description = u'Détail Comparaison par Compte Analytique'

	wizard_id = fields.Many2one('budget.comparison', string='Wizard', ondelete='cascade')
	budget_post_id = fields.Many2one('account.budget.post', string='Poste budgétaire', required=True)
	budget_post_code = fields.Char('Code Poste', readonly=True)
	budget_post_name = fields.Char('Nom Poste', readonly=True)
	
	analytic_account_id = fields.Many2one('account.analytic.account', 'Compte Analytique', required=True)
	analytic_account_code = fields.Char('Code Analytique', readonly=True)
	analytic_account_name = fields.Char('Nom Analytique', readonly=True)
	
	practical_current = fields.Float('Réalisé N')
	practical_compare = fields.Float('Réalisé Nc')
	difference_amount = fields.Float('Écart montant (N - Nc)')
	difference_percent = fields.Float('Écart (%)', help="(N - Nc) / Nc * 100")

	currency_symbol = fields.Char(string='Symbole Devise', related='wizard_id.currency_symbol', readonly=True)
	practical_current_fmt = fields.Char('Réalisé N (formaté)', compute='_compute_formatted_amounts', readonly=True)
	practical_compare_fmt = fields.Char('Réalisé Nc (formaté)', compute='_compute_formatted_amounts', readonly=True)
	difference_amount_fmt = fields.Char('Écart montant (formaté)', compute='_compute_formatted_amounts', readonly=True)

	@api.depends('practical_current', 'practical_compare', 'difference_amount', 'currency_symbol')
	def _compute_formatted_amounts(self):
		"""Formater les montants au format français avec devise"""
		for rec in self:
			currency_symbol = rec.currency_symbol or ''
			rec.practical_current_fmt = rec._format_amount(rec.practical_current, currency_symbol)
			rec.practical_compare_fmt = rec._format_amount(rec.practical_compare, currency_symbol)
			rec.difference_amount_fmt = rec._format_amount(rec.difference_amount, currency_symbol)

	def _format_amount(self, amount, currency_symbol=''):
		"""Formater un montant au format français (séparateur de milliers) avec devise"""
		try:
			formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
			if currency_symbol:
				return u'{} {}'.format(formatted, currency_symbol)
			return formatted
		except:
			return u'%.2f %s' % (amount or 0.0, currency_symbol)
