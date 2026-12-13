"""Apply supported preferences to read-only dashboard views, never to publishers."""
def budget_view(settings):
    source=settings.get("data_budget_source","modem")
    return {"source":source if source in ("host","openwrt","modem") else "modem",
            "warn_percent":settings.get("data_budget_warn_percent",80),
            "reset_day":settings.get("data_budget_reset_day",1),
            "scope":"Display preferences only; budget calculations and collector activation not implemented"}

def status(settings):
    return {"active_view_preferences":[k for k in ("data_budget_source","data_budget_warn_percent","data_budget_reset_day") if k in settings],
            "pending_preferences":sorted(set(settings)-{"data_budget_source","data_budget_warn_percent","data_budget_reset_day"}),
            "budget":budget_view(settings),"collectors_activated":False}
