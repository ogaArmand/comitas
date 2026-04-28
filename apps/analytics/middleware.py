# apps/analytics/middleware.py

import re
import threading
import requests
from django.utils import timezone
from django.conf import settings

# ── Patterns de bots à exclure ────────────────────────────────────────────────
BOT_PATTERNS = re.compile(
    r'(bot|crawl|spider|slurp|yahoo|baidu|bing|google|facebook|twitter|'
    r'linkedinbot|whatsapp|telegram|curl|wget|python-requests|postman)',
    re.IGNORECASE
)

# ── Paths à ignorer ───────────────────────────────────────────────────────────
EXCLUDED_PATHS = re.compile(
    r'^/(static|media|favicon|admin|__debug__|api/tracking)/'
)


def _is_bot(user_agent: str) -> bool:
    return bool(BOT_PATTERNS.search(user_agent))


def _get_client_ip(request) -> str:
    x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded:
        return x_forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '')


def _resolve_geo_async(visit_id: str, ip: str):
    """Résout le pays via ipapi.co dans un thread séparé pour ne pas bloquer."""
    def _fetch():
        try:
            # ipapi.co — gratuit jusqu'à 1000 req/jour sans clé API
            url = f'https://ipapi.co/{ip}/json/'
            resp = requests.get(url, timeout=3)
            if resp.status_code == 200:
                data = resp.json()
                from apps.analytics.models import PageVisit
                PageVisit.objects.filter(pk=visit_id).update(
                    country_code = data.get('country_code', '')[:5],
                    country_name = data.get('country_name', '')[:100],
                    city         = data.get('city', '')[:100],
                    region       = data.get('region', '')[:100],
                    geo_resolved = True,
                )
        except Exception:
            pass  # Silencieux — la géo est optionnelle

    t = threading.Thread(target=_fetch, daemon=True)
    t.start()


class VisitTrackingMiddleware:
    """
    Enregistre chaque visite de page (vitrine + plateforme).
    Ajouter dans settings.MIDDLEWARE après SessionMiddleware et AuthenticationMiddleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # ── Filtres de base ────────────────────────────────────────────────────
        if request.method != 'GET':
            return response
        if response.status_code not in (200, 301, 302):
            return response
        if EXCLUDED_PATHS.match(request.path):
            return response

        user_agent = request.META.get('HTTP_USER_AGENT', '')
        if _is_bot(user_agent):
            return response

        # ── Déterminer le type de page ─────────────────────────────────────────
        from apps.analytics.models import PageVisit
        path = request.path

        if path in ('/', '/vitrine/') or path == getattr(settings, 'VITRINE_PATH', '/'):
            page_type = PageVisit.VITRINE
        else:
            page_type = PageVisit.PLATFORM

        # ── Créer la visite ────────────────────────────────────────────────────
        ip = _get_client_ip(request)

        try:
            visit = PageVisit.objects.create(
                page_type   = page_type,
                path        = path[:500],
                method      = request.method,
                ip_address  = ip or None,
                user        = request.user if request.user.is_authenticated else None,
                user_agent  = user_agent[:500],
                referrer    = request.META.get('HTTP_REFERER', '')[:500],
                session_key = request.session.session_key or '',
                is_bot      = False,
            )

            # Résolution géo asynchrone (ne bloque pas la réponse)
            if ip and ip not in ('127.0.0.1', 'localhost', '::1'):
                _resolve_geo_async(str(visit.pk), ip)

        except Exception:
            pass  # Ne jamais faire planter le site pour cause d'analytics

        return response
