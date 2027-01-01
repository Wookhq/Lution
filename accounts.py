# who you are signed in as and what your friends are doing

import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import atomic
import log
import net
import paths

SOBER_DATA = Path.home() / ".var/app/org.vinegarhq.Sober/data/sober"
COOKIES_FILE = SOBER_DATA / "cookies"
APP_STORAGE = SOBER_DATA / "appData/LocalStorage/appStorage.json"
VAULT_DIR = paths.STATE_DIR / "accounts"
VAULT_FILE = VAULT_DIR / "accounts.json"
VOIDSTRAP_ACCOUNT_DIRS = (
    Path.home() / ".local/share/voidstrap/Backups/Accounts",
    Path.home() / ".local/share/Voidstrap/Backups/Accounts",
)

CACHE_DIR = paths.STATE_DIR / "social"
PROFILE_CACHE = CACHE_DIR / "profile.json"
CONTINUE_CACHE = CACHE_DIR / "continue.json"
FAVOURITES_CACHE = CACHE_DIR / "favourites.json"
RECOMMENDED_CACHE = CACHE_DIR / "recommended.json"
AVATAR_DIR = CACHE_DIR / "avatars"
ICON_DIR = CACHE_DIR / "game_icons"

OMNI_URL = "https://apis.roblox.com/discovery-api/omni-recommendation"
SEARCH_URL = "https://apis.roblox.com/search-api/omni-search"
EXPLORE_URL = "https://apis.roblox.com/explore-api/v1/get-sort-content"
GAME_SORTS = (
    ("top-playing-now", "Top Playing Now"),
    ("top-trending", "Top Trending"),
    ("up-and-coming", "Up-and-Coming"),
    ("fun-with-friends", "Fun with Friends"),
    ("top-revisited", "Top Revisited"),
)
OMNI_TOPICS = {"continue": 100000003, "favourites": 100000001,
               "recommended": 100000000}
OMNI_CACHES = {"continue": CONTINUE_CACHE, "favourites": FAVOURITES_CACHE,
               "recommended": RECOMMENDED_CACHE}
OMNI_KEYWORDS = {"continue": ("continue", "recent"),
                 "favourites": ("favorite", "favourite"),
                 "recommended": ("recommended",)}

MEMORY_TTL = 60
DISK_TTL = 6 * 3600
AVATAR_TTL = 24 * 3600
ICON_TTL = 24 * 3600

OFFLINE, ONLINE, IN_GAME, IN_STUDIO = 0, 1, 2, 3

_memory = {"ts": 0, "data": None}
_omni_raw = {"ts": 0, "data": None, "account_id": None}
_omni_games_memory = {}
_games_memory = {}


class AccountError(Exception):
    pass


def cookie_header():
    try:
        text = COOKIES_FILE.read_text()
    except (OSError, UnicodeError):
        return None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ".ROBLOSECURITY" not in stripped:
            continue
        if ";" in stripped:
            for part in stripped.split(";"):
                name, sep, value = part.strip().partition("=")
                if sep and name.strip() == ".ROBLOSECURITY" and value.strip():
                    return f".ROBLOSECURITY={value.strip()}"
        fields = stripped.split("\t")
        if len(fields) >= 7 and fields[5].strip() == ".ROBLOSECURITY":
            value = fields[6].strip()
            if value:
                return f".ROBLOSECURITY={value}"
        fields = stripped.split()
        if len(fields) >= 7 and fields[5] == ".ROBLOSECURITY" and fields[6]:
            return f".ROBLOSECURITY={fields[6]}"
    return None


def _sanitize(text):
    value = str(text)
    header = cookie_header()
    if header and "=" in header:
        value = value.replace(header.split("=", 1)[1], "[redacted]")
    if ".ROBLOSECURITY" in value:
        value = "[redacted]"
    return value


def _request(url, data=None, cookie=False, timeout=15):
    headers = {"User-Agent": "Lution", "Accept": "application/json",
               "Content-Type": "application/json"}
    if cookie:
        jar = cookie_header()
        if not jar:
            raise AccountError("Sober has no saved login yet - open Sober and "
                               "sign in once, then retry.")
        headers["Cookie"] = jar

    net.ensure_ca_certs()
    req = urllib.request.Request(
        url, data=json.dumps(data).encode() if data is not None else None,
        headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403) and cookie:
            raise AccountError(
                "Sober's login has expired - open Sober and sign in again.") from e
        raise AccountError(f"Roblox replied with HTTP {e.code}") from e
    except urllib.error.URLError as e:
        if isinstance(e.reason, (TimeoutError, socket.timeout)):
            raise AccountError("Roblox took too long to respond") from e
        raise AccountError(f"Network error: {_sanitize(e.reason)}") from e
    except (TimeoutError, socket.timeout) as e:
        raise AccountError("Roblox took too long to respond") from e
    except json.JSONDecodeError as e:
        raise AccountError("Roblox returned an invalid response") from e
    except Exception as e:
        raise AccountError(f"Request failed: {_sanitize(e)}") from e


def current_user():
    me = _request("https://users.roblox.com/v1/users/authenticated", cookie=True)
    return {"id": me.get("id"), "name": me.get("name", ""),
            "display_name": me.get("displayName", ""),
            "created": me.get("created", "")}


def switcher_accounts():
    _import_voidstrap_vault()
    try:
        storage = json.loads(APP_STORAGE.read_text())
    except (OSError, UnicodeError, ValueError) as e:
        log.debug(f"Could not read appStorage: {e}")
        return []

    raw = storage.get("PreviousAccountsList") or "{}"
    try:
        entries = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        entries = {}
    if not isinstance(entries, dict):
        return []

    rows = []
    for user_id, info in entries.items():
        if not isinstance(info, dict):
            continue
        if info.get("showInAccountPicker") is False:
            continue
        rows.append({
            "id": str(user_id),
            "name": info.get("username") or info.get("userIdentifier") or "",
            "display_name": info.get("displayName") or "",
            "signed_out": bool(info.get("signOutTimestamp")),
            "last_signed_in": int(info.get("signInTimestamp") or 0),
            "login_method": str(info.get("loginMethod") or ""),
        })
    vault = _vault_map()
    if vault:
        by_id = {row["id"]: row for row in rows}
        for key, entry in vault.items():
            if entry.get("expired"):
                continue
            if key in by_id:
                by_id[key]["vault"] = True
                by_id[key]["dat_file"] = entry.get("dat_file")
                continue
            rows.append({
                "id": key,
                "name": entry.get("username") or "",
                "display_name": entry.get("display_name") or "",
                "signed_out": False,
                "last_signed_in": 0,
                "login_method": "saved",
                "vault": True,
                "dat_file": entry.get("dat_file"),
            })
    rows.sort(key=lambda r: (r["signed_out"], -r["last_signed_in"]))
    return rows


def can_quick_switch(account):
    return not account.get("signed_out")


def _extract_cookie(text):
    marker = ".ROBLOSECURITY="
    start = text.find(marker)
    if start == -1:
        return None
    start += len(marker)
    end = text.find(";", start)
    if end == -1:
        end = len(text)
    value = text[start:end].strip()
    return value or None


def _vault_load():
    try:
        data = json.loads(VAULT_FILE.read_text())
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def _vault_save(accounts):
    VAULT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(VAULT_DIR, 0o700)
    except OSError:
        pass
    atomic.write_text(VAULT_FILE, json.dumps(accounts, indent=2) + "\n")
    try:
        os.chmod(VAULT_FILE, 0o600)
    except OSError:
        pass


def _vault_map():
    return {str(entry.get("id")): entry for entry in _vault_load()
            if entry.get("id") is not None}


def _import_voidstrap_vault():
    for directory in VOIDSTRAP_ACCOUNT_DIRS:
        meta = directory / "accounts.json"
        try:
            entries = json.loads(meta.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(entries, list):
            continue
        vault = _vault_load()
        by_id = {str(entry.get("id")): entry for entry in vault
                 if entry.get("id") is not None}
        changed = False
        for source in entries:
            if not isinstance(source, dict) or source.get("Expired"):
                continue
            user_id = source.get("UserId")
            dat_file = source.get("DatFile")
            if not user_id or not dat_file:
                continue
            source_path = directory / dat_file
            if not source_path.is_file():
                continue
            try:
                text = source_path.read_text()
            except OSError:
                continue
            if not _extract_cookie(text):
                continue
            key = str(user_id)
            existing = by_id.get(key)
            if existing:
                try:
                    if source_path.stat().st_mtime <= (
                            VAULT_DIR / existing["dat_file"]).stat().st_mtime:
                        continue
                except OSError:
                    pass
            dat_name = f"acc_{user_id}_{uuid.uuid4().hex[:8]}.dat"
            try:
                VAULT_DIR.mkdir(parents=True, exist_ok=True)
                atomic.write_text(VAULT_DIR / dat_name, text)
                os.chmod(VAULT_DIR / dat_name, 0o600)
            except OSError:
                continue
            entry = {
                "id": key,
                "username": source.get("Username") or "",
                "display_name": source.get("DisplayName") or "",
                "dat_file": dat_name,
                "added_utc": source.get("AddedUtc") or "",
                "last_used_utc": source.get("LastUsedUtc") or "",
                "expired": False,
            }
            if existing:
                vault.remove(existing)
            vault.append(entry)
            by_id[key] = entry
            changed = True
        if changed:
            _vault_save(vault)


def _ensure_current_account_saved():
    try:
        current = current_user()
        text = COOKIES_FILE.read_text()
    except (OSError, AccountError):
        return None
    cookie = _extract_cookie(text)
    if not cookie or current.get("id") in (None, 0):
        return None
    user_id = current["id"]
    dat_name = f"acc_{user_id}_current.dat"
    try:
        VAULT_DIR.mkdir(parents=True, exist_ok=True)
        atomic.write_text(VAULT_DIR / dat_name, f".ROBLOSECURITY={cookie};")
        os.chmod(VAULT_DIR / dat_name, 0o600)
    except OSError:
        return None
    vault = _vault_load()
    entry = next((item for item in vault
                  if str(item.get("id")) == str(user_id)), None)
    if entry:
        vault.remove(entry)
    vault.append({
        "id": str(user_id),
        "username": current.get("name") or "",
        "display_name": current.get("display_name") or "",
        "dat_file": dat_name,
        "added_utc": entry.get("added_utc") if entry else "",
        "last_used_utc": "",
        "expired": False,
    })
    _vault_save(vault)
    return vault[-1]


def _switch_cookie_account(entry):
    target_id = str(entry.get("id"))
    current = current_user()
    if current.get("id") and str(current["id"]) == target_id:
        return current
    try:
        text = COOKIES_FILE.read_text()
        target_text = (VAULT_DIR / entry["dat_file"]).read_text()
    except (OSError, KeyError, TypeError) as e:
        raise AccountError(f"Could not read the saved login: {e}") from e
    target_cookie = _extract_cookie(target_text)
    if not target_cookie:
        raise AccountError("The saved login for that account is missing its cookie.")
    marker = ".ROBLOSECURITY="
    start = text.find(marker)
    if start == -1:
        raise AccountError("Sober's cookies file has no .ROBLOSECURITY cookie.")
    start += len(marker)
    end = text.find(";", start)
    if end == -1:
        end = len(text)
    updated = text[:start] + target_cookie + text[end:]
    backup = VAULT_DIR / "_previous_cookies"
    try:
        VAULT_DIR.mkdir(parents=True, exist_ok=True)
        atomic.write_text(backup, text)
        os.chmod(backup, 0o600)
        atomic.write_text(COOKIES_FILE, updated)
        os.chmod(COOKIES_FILE, 0o600)
    except OSError as e:
        raise AccountError(f"Could not write Sober's cookies: {e}") from e
    try:
        written = _extract_cookie(COOKIES_FILE.read_text())
    except OSError:
        written = None
    if written != target_cookie:
        try:
            atomic.write_text(COOKIES_FILE, backup.read_text())
        except OSError:
            pass
        raise AccountError("The account switch did not take effect.")
    try:
        return current_user()
    except AccountError:
        return {"id": int(target_id), "name": entry.get("username") or "",
                "display_name": entry.get("display_name") or "", "created": ""}


def _clear_account_switch_metadata():
    try:
        storage = json.loads(APP_STORAGE.read_text())
    except (OSError, UnicodeError, ValueError):
        return
    if not isinstance(storage, dict):
        return
    raw_map = storage.get("AccountSwitcherMetadataMap") or "{}"
    try:
        meta = json.loads(raw_map) if isinstance(raw_map, str) else raw_map
    except ValueError:
        return
    if not isinstance(meta, dict):
        return
    meta["AccountSwitchTargetUsername"] = ""
    meta["AccountSwitchStatus"] = ""
    storage["AccountSwitcherMetadataMap"] = json.dumps(meta,
                                                       separators=(",", ":"))
    try:
        atomic.write_text(APP_STORAGE, json.dumps(storage,
                                                 separators=(",", ":")))
    except OSError as e:
        log.warning(f"Could not clear account switch metadata: {e}")


def _raw_request(url, data=None, cookie=False, headers=None, timeout=20):
    request_headers = {"User-Agent": "Lution",
                      "Accept": "application/json",
                      "Content-Type": "application/json",
                      "Origin": "https://www.roblox.com",
                      "Referer": "https://www.roblox.com/"}
    if cookie:
        jar = cookie_header()
        if not jar:
            raise AccountError("Sober has no saved login yet - open Sober and "
                               "sign in once, then retry.")
        request_headers["Cookie"] = jar
    if headers:
        request_headers.update(headers)
    net.ensure_ca_certs()
    body = json.dumps(data).encode() if data is not None else None
    request = urllib.request.Request(url, data=body,
                                    headers=request_headers,
                                    method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return (response.status, dict(response.headers),
                    response.read().decode())
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode()
    except (urllib.error.URLError, TimeoutError, socket.timeout) as error:
        raise AccountError(f"Network error: {_sanitize(error)}") from error


def _csrf_token():
    try:
        status, _headers, body = _raw_request("https://www.roblox.com/home",
                                             timeout=20)
    except AccountError:
        return None
    if status != 200:
        return None
    marker = 'name="csrf-token"'
    start = body.find(marker)
    if start == -1:
        return None
    token_marker = 'data-token="'
    start = body.find(token_marker, start)
    if start == -1:
        return None
    start += len(token_marker)
    end = body.find('"', start)
    return body[start:end] if end != -1 else None


def _cookie_value(header):
    marker = ".ROBLOSECURITY="
    start = header.find(marker)
    if start == -1:
        return None
    start += len(marker)
    end = header.find(";", start)
    return header[start:end if end != -1 else len(header)]


def _update_cookie(value):
    try:
        text = COOKIES_FILE.read_text()
    except OSError:
        text = ""
    marker = ".ROBLOSECURITY="
    start = text.find(marker)
    if start != -1:
        start += len(marker)
        end = text.find(";", start)
        if end == -1:
            end = len(text)
        updated = text[:start] + value + text[end:]
    else:
        separator = "" if not text or text.endswith(";") else ";"
        updated = text + separator + marker + value
    try:
        atomic.write_text(COOKIES_FILE, updated)
    except OSError as e:
        log.warning(f"Could not save Sober cookie: {e}")


def _switch_session(target_id):
    current = current_user()
    try:
        storage = json.loads(APP_STORAGE.read_text())
    except (OSError, UnicodeError, ValueError) as e:
        raise AccountError(f"Could not read Sober's appStorage: {e}") from e
    blob = storage.get("AccountBlob")
    if not blob:
        raise AccountError("Sober has no web-login session to switch from.")

    payload = {"switched_from_user_id": str(current["id"]),
               "switched_to_user_id": str(target_id),
               "encrypted_users_data_blob": blob}
    token = _csrf_token()
    status = None
    headers = {}
    body = ""
    for _ in range(3):
        if not token:
            raise AccountError("Could not get a Roblox CSRF token.")
        status, headers, body = _raw_request(
            "https://apis.roblox.com/account-switcher/v1/switch",
            payload, cookie=True, headers={"X-CSRF-Token": token})
        if status == 200:
            break
        if status == 403:
            token = headers.get("X-CSRF-Token") or headers.get("x-csrf-token") \
                or _csrf_token()
            continue
        break

    if status != 200:
        if status == 400 and "Invalid to user id" in body:
            raise AccountError(
                "That account isn't in Sober's web-login session. Sign in to "
                "it in Sober once to add it, then switch again.")
        raise AccountError(f"Could not switch accounts: {_sanitize(body[:300])}")

    try:
        response = json.loads(body)
    except ValueError:
        raise AccountError("Roblox returned an invalid switch response.")

    new_blob = response.get("encrypted_users_data_blob")
    new_cookie = _cookie_value(headers.get("Set-Cookie")
                              or headers.get("set-cookie") or "")
    if new_cookie:
        _update_cookie(new_cookie)
    if new_blob:
        storage["AccountBlob"] = new_blob
        try:
            atomic.write_text(APP_STORAGE, json.dumps(storage,
                                                     separators=(",", ":")))
        except OSError as e:
            log.warning(f"Could not save account blob: {e}")
    _clear_account_switch_metadata()

    updated = current_user()
    if updated.get("id") and str(updated["id"]) != str(target_id):
        raise AccountError("The account switch did not take effect.")
    return updated


def switch_account(account):
    current = current_user()
    if current.get("name") and current.get("name") == account.get("name"):
        raise AccountError(f"Already signed in as {current.get('name')}.")

    target_id = str(account.get("id") or "")
    if not target_id:
        raise AccountError("That account has no ID I can switch to.")

    import launcher

    if launcher.sober_is_running() and not launcher.quit():
        raise AccountError("Could not close Sober, cannot switch accounts.")
    _import_voidstrap_vault()
    _ensure_current_account_saved()
    vault = _vault_map().get(target_id)
    if vault:
        _switch_cookie_account(vault)
    else:
        _switch_session(target_id)
    _omni_games_memory.clear()
    _omni_raw.update(ts=0, data=None, account_id=None)
    _clear_account_switch_metadata()


def friend_list(user_id):
    raw = _request(
        f"https://friends.roblox.com/v1/users/{user_id}/friends?limit=200",
        cookie=True)
    ids = [row.get("id") for row in raw.get("data", []) if row.get("id")]

    details = {}
    for start in range(0, len(ids), 100):
        chunk = ids[start:start + 100]
        resp = _request("https://users.roblox.com/v1/users", {"userIds": chunk})
        for user in resp.get("data", []):
            details[user["id"]] = user

    friends = []
    for uid in ids:
        user = details.get(uid, {})
        friends.append({
            "id": uid,
            "name": user.get("name", ""),
            "display_name": user.get("displayName") or f"User {uid}",
            "created": user.get("created", ""),
        })
    return friends


def presence_map(user_ids):
    ids = [int(u) for u in user_ids if u]
    out = {}
    for start in range(0, len(ids), 100):
        chunk = ids[start:start + 100]
        resp = _request("https://presence.roblox.com/v1/presence/users",
                        {"userIds": chunk}, cookie=True)
        for row in resp.get("userPresences", []):
            out[row.get("userId")] = {
                "type": row.get("userPresenceType", OFFLINE),
                "location": row.get("lastLocation") or "",
                "place_id": row.get("placeId"),
                "root_place_id": row.get("rootPlaceId"),
                "universe_id": row.get("universeId"),
                "game_id": row.get("gameId"),
            }
    return out


def status_text(presence):
    if not presence:
        return "Offline", OFFLINE
    kind = presence.get("type", OFFLINE)
    location = presence.get("location") or ""
    if kind == IN_GAME:
        return f"Playing {location}" if location else "Playing an experience", kind
    if kind == IN_STUDIO:
        return "In Studio", kind
    if kind == ONLINE:
        return "Online", kind
    return "Offline", kind


def join_url(presence):
    if not presence:
        return None
    place_id = presence.get("place_id") or presence.get("root_place_id")
    if not place_id:
        return None
    url = f"roblox://experiences/start?placeId={place_id}"
    if presence.get("game_id"):
        url += f"&gameInstanceId={presence['game_id']}"
    return url


def _download(url, dest, timeout=20):
    net.ensure_ca_certs()
    req = urllib.request.Request(url, headers={"User-Agent": "Lution"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if data:
        atomic.write_bytes(dest, data)


def download_avatars(user_ids):
    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    ids = list(dict.fromkeys(int(u) for u in user_ids if u))

    urls = {}
    for start in range(0, len(ids), 100):
        chunk = ids[start:start + 100]
        query = ",".join(str(u) for u in chunk)
        resp = _request("https://thumbnails.roblox.com/v1/users/avatar-headshot"
                        f"?userIds={query}&size=150x150&format=Png"
                        "&isCircular=false")
        for row in resp.get("data", []):
            if row.get("state") == "Completed" and row.get("imageUrl"):
                urls[row["targetId"]] = row["imageUrl"]

    def ensure(uid):
        dest = AVATAR_DIR / f"{uid}.png"
        try:
            fresh = dest.exists() and now - dest.stat().st_mtime < AVATAR_TTL
            if not fresh and uid in urls:
                _download(urls[uid], dest)
        except Exception as e:
            log.debug(f"Avatar {uid} not fetched: {e}")
        return uid, (str(dest) if dest.exists() else None)
    with ThreadPoolExecutor(max_workers=8) as pool:
        return {str(uid): path for uid, path in pool.map(ensure, ids)}


def _icon_path(universe_id):
    path = ICON_DIR / f"{universe_id}.png"
    return str(path) if path.exists() else None


def download_game_icons(universe_ids, timeout=20, on_batch=None):
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    ids = list(dict.fromkeys(int(u) for u in universe_ids if u))
    paths = {}

    def ensure(uid, urls):
        dest = ICON_DIR / f"{uid}.png"
        try:
            fresh = dest.exists() and now - dest.stat().st_mtime < ICON_TTL
            if not fresh and uid in urls:
                _download(urls[uid], dest, timeout=timeout)
        except Exception as e:
            log.debug(f"Game icon {uid} not fetched: {e}")
        return str(uid), _icon_path(uid)

    for start in range(0, len(ids), 20):
        chunk = ids[start:start + 20]
        stale = [uid for uid in chunk
                 if not (ICON_DIR / f"{uid}.png").exists()
                 or now - (ICON_DIR / f"{uid}.png").stat().st_mtime >= ICON_TTL]
        urls = {}
        if stale:
            query = ",".join(str(u) for u in stale)
            try:
                resp = _request("https://thumbnails.roblox.com/v1/games/icons"
                                f"?universeIds={query}&returnPolicy=PlaceHolder"
                                "&size=150x150&format=Png&isCircular=false",
                                timeout=timeout)
            except AccountError as e:
                log.debug(f"Game thumbnails unavailable: {e}")
            else:
                for row in resp.get("data", []):
                    if row.get("state") == "Completed" and row.get("imageUrl"):
                        urls[row.get("targetId")] = row["imageUrl"]
        with ThreadPoolExecutor(max_workers=8) as pool:
            batch = dict(pool.map(lambda uid: ensure(uid, urls), chunk))
        paths.update(batch)
        if on_batch:
            on_batch(batch)
    return paths


def _find_sort(data, kind):
    messages = {
        "favourites": ("failed to fetch favourites, you most likely have "
                       "not favourited any game or roblox is having some issues"),
        "continue": ("failed to fetch continue, you most likely have not "
                     "played a game or roblox is having some issues"),
        "recommended": ("failed to fetch recommended for you, roblox is "
                        "probably down or lution can't fetch anything at "
                        "the moment"),
    }
    fallback = messages.get(kind, f"Roblox did not return a {kind} section")
    sorts = data.get("sorts")
    if not isinstance(sorts, list):
        raise AccountError(fallback)
    topic_id = OMNI_TOPICS[kind]
    for sort in sorts:
        if not isinstance(sort, dict):
            continue
        try:
            if int(sort.get("topicId") or 0) == topic_id \
                    and sort.get("recommendationList"):
                return sort
        except (TypeError, ValueError):
            pass
    for sort in sorts:
        if not isinstance(sort, dict):
            continue
        topic = str(sort.get("topic") or "").casefold()
        if any(word in topic for word in OMNI_KEYWORDS[kind]) \
                and sort.get("recommendationList"):
            return sort
    raise AccountError(fallback)


def _omni_universe_ids(sort, data, limit=50):
    recommendations = sort.get("recommendationList")
    if not isinstance(recommendations, list):
        return []
    root = data.get("contentMetadata")
    game_meta = root.get("Game") if isinstance(root, dict) else None
    if not isinstance(game_meta, dict):
        game_meta = {}

    ids = []
    for rec in recommendations:
        if not isinstance(rec, dict) or str(rec.get("contentType", "")).lower() != "game":
            continue
        content_id = rec.get("contentId")
        if content_id is None:
            continue
        inline = rec.get("contentMetadata")
        shared = game_meta.get(str(content_id))
        meta = {}
        if isinstance(inline, dict):
            meta.update(inline)
        if isinstance(shared, dict):
            meta.update(shared)
        try:
            uid = int(meta.get("universeId") or content_id)
        except (TypeError, ValueError):
            continue
        if uid not in ids:
            ids.append(uid)
            if len(ids) >= limit:
                break
    return ids


def _omni(payload):
    return _request(OMNI_URL, payload, cookie=True, timeout=30)


def _omni_data(refresh=False, account_id=None):
    if account_id is None:
        account_id = _current_account_id()
    account_id = str(account_id or "")
    if not account_id:
        raise AccountError("Could not determine the signed-in account.")
    now = time.time()
    if not refresh and _omni_raw["data"] is not None \
            and _omni_raw.get("account_id") == account_id \
            and now - _omni_raw["ts"] < MEMORY_TTL:
        return _omni_raw["data"]
    data = _omni({"pageType": "Home",
                  "sessionId": str(uuid.uuid4()),
                  "isTruncatedResultsEnabled": True})
    _omni_raw.update(ts=now, data=data, account_id=account_id)
    return data


def _omni_games_from_api(kind, refresh=False, limit=50, account_id=None):
    data = _omni_data(refresh, account_id)
    sort = _find_sort(data, kind)
    universe_ids = _omni_universe_ids(sort, data, limit=limit)
    if not universe_ids:
        return []

    details = {}
    for start in range(0, len(universe_ids), 50):
        chunk = universe_ids[start:start + 50]
        query = ",".join(str(u) for u in chunk)
        resp = _request(f"https://games.roblox.com/v1/games?universeIds={query}")
        for game in resp.get("data", []):
            if game.get("id"):
                details[int(game["id"])] = game

    rows = []
    for uid in universe_ids:
        game = details.get(uid, {})
        place_id = game.get("rootPlaceId")
        if not place_id:
            continue
        rows.append({"universe_id": uid, "place_id": int(place_id),
                     "name": game.get("name") or f"Experience {uid}",
                     "icon": _icon_path(uid)})
    return rows


def _current_account_id():
    try:
        user = current_user()
    except AccountError:
        return ""
    return str(user.get("id") or "")


def _omni_cache_path(kind, account_id):
    base = OMNI_CACHES[kind]
    return base.with_name(f"{base.stem}_{account_id}.json")


def _omni_disk_cache(kind, account_id):
    try:
        cached = json.loads(_omni_cache_path(kind, account_id).read_text())
        if isinstance(cached, dict) and isinstance(cached.get("games"), list):
            if time.time() - cached.get("ts", 0) < DISK_TTL:
                return cached
    except (OSError, UnicodeError, ValueError):
        pass
    return None


def omni_games(kind, refresh=False, limit=50, account_id=None):
    if kind not in OMNI_TOPICS:
        raise ValueError(f"Unknown Omni section: {kind}")
    if account_id is None:
        account_id = _current_account_id()
    account_id = str(account_id or "")
    if not account_id:
        raise AccountError("Could not determine the signed-in account.")
    key = f"{kind}:{account_id}"
    now = time.time()
    mem = _omni_games_memory.get(key)
    if not refresh and mem and mem["data"] is not None \
            and now - mem["ts"] < MEMORY_TTL:
        return mem["data"]

    try:
        rows = _omni_games_from_api(kind, refresh=refresh, limit=limit,
                                   account_id=account_id)
        _omni_games_memory[key] = {"ts": now, "data": rows}
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            atomic.write_text(_omni_cache_path(kind, account_id),
                              json.dumps({"ts": now, "games": rows}))
        except OSError:
            pass
        log.debug(f"{kind}: {len(rows)} game(s) for {account_id}")
        return rows
    except AccountError as e:
        if str(e).startswith("failed to fetch "):
            raise
        cached = _omni_disk_cache(kind, account_id)
        if cached:
            log.warning(f"{kind} refresh failed ({e}), using cached games "
                        f"for this account")
            rows = cached["games"]
            for row in rows:
                row["icon"] = _icon_path(row.get("universe_id"))
            _omni_games_memory[key] = {"ts": cached["ts"], "data": rows}
            return rows
        raise


def continue_games(refresh=False):
    return omni_games("continue", refresh=refresh)


def favourites_games(refresh=False):
    return omni_games("favourites", refresh=refresh)


def recommended_games(refresh=False):
    return omni_games("recommended", refresh=refresh)


def _as_int(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _normalize_game(row):
    uid = _as_int(row.get("universeId") or row.get("contentId") or row.get("id"))
    if not uid:
        return None
    creator = row.get("creatorName") or ""
    if not creator and isinstance(row.get("creator"), dict):
        creator = row["creator"].get("name", "")
    players = row.get("playerCount")
    if players is None:
        players = row.get("playing")
    return {"universe_id": uid,
            "place_id": _as_int(row.get("rootPlaceId")),
            "name": row.get("name") or f"Experience {uid}",
            "players": _as_int(players),
            "upvotes": _as_int(row.get("totalUpVotes")),
            "downvotes": _as_int(row.get("totalDownVotes")),
            "genre": row.get("genreL1") or row.get("genre_l1")
                     or row.get("genre") or "",
            "maturity": str(row.get("contentMaturity") or "").lower(),
            "creator": str(creator or ""),
            "icon": _icon_path(uid)}


def _enrich_games(games):
    ids = [g["universe_id"] for g in games if g["universe_id"]]
    details = {}
    for start in range(0, len(ids), 50):
        chunk = ids[start:start + 50]
        query = ",".join(str(u) for u in chunk)
        try:
            resp = _request(
                f"https://games.roblox.com/v1/games?universeIds={query}")
        except AccountError as e:
            log.debug(f"Game details unavailable: {e}")
            continue
        for row in resp.get("data", []):
            uid = _as_int(row.get("id"))
            if uid:
                details[uid] = row
    for g in games:
        detail = details.get(g["universe_id"])
        if not detail:
            continue
        if not g["place_id"]:
            g["place_id"] = _as_int(detail.get("rootPlaceId"))
        if not g["genre"]:
            g["genre"] = detail.get("genre_l1") or detail.get("genre") or ""
        if not g["players"] and detail.get("playing") is not None:
            g["players"] = _as_int(detail.get("playing"))
        if not g["creator"] and isinstance(detail.get("creator"), dict):
            g["creator"] = detail["creator"].get("name", "")
    return games


def discover_games(sort="top-playing-now", refresh=False):
    valid = {key for key, _label in GAME_SORTS}
    if sort not in valid:
        sort = GAME_SORTS[0][0]
    key = ("discover", sort)
    now = time.time()
    cached = _games_memory.get(key)
    if not refresh and cached and now - cached["ts"] < MEMORY_TTL:
        return cached["games"], None
    params = urllib.parse.urlencode({"sessionId": str(uuid.uuid4()),
                                     "sortId": sort,
                                     "device": "all",
                                     "country": "all",
                                     "age": "all"})
    resp = _request(f"{EXPLORE_URL}?{params}")
    games = []
    seen = set()
    for row in resp.get("games") or []:
        if not isinstance(row, dict):
            continue
        game = _normalize_game(row)
        if game and game["universe_id"] not in seen:
            seen.add(game["universe_id"])
            games.append(game)
    _games_memory[key] = {"ts": now, "games": games}
    return games, resp.get("nextPageToken") or None


def search_games(query, page_token="", refresh=False):
    query = str(query or "").strip()
    if not query:
        return discover_games(refresh=refresh)
    key = ("search", query.lower(), page_token or "")
    now = time.time()
    cached = _games_memory.get(key)
    if not refresh and cached and now - cached["ts"] < MEMORY_TTL:
        return cached["games"], cached["next"]
    params = {"pageType": "all", "searchQuery": query,
              "sessionId": str(uuid.uuid4())}
    if page_token:
        params["pageToken"] = page_token
    resp = _request(f"{SEARCH_URL}?{urllib.parse.urlencode(params)}")
    games = []
    seen = set()
    for group in resp.get("searchResults") or []:
        if not isinstance(group, dict):
            continue
        for row in group.get("contents") or []:
            if not isinstance(row, dict):
                continue
            kind = str(row.get("contentType")
                       or group.get("contentGroupType") or "game").lower()
            if kind != "game":
                continue
            game = _normalize_game(row)
            if game and game["universe_id"] not in seen:
                seen.add(game["universe_id"])
                games.append(game)
    _enrich_games(games)
    next_token = resp.get("nextPageToken") or None
    _games_memory[key] = {"ts": now, "games": games, "next": next_token}
    return games, next_token


def fetch_all(refresh=False, timeout=20):
    now = time.time()
    if not refresh and _memory["data"] and now - _memory["ts"] < MEMORY_TTL:
        return _memory["data"]

    try:
        user = current_user()
        accounts = switcher_accounts()
        for account in accounts:
            account["active"] = account["id"] == str(user["id"])
            if account["active"] and not account["display_name"]:
                account["display_name"] = user["display_name"]
        friends = friend_list(user["id"])
        presence = presence_map([f["id"] for f in friends] + [user["id"]])
        avatars = download_avatars(
            [f["id"] for f in friends] + [user["id"]]
            + [a["id"] for a in accounts if a["id"].isdigit()])
        data = {"user": user, "accounts": accounts, "friends": friends,
                "presence": presence, "avatars": avatars, "ts": now}
    except AccountError as e:
        cached = _disk_cache()
        if cached:
            log.warning(f"Account refresh failed ({e}), using cached data")
            return cached
        raise

    _memory.update(ts=now, data=data)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        atomic.write_text(PROFILE_CACHE, json.dumps(data))
    except OSError:
        pass
    log.debug(f"Account: {user['name']}, {len(friends)} friends, "
              f"{sum(1 for p in presence.values() if p['type'] == IN_GAME)} in game")
    return data


def _disk_cache():
    if not _memory["data"]:
        try:
            data = json.loads(PROFILE_CACHE.read_text())
            if isinstance(data, dict) and time.time() - data.get("ts", 0) < DISK_TTL:
                _memory.update(ts=data["ts"], data=data)
                return data
        except (OSError, UnicodeError, ValueError):
            pass
    return _memory["data"]
