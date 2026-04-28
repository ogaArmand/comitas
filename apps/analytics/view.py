# apps/web/views.py — Ajouter cette vue

class AnalyticsDashboardView(AdminOnlyMixin, View):
    """
    Dashboard des visites — admin uniquement.
    URL : /dashboard/analytics/
    """

    def get(self, request):
        from datetime import date, timedelta
        from django.db.models import Count, Q
        from django.db.models.functions import TruncDate, TruncMonth, TruncYear
        from apps.analytics.models import PageVisit

        today      = date.today()
        month_start = today.replace(day=1)
        year_start  = today.replace(month=1, day=1)

        # ── Filtres ────────────────────────────────────────────────────────────
        period    = request.GET.get('period', '30')   # 7, 30, 90, 365
        page_type = request.GET.get('type', 'all')    # all, vitrine, platform

        try:
            days = int(period)
        except ValueError:
            days = 30

        date_from = today - timedelta(days=days)

        qs = PageVisit.objects.filter(visited_at__date__gte=date_from)
        if page_type != 'all':
            qs = qs.filter(page_type=page_type)

        # ── Totaux ────────────────────────────────────────────────────────────
        total_visits   = qs.count()
        vitrine_visits = qs.filter(page_type=PageVisit.VITRINE).count()
        platform_visits = qs.filter(page_type=PageVisit.PLATFORM).count()
        unique_ips     = qs.values('ip_address').distinct().count()

        # ── Aujourd'hui ───────────────────────────────────────────────────────
        today_visits = PageVisit.objects.filter(
            visited_at__date=today
        ).count()

        # ── Ce mois ───────────────────────────────────────────────────────────
        month_visits = PageVisit.objects.filter(
            visited_at__date__gte=month_start
        ).count()

        # ── Cette année ───────────────────────────────────────────────────────
        year_visits = PageVisit.objects.filter(
            visited_at__date__gte=year_start
        ).count()

        # ── Visites par jour ─────────────────────────────────────────────────
        daily_data = list(
            qs.annotate(day=TruncDate('visited_at'))
            .values('day')
            .annotate(
                total=Count('id'),
                vitrine=Count('id', filter=Q(page_type=PageVisit.VITRINE)),
                platform=Count('id', filter=Q(page_type=PageVisit.PLATFORM)),
            )
            .order_by('day')
        )

        # ── Visites par mois (12 derniers mois) ───────────────────────────────
        monthly_data = list(
            PageVisit.objects.filter(
                visited_at__date__gte=today - timedelta(days=365)
            ).annotate(month=TruncMonth('visited_at'))
            .values('month')
            .annotate(
                total=Count('id'),
                vitrine=Count('id', filter=Q(page_type=PageVisit.VITRINE)),
                platform=Count('id', filter=Q(page_type=PageVisit.PLATFORM)),
            )
            .order_by('month')
        )

        # ── Par pays (top 15) ─────────────────────────────────────────────────
        countries = list(
            qs.filter(country_code__gt='')
            .values('country_code', 'country_name')
            .annotate(total=Count('id'))
            .order_by('-total')[:15]
        )

        # ── Pages les plus visitées ───────────────────────────────────────────
        top_pages = list(
            qs.values('path')
            .annotate(total=Count('id'))
            .order_by('-total')[:10]
        )

        # ── Utilisateurs connectés vs anonymes ────────────────────────────────
        auth_visits  = qs.filter(user__isnull=False).count()
        anon_visits  = qs.filter(user__isnull=True).count()

        # ── Dernières visites ─────────────────────────────────────────────────
        recent_visits = PageVisit.objects.select_related('user').order_by(
            '-visited_at'
        )[:20]

        import json

        ctx = {
            'today':           today,
            'period':          period,
            'page_type':       page_type,
            # Totaux
            'total_visits':    total_visits,
            'vitrine_visits':  vitrine_visits,
            'platform_visits': platform_visits,
            'unique_ips':      unique_ips,
            'today_visits':    today_visits,
            'month_visits':    month_visits,
            'year_visits':     year_visits,
            'auth_visits':     auth_visits,
            'anon_visits':     anon_visits,
            # Graphiques
            'daily_data_json':   json.dumps([
                {
                    'day':      d['day'].strftime('%d/%m'),
                    'total':    d['total'],
                    'vitrine':  d['vitrine'],
                    'platform': d['platform'],
                }
                for d in daily_data
            ]),
            'monthly_data_json': json.dumps([
                {
                    'month':    m['month'].strftime('%b %Y'),
                    'total':    m['total'],
                    'vitrine':  m['vitrine'],
                    'platform': m['platform'],
                }
                for m in monthly_data
            ]),
            # Listes
            'countries':     countries,
            'top_pages':     top_pages,
            'recent_visits': recent_visits,
        }
        return render(request, 'web/analytics/dashboard.html', ctx)


# ── URL à ajouter dans apps/web/urls.py ──────────────────────────────────────
# path('dashboard/analytics/', AnalyticsDashboardView.as_view(), name='analytics-dashboard'),
