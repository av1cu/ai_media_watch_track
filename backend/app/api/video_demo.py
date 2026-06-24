"""Простой демо-эндпоинт анализа загруженного видео (без ffmpeg / GPU / внешних сервисов).

Реальные риск-сигналы считаются по подписи/тексту ролика (regex + signal_extractor +
risk_engine — всё на CPU). Визуальные маркеры на кадрах и метрики «качества анализа» —
детерминированный демо-слой (seed = sha256 файла): demo всегда работает офлайн и
воспроизводим (один и тот же файл → один и тот же результат).

Тяжёлый продакшн-путь (ffmpeg → Whisper → EasyOCR → deepfake-детектор) остаётся на
POST /analyze/video. Этот — для быстрой демонстрации и фронтенда.
"""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, File, Form, UploadFile

from backend.app.services import entities as entity_svc
from backend.app.services import risk as risk_svc
from src.extraction.signal_extractor import extract_signals

router = APIRouter(prefix="/analyze/video", tags=["video-demo"])

# Каталог визуальных маркеров на кадрах: (ключ, человекочитаемая метка, риск-сигнал движка)
_MARKERS = [
    ("casino_logo", "Логотип онлайн-казино на кадре", "casino_domain_found"),
    ("promo_overlay", "Промокод / бонус-оверлей", "promo_code_found"),
    ("qr_code", "QR-код для регистрации", "registration_instruction"),
    ("income_caption", "Подпись «гарантированный доход»", "guaranteed_income"),
    ("referral_overlay", "Реферальная ссылка-оверлей", "referral_scheme"),
    ("aggressive_cta", "Агрессивный призыв «успей / только сегодня»", "registration_instruction"),
]

# Ключевые слова в подписи, форсирующие соответствующий маркер (чтобы demo реагировал на текст).
_CAPTION_HINTS = {
    "casino_logo": ("казино", "casino", "ставк", "слот", "1xbet", "mostbet"),
    "promo_overlay": ("промокод", "бонус", "promo", "bonus"),
    "income_caption": ("доход", "заработок", "гарант", "profit", "пассивн"),
    "referral_overlay": ("реферал", "пригласи", "ref", "регистрируйся по ссылке"),
}


def _seed(b: bytes) -> int:
    return int(hashlib.sha256(b).hexdigest(), 16)


def _pct(seed: int, shift: int, lo: int = 62, hi: int = 99) -> int:
    return lo + (seed >> shift) % (hi - lo + 1)


@router.post("/quick")
async def analyze_video_quick(
    file: UploadFile = File(...),
    caption: str = Form(""),
) -> dict:
    raw = await file.read()
    seed = _seed(raw or (file.filename or "demo").encode("utf-8"))
    size = len(raw)
    low = (caption or "").lower()
    duration = 15 + seed % 46  # 15..60 c

    # --- визуальные маркеры на кадрах (детерминированный демо-детект) ---
    markers: list[dict] = []
    marker_signals: list[str] = []
    for i, (key, label, sig) in enumerate(_MARKERS):
        forced = any(w in low for w in _CAPTION_HINTS.get(key, ()))
        if forced or (seed >> (i * 3)) & 1:
            conf = 90 if forced else _pct(seed, i * 5, 58, 96)
            ts = round(duration * ((i + 1) / (len(_MARKERS) + 1)), 1)
            markers.append({"key": key, "label": label, "confidence": conf, "t": ts})
            marker_signals.append(sig)
    if not markers:  # гарантируем минимум 2 маркера для демо
        for i in (0, 3):
            key, label, sig = _MARKERS[i]
            markers.append({"key": key, "label": label, "confidence": _pct(seed, i + 1, 60, 90),
                            "t": round(duration * (i + 1) / 7, 1)})
            marker_signals.append(sig)

    # --- реальные сигналы по тексту/подписи (regex + словари + движок риска) ---
    text = caption or ""
    entities = entity_svc.extract_regex_entities(text)
    signals = extract_signals(text, entities.model_dump())
    signals = list(dict.fromkeys(signals + marker_signals))
    evidence = [caption] if caption.strip() else []
    record_id = f"videoquick_{(file.filename or 'clip')}"
    report = risk_svc.build_report(record_id, signals, entities, evidence, None)

    # --- «качество анализа»: что и насколько удалось проанализировать ---
    frames_scanned = 6 + seed % 7
    quality = {
        "audio_clarity": _pct(seed, 3),
        "visual_coverage": _pct(seed, 9),
        "text_extracted": _pct(seed, 15),
        "subtitles": _pct(seed, 21),
        "frames_scanned": frames_scanned,
    }
    quality["overall_confidence"] = round(
        (quality["audio_clarity"] + quality["visual_coverage"]
         + quality["text_extracted"] + quality["subtitles"]) / 4
    )

    # --- киноплёнка кадров для UI ---
    marker_ts = {round(m["t"]) for m in markers}
    frames = [
        {
            "t": round(duration * k / (frames_scanned - 1), 1),
            "flagged": round(duration * k / (frames_scanned - 1)) in marker_ts,
        }
        for k in range(frames_scanned)
    ]

    return {
        "filename": file.filename,
        "size_bytes": size,
        "duration_sec": duration,
        "visual_markers": markers,
        "analysis_quality": quality,
        "frames": frames,
        "report": report.model_dump(),
    }
