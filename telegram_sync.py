# -*- coding: utf-8 -*-
"""
telegram_sync.py — Telegram'dan GitHub kod güncelleme + workflow kontrol köprüsü.

Desteklenen komutlar (sadece izinli TELEGRAM_CHAT_ID hesabından, ozel sohbette):
  - /durum                                -> Köprü durumunu ve komut listesini gösterir
  - /yardim                               -> Kısa yardım metni
  - /son                                  -> Her iki botun son Action çalışma durumunu getirir
  - /calistir haber <reel|post|story|breaking|original>
  - /calistir spor  <reel|post|story|breaking|original>
  - /calistir ikisi <reel|post|story|breaking|original>
  - /durdur haber | /durdur spor          -> Çalışan son workflow'u durdurur (cancel)
  - Dosya + açıklama (/haber | /spor | /ikisi) -> İzinli .py/.yml dosyasını syntax testinden geçirip commit eder

Gerekli GitHub Secrets (manset-otesi-bot reposunda):
  - TELEGRAM_BOT_TOKEN
  - TELEGRAM_CHAT_ID
  - GH_SYNC_PAT  (Fine-grained token: Contents = Read & write, Actions = Read & write)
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
    "ai_editor_agent.py": "ai_editor_agent.py",
    "gemini_client.py": "gemini_client.py",
    "graph_config.py": "graph_config.py",
    "media_host.py": "media_host.py",
    "dry_run.py": "dry_run.py",
    "sports_cards.py": "sports_cards.py",
    "media_hd.py": "media_hd.py",
    "editorial_team.py": "editorial_team.py",
    "growth_and_ops.py": "growth_and_ops.py",
    "ops_plus.py": "ops_plus.py",
    "instagram_news_bot.yml": ".github/workflows/instagram_news_bot.yml",
    "spor_bot.yml": ".github/workflows/spor_bot.yml",
}

ALLOWED_MODES = ("reel", "post", "story", "breaking", "original")
WORKFLOW_FILES = {
    "haber": "instagram_news_bot.yml",
    "spor": "spor_bot.yml",
}

STATE_FILE = Path(".telegram_sync_state.json")

HELP_TEXT = (
    "Komutlar:\n"
    "• /durum — Köprü durumunu gösterir\n"
    "• /son — İki botun son çalışma sonucunu gösterir\n"
    "• /calistir haber <reel|post|story|breaking|original>\n"
    "• /calistir spor <reel|post|story|breaking|original>\n"
    "• /calistir ikisi <reel|post|story|breaking|original>\n"
    "• /durdur haber | /durdur spor — Çalışan turu iptal eder\n"
    "• Dosya + açıklama (/haber | /spor | /ikisi) — Kod günceller"
)


def _load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_update_id": 0}


def _save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _gh_headers(gh_token: str) -> dict:
    return {
        "Authorization": f"Bearer {gh_token}",
        "Accept": "application/vnd.github+json",
    }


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
    headers = _gh_headers(gh_token)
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


def _github_dispatch_workflow(
    repo: str,
    workflow_file: str,
    mode: str,
    gh_token: str,
    branch: str = "main",
    req=requests,
) -> tuple[bool, str]:
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{workflow_file}/dispatches"
    r = req.post(
        url,
        headers=_gh_headers(gh_token),
        json={"ref": branch, "inputs": {"mode": mode}},
        timeout=20,
    )
    if r.status_code in (200, 204):
        return True, f"Başlatıldı ({mode})"
    return False, f"HTTP {r.status_code}: {r.text[:140]}"


def _github_latest_runs_summary(news_repo: str, sports_repo: str, gh_token: str, req=requests) -> str:
    lines = ["Son GitHub Actions Durumları:"]
    for label, repo in [("Haber", news_repo), ("Spor", sports_repo)]:
        try:
            r = req.get(
                f"https://api.github.com/repos/{repo}/actions/runs",
                headers=_gh_headers(gh_token),
                params={"per_page": 1},
                timeout=15,
            )
            if r.status_code != 200:
                lines.append(f"• {label}: okunamadı (HTTP {r.status_code})")
                continue
            runs = r.json().get("workflow_runs", [])
            if not runs:
                lines.append(f"• {label}: henüz çalışma yok")
                continue
            run = runs[0]
            st = run.get("conclusion") or run.get("status") or "?"
            name = run.get("name", "workflow")
            lines.append(f"• {label} ({name}): {st}")
        except Exception as e:
            lines.append(f"• {label}: hata ({e})")
    return "\n".join(lines)


def _github_cancel_active_run(repo: str, gh_token: str, req=requests) -> tuple[bool, str]:
    r = req.get(
        f"https://api.github.com/repos/{repo}/actions/runs",
        headers=_gh_headers(gh_token),
        params={"status": "in_progress", "per_page": 3},
        timeout=15,
    )
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}"
    runs = r.json().get("workflow_runs", [])
    if not runs:
        return True, "Çalışan aktif tur yok."
    run_id = runs[0].get("id")
    cr = req.post(
        f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/cancel",
        headers=_gh_headers(gh_token),
        timeout=15,
    )
    if cr.status_code in (200, 202):
        return True, f"Aktif tur iptal edildi (run #{run_id})."
    return False, f"İptal başarısız (HTTP {cr.status_code})."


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
            return {"processed": 0, "updated": 0, "triggered": 0}
        updates = r.json().get("result", [])

    processed = 0
    updated = 0
    triggered = 0
    max_id = last_id

    for upd in updates:
        uid = int(upd.get("update_id", 0))
        if uid > max_id:
            max_id = uid
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        chat_id = str(chat.get("id", ""))
        sender_id = str((msg.get("from") or {}).get("id", ""))
        # Yalnizca ozel sohbet (private) ve gonderen == izinli hesap. Grup/kanal id'si
        # verilmis olsa bile uyelerden biri kod commit edemez veya workflow tetikleyemez.
        if (
            chat.get("type") != "private"
            or chat_id != str(allowed_chat_id)
            or sender_id != str(allowed_chat_id)
        ):
            continue  # Yetkisiz kullanıcı -> sessizce atla

        processed += 1
        text = (msg.get("text") or "").strip()
        low = text.lower()

        if low.startswith("/durum") or low.startswith("/yardim"):
            _tg_send(tg_token, chat_id, f"✅ Telegram → GitHub köprüsü aktif.\n\n{HELP_TEXT}", req=req)
            continue

        if low.startswith("/son"):
            summary = _github_latest_runs_summary(news_repo, sports_repo, gh_token, req=req)
            _tg_send(tg_token, chat_id, summary, req=req)
            continue

        if low.startswith("/calistir"):
            parts = low.split()
            if len(parts) < 3 or parts[1] not in ("haber", "spor", "ikisi") or parts[2] not in ALLOWED_MODES:
                _tg_send(
                    tg_token,
                    chat_id,
                    "⚠️ Kullanım: /calistir <haber|spor|ikisi> <reel|post|story|breaking|original>",
                    req=req,
                )
                continue
            target_key, mode = parts[1], parts[2]
            jobs = []
            if target_key in ("haber", "ikisi"):
                jobs.append(("Haber", news_repo, WORKFLOW_FILES["haber"]))
            if target_key in ("spor", "ikisi"):
                jobs.append(("Spor", sports_repo, WORKFLOW_FILES["spor"]))
            lines = []
            for label, repo, wf in jobs:
                ok_d, detail = _github_dispatch_workflow(repo, wf, mode, gh_token, branch=branch, req=req)
                if ok_d:
                    triggered += 1
                    lines.append(f"🚀 {label}: {detail}")
                else:
                    lines.append(f"❌ {label}: {detail}")
            _tg_send(tg_token, chat_id, "\n".join(lines), req=req)
            continue

        if low.startswith("/durdur"):
            parts = low.split()
            if len(parts) < 2 or parts[1] not in ("haber", "spor"):
                _tg_send(tg_token, chat_id, "⚠️ Kullanım: /durdur <haber|spor>", req=req)
                continue
            repo = news_repo if parts[1] == "haber" else sports_repo
            ok_c, detail = _github_cancel_active_run(repo, gh_token, req=req)
            prefix = "🛑" if ok_c else "❌"
            _tg_send(tg_token, chat_id, f"{prefix} {parts[1].upper()}: {detail}", req=req)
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

    return {"processed": processed, "updated": updated, "triggered": triggered, "last_update_id": max_id}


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