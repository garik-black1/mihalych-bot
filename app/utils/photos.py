from __future__ import annotations

from pathlib import Path

from app.config import PHOTO_DIR

# Оригинальные фотографии заказчика. Не редактируются и не заменяются.
PHOTOS: dict[str, Path] = {
    "garage": PHOTO_DIR / "01_garage.jpg",        # Mustang в цеху — главное меню
    "mechanic": PHOTO_DIR / "02_mechanic.jpg",    # мастер за работой — о мастерской
    "detailing": PHOTO_DIR / "03_detailing.jpg",  # детейлинг — услуга
    "hemi": PHOTO_DIR / "04_hemi.jpg",            # моторный отсек — обложка услуг
    "assembly": PHOTO_DIR / "05_assembly.jpg",    # сборка двигателя — медиа и работы
    "humor": PHOTO_DIR / "06_humor.jpg",          # двигатель на плече — успех заявки
}


def photo_exists(key: str | None) -> bool:
    if not key:
        return False
    path = PHOTOS.get(key)
    return bool(path and path.exists())
