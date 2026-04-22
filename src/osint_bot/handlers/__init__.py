from aiogram import Router

from . import email as email_mod
from . import extras as extras_mod
from . import ip_domain as ip_domain_mod
from . import phone as phone_mod
from . import start as start_mod
from . import username as username_mod


def build_router() -> Router:
    root = Router(name="root")
    root.include_router(start_mod.router)
    root.include_router(username_mod.router)
    root.include_router(email_mod.router)
    root.include_router(phone_mod.router)
    root.include_router(ip_domain_mod.router)
    root.include_router(extras_mod.router)
    return root
