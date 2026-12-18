# -*- coding: utf-8 -*-
"""
telegram_sync.py — Telegram'dan GitHub repolarına güvenli kod güncelleme köprüsü.

Kullanım (Telegram'dan sadece izinli TELEGRAM_CHAT_ID hesabından):
  - Bir .py veya .yml dosyasını açıklama (caption) ile gönder:
      /haber  -> furkenkss/manset-otesi-bot reposunu günceller
      /spor   -> furkenkss/manset-otesi-spor-bot reposunu günceller
      /ikisi  -> Her iki repoyu da aynı anda günceller
  - Mesaj olarak '/durum' yaz -> Köprünün aktif olduğunu doğrular.

Güvenlik:
  - Yalnızca TELEGRAM_CHAT_ID ortam değişkenindeki kullanıcı kabul edilir.
  - Yalnızca izinli dosya adları (.py / .yml) kabul edilir.
  - .py dosyaları commit edilmeden önce Python compile kontrolünden geçirilir.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional

import requests

ALLOWED_FILES = {
    "bot.py": "bot.py",
    "media_hd.py": "media_hd.py",
    "editorial_team.py": "editorial_team.py",
    "growth_and_ops.py": "growth_and_ops.py",
    "ops_plus.py": "ops_plus.py",
    "instagram_news_bot.yml": ".github/workflows/instagram_news_bot.yml",
    "spor_bot.yml": ".github/workflows/spor_bot.yml",
}

STATE_FILE = Path(".telegram_sync_state.json")


def _load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_update_id": 0}


def _save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _tg_send(token: str, chat_id: str, text: str, req=requests) -> None:
    try:
        req.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=15,
        )
    except Exception:
        pass


def _tg_download_file(token: str, file_id: str, req=requests) -> bytes:
    r = req.get(
        f"https://api.telegram.org/bot{token}/getFile",
        params={"file_id": file_id},
        timeout=20,
    )
    r.raise_for_status()
    file_path = r.json()["result"]["file_path"]
    dl = req.get(f"https://api.telegram.org/file/bot{token}/{file_path}", timeout=30)
    dl.raise_for_status()
    return dl.content


def _resolve_targets(caption: str, news_repo: str, sports_repo: str) -> list[str]:
    cap = (caption or "").strip().lower()
    if cap.startswith("/ikisi"):
        return [news_repo, sports_repo]
    if cap.startswith("/spor"):
        return [sports_repo]
    if cap.startswith("/haber"):
        return [news_repo]
    return []


def _validate_python_bytes(filename: str, content: bytes) -> tuple[bool, str]:
    if not filename.endswith(".py"):
        return True, ""
    try:
        src = content.decode("utf-8")
        compile(src, filename, "exec")
        return True, ""
    except Exception as e:
        return False, str(e)


def _github_put_file(
    repo: str,
    repo_path: str,
    content: bytes,
    gh_token: str,
    commit_msg: str,
    branch: str = "main",
    req=requests,
) -> tuple[bool, str]:
    url = f"https://api.github.com/repos/{repo}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {gh_token}",
        "Accept": "application/vnd.github+json",
    }
    sha: Optional[str] = None
    get_r = req.get(url, headers=headers, params={"ref": branch}, timeout=20)
    if get_r.status_code == 200:
        sha = get_r.json().get("sha")
    elif get_r.status_code != 404:
        return False, f"GitHub GET HTTP {get_r.status_code}: {get_r.text[:160]}"

    payload = {
        "message": commit_msg,
        "content": base64.b64encode(content).decode("ascii"),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    put_r = req.put(url, headers=headers, json=payload, timeout=25)
    if put_r.status_code in (200, 201):
        return True, "OK"
    return False, f"GitHub PUT HTTP {put_r.status_code}: {put_r.text[:160]}"


def process_updates(
    tg_token: str,
    allowed_chat_id: str,
    gh_token: str,
    news_repo: str = "furkenkss/manset-otesi-bot",
    sports_repo: str = "furkenkss/manset-otesi-spor-bot",
    branch: str = "main",
    req=requests,
    updates_override: Optional[list[dict]] = None,
) -> dict:
    state = _load_state()
    last_id = int(state.get("last_update_id", 0))

    if updates_override is not None:
        updates = updates_override
    else:
        r = req.get(
            f"https://api.telegram.org/bot{tg_token}/getUpdates",
            params={"offset": last_id + 1, "timeout": 10},
            timeout=20,
        )
        if r.status_code != 200:
            print(f"Telegram getUpdates HTTP {r.status_code}: {r.text[:200]}")
            return {"processed": 0, "updated": 0}
        updates = r.json().get("result", [])

    processed = 0
    updated = 0
    max_id = last_id

    for upd in updates:
        uid = int(upd.get("update_id", 0))
        if uid > max_id:
            max_id = uid
        msg = upd.get("message") or {}
        chat_id = str((msg.get("chat") or {}).get("id", ""))
        if chat_id != str(allowed_chat_id):
            continue  # Yetkisiz kullanıcı -> sessizce atla

        processed += 1
        text = (msg.get("text") or "").strip()
        if text.lower().startswith("/durum"):
            _tg_send(
                tg_token,
                chat_id,
                "✅ Telegram → GitHub köprüsü aktif.\n"
                "Dosya gönderirken açıklamaya /haber, /spor veya /ikisi yaz.",
                req=req,
            )
            continue

        doc = msg.get("document")
        if not doc:
            continue

        filename = (doc.get("file_name") or "").strip()
        caption = (msg.get("caption") or "").strip()

        if filename not in ALLOWED_FILES:
            _tg_send(
                tg_token,
                chat_id,
                f"❌ İzin verilmeyen dosya adı: {filename}\nİzinliler: {', '.join(sorted(ALLOWED_FILES))}",
                req=req,
            )
            continue

        targets = _resolve_targets(caption, news_repo, sports_repo)
        if not targets:
            _tg_send(
                tg_token,
                chat_id,
                f"⚠️ Hedef repo belirtilmedi ({filename}).\n"
                "Dosyayı tekrar gönderirken açıklamaya /haber, /spor veya /ikisi yaz.",
                req=req,
            )
            continue

        try:
            content = _tg_download_file(tg_token, doc["file_id"], req=req)
        except Exception as e:
            _tg_send(tg_token, chat_id, f"❌ Dosya indirilemedi ({filename}): {e}", req=req)
            continue

        ok_py, err_py = _validate_python_bytes(filename, content)
        if not ok_py:
            _tg_send(
                tg_token,
                chat_id,
                f"❌ Syntax hatası nedeniyle yüklenmedi ({filename}):\n{err_py}",
                req=req,
            )
            continue

        repo_path = ALLOWED_FILES[filename]
        report_lines = []
        for repo in targets:
            ok_put, detail = _github_put_file(
                repo,
                repo_path,
                content,
                gh_token,
                f"chore(telegram): update {filename}",
                branch=branch,
                req=req,
            )
            if ok_put:
                updated += 1
                report_lines.append(f"✅ {repo} → {repo_path}")
            else:
                report_lines.append(f"❌ {repo} → {detail}")

        _tg_send(tg_token, chat_id, "\n".join(report_lines), req=req)

    if max_id > last_id:
        state["last_update_id"] = max_id
        _save_state(state)

    return {"processed": processed, "updated": updated, "last_update_id": max_id}


def main() -> None:
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    gh_token = os.getenv("GH_SYNC_PAT", "").strip()
    if not tg_token or not chat_id or not gh_token:
        print("Eksik ortam değişkeni (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID / GH_SYNC_PAT).")
        return
    res = process_updates(tg_token, chat_id, gh_token)
    print(f"TELEGRAM_SYNC_DONE: {res}")


if __name__ == "__main__":
    main()