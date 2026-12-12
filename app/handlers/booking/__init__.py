from aiogram import Router

from app.handlers.booking import contact, schedule, start

router = Router(name="booking_flow")
router.include_routers(start.router, schedule.router, contact.router)
