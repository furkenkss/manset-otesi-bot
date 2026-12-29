# -*- coding: utf-8 -*-
"""29.12.2026: Dünya akışından gelen İstanbul haberi DÜNYA etiketiyle engellendi."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bot  # noqa: E402

assert bot.refine_news_category("DÜNYA", "İstanbul'da yılbaşı tedbirleri açıklandı: 8 ilçeye araç yasağı") == "GÜNDEM"
assert bot.refine_news_category("DÜNYA", "İstanbul'da Rusya-Ukrayna görüşmesi başladı") == "DÜNYA"
assert bot.refine_news_category("DÜNYA", "Küba'da elektrik kesintisi sürüyor") == "DÜNYA"
assert bot.refine_news_category("DÜNYA", "İsrail ordusu yeni operasyon başlattı") == "DÜNYA"
print("tamam")
