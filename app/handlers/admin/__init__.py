from aiogram import Router

from app.handlers.admin import panel, portfolio, questions, services, settings

router = Router(name="admin")
router.include_routers(
    panel.router,
    services.router,
    portfolio.router,
    questions.router,
    settings.router,
)
