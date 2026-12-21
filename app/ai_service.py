import os
import re
import json
import time
import base64
import asyncio
import random
import httpx
import fitz
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from app.database import get_db, log_event
from app.models import AIAnalysisResult, AIDeductionSuggestion, AIAnnotationSuggestion, AIChatMessage, AIChatResponse

DEFAULT_PHYSICS_GUIDELINES = """
ZÁVAZNÁ METODIKA PRO HODNOCENÍ FYZIKÁLNÍCH PROTOKOLŮ (vychází z oficiálních pokynů garantů a prezentace "Nejčastější chyby v protokolech"):

1. OBECNÉ ZÁSADY A STRUKTURA HODNOCENÍ:
- Objektivní, detailní, ale spravedlivé posouzení.
- STYL OSLOVENÍ (TYKÁNÍ): Ve všech anotacích, komentářích pro studenta, důvodech srážek i celkovém souhrnu studentovi VŽDY TYKEJ (2. osoba jednotného čísla: "doplň", "oprav", "zaokrouhli", "rozeber", "používej"), NIKDY mu nevykej ("doplňte", "opravte", "zaokrouhlete", "používejte")!
- Typické známky z protokolů bývají B a C (celkem 7.5 až 8.75 b ze 10 b). Cílem je poskytnout studentovi maximálně bohatou zpětnou vazbu k textu (mnoho konkrétních anotací), ale nezničit známku nesmyslným sčítáním drobných srážek!
- Pokud se stejná drobná formální chyba opakuje (např. chybějící mezera před jednotkou nebo chybně uvedené platné cifry na více místech): v textu označ KAŽDÝ výskyt (30 až 50+ anotací), ale v bodování vytvoř JEDNU SOUHRNNOU srážku za danou kategorii (např. -0.125 b nebo -0.25 b celkem), aby student neztratil body za jednu opakující se drobnost.
- Bodové hodnocení (celkem max 10.0 b, srážky VÝHRADNĚ v násobcích 0.125 b: 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 1.0):
  * Výsledky (0.0 až 3.0 b): splnění všech úkolů ze zadání, správný postup, mezivýsledky, parametry fitu s nejistotami.
  * Diskuze (0.0 až 3.0 b): fyzikální rozbor výsledků, porovnání s tabulkou v σ, analýza systematických a náhodných chyb.
  * Formát a styl (0.0 až 2.0 b): pevná osnova, akademický styl, grafy s popisky, citace všech tabulek a grafů v textu.
  * Chyby a nejistoty (0.0 až 2.0 b): nejistoty u všech veličin, errorbary v grafech, správné zaokrouhlení.

2. POVINNÁ STRUKTURA A OSNOVA (pořadí nelze měnit):
- Hlavička → Pracovní úkoly → Použité přístroje (pomůcky) → Teoretický úvod → Postup měření → Vypracování → Diskuze → Závěr → Literatura → Přílohy.
- Pracovní úkoly se opisují ze zadání DOSLOVA (žádné parafrázování ani vymýšlení).
- Použité přístroje: uvedeny pouze skutečně použité pomůcky a přístroje.
- Teoretický úvod: vlastními slovy (max půl strany), vysvětlit fyzikální podstatu jevu (ne jen vzorce fitu). Všechny vzorce mají číslo (1), je na ně v textu odkazováno a jsou součástí věty: za vzorcem MUSÍ být čárka nebo tečka. Pokud po vzorci následuje výčet veličin se slovem "kde", musí být bezprostředně za vzorcem čárka a pokračování malým písmenem ", kde ...". Chybějící čárka před ", kde" nebo velké "Kde" je závažná syntaktická a typografická chyba. Všechny symboly ve vzorcích musí být definovány.
- Postup měření: "kuchařka" v přítomném čase 1. os. mn. č. ("odečítáme polohu", "používáme"), ze které lze měření zopakovat (uvést počet opakování).
- Vypracování a výsledky: dohledatelné rovnice, mezivýsledky a naměřená data.
- Literatura: patří VŽDY PŘED přílohy! Citace dle ČSN ISO 690 (uvedení autorů, názvu, roku, u webu datum citace).
- Přílohy: grafy a rozsáhlé tabulky mohou být v příloze.

3. AKADEMICKÝ STYL, GRAMATIKA A JAZYK (CZ i SK):
- Protokol může být v češtině nebo slovenštině. Jazyk komentářů a hodnocení VŽDY přizpůsob jazyku protokolu!
- Osoba a čas:
  * Teoretický úvod, Vypracování, Diskuze: výhradně 3. osoba, trpný rod (CZ: "hodnota byla určena fitem", SK: "hodnota bola určená fitom").
  * Postup měření: 1. os. mn. č., přítomný čas (CZ: "měříme čas", SK: "meriame čas").
  * Závěr: minulý čas (CZ: "změřili jsme", SK: "zmerali sme").
  * PŘÍSNÝ ZÁKAZ 1. osoby jednotného čísla ("změřil jsem", "vyšlo mi", "bych nedával")!
- ZÁKAZ TYPOGRAFICKÝCH A INDEXOVÝCH HALUCINACÍ VE VZORCÍCH:
  * Surový text extrahovaný z PDF ztrácí formátování LaTeXové sazby (dolní a horní indexy, mikro-mezery u exponentů a fonty). Ve vysázeném PDF jsou tyto vzorce (např. m₂c₂ nebo jednotky K⁻¹) vysázeny korektně!
  * PŘÍSNÝ ZÁKAZ kritizovat dolní či horní indexy ve vzorcích a chemických vzorcích (např. m2c2, t1, t2, K-1, H2O), chybějící mezery bezprostředně navazující na matematické indexy či tečky vzorců a kurzívu písem. Tyto zdánlivé chyby vznikají pouze extrakcí textu.
  * Soustřeď se na FAKTIČNOST A FYZIKU: platnost použitých rovnic, fyzikální odvození, správnost jednotek a řádů veličin.
  * Formát zápisu výsledků: (hodnota ± chyba) · 10ⁿ jednotka (např. (9,36 ± 0,08) · 10⁻³ kg·m²). V českém a slovenském textu se používá desetinná čárka.
  * FORMULACE A SROZUMITELNOST: Pokud věta v textu skutečně nedává smysl, je formulačně zmatená, neúplná nebo gramaticky vadná, označ ji a navrhni srozumitelnou akademickou opravu. Žádné zapomenuté zbytky kódu z LaTeXu / Pythonu ani nepřeložené anglické popisky.

4. ZAOKROUHLOVÁNÍ A CHYBY MĚŘENÍ:
- Chyba/nejistota měření se zaokrouhluje na 1 PLATNOU CIFRU (výjimečně 2, pouze pokud začíná číslicí 1).
- Výsledná hodnota MUSÍ končit na stejném řádovém místě jako její chyba: např. (12,345 ± 0,2) m/s je špatně, správně je (12,3 ± 0,2) m/s.
- Víc cifer neznamená přesnější měření! Zbytečná desetinná místa bez chyby jsou hrubou chybou.
- Každá naměřená i vypočtená hodnota MUSÍ mít svou chybu (včetně vah, barometru, stopek).
- Opakované měření: pod tabulkou uvést aritmetický průměr a jeho chybu, např. ε̄_d = (3,13 ± 0,03) rad·s⁻², a odkázat na vzorec.
- Převody jednotek a řád výsledku: zkontrolovat fyzikální smysl a řád (např. 1000,7 hPa = 100 070 Pa).

5. GRAFY A TABULKY:
- Všechny chybové úsečky v grafech se nazývají ERRORBARY a jsou povinné u všech naměřených bodů.
- Graf má sdělit závislost, ne zdobit:
  * Nadpis nepatří do plochy grafu, ale pod graf jako popisek "Obr. N. ...".
  * Osy musí obsahovat symbol veličiny a jednotku v hranatých závorkách: např. T [s], v [m·s⁻¹].
  * Body nesmí být spojeny lomenou čarou ("spojnice bodů"), ale pouze fyzikálně zdůvodněným fitem.
  * U rovnice fitu musí být uvedeny CHYBY VŠECH PARAMETRŮ FITU (ne surový vzorec z Excelu).
  * PŘÍSNÝ ZÁKAZ vyžadovat nebo hodnotit koeficient determinace (R² / R^2 / R2) u fitů a grafů! V našem praktiku se R² nepoužívá ani nevyžaduje – chybějící R² NENÍ chyba, nikdy za něj nestrhávej body, nezmiňuj ho v anotacích ani v souhrnu!
  * Grafy mohou být v příloze.
  * KAŽDÝ graf a tabulka MUSÍ být citována a diskutována v souvislém textu (např. "jak je vidět na Obr. 1", "hodnoty v Tab. 2"). Tabulky i grafy musí mít popisky schopné vysvětlit obsah samostatně.

6. DISKUZE VÝSLEDKŮ:
- Zákaz obecných výmluv: "lidský faktor", "chyba měřidla" nebo "zastaralý přístroj" NENÍ VYSVĚTLENÍ!
- Diskuze musí obsahovat:
  * Kvantitativní porovnání s tabulkovou či referenční hodnotou – spočítat, o kolik σ se výsledek liší (počet směrodatných odchylek) nebo relativní odchylku v %.
  * Pojmenování konkrétních zdrojů chyb (tření, tepelné ztráty, reakční doba aparatury), odhad jejich velikosti a směru.
  * Návrh, jak se chybám příště vyhnout.
  * Porovnání statistických a systematických chyb.
- POVINNÁ SOUHRNNÁ ANOTACE DISKUZE: Na nadpis sekce Diskuze VŽDY umísti anotaci s komplexním rozborem chyb a nedostatků (co v diskuzi chybí, jaké fyzikální rozbory systematických chyb student zanedbal, jak kvantitativně porovnat výsledky se směrnou odchylkou a jaká opatření chybí). PŘÍSNÝ ZÁKAZ pochval a konstatování, co je v pořádku!

7. ZÁVĚR:
- Odpovědět na VŠECHNY pracovní úkoly ze zadání v původním pořadí, stručně, v minulém čase, s výsledky i chybami a jednotkami.
- Závěr nesmí tvrdit víc, než ukazují čísla (pokud se hypotéza nepotvrdila, poctivě to přiznat).
"""

def get_ai_setting(key: str, default: str = "") -> str:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
    cur.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
    row = cur.fetchone()
    conn.close()
    if row and row[0] is not None:
        return str(row[0]).strip()
    return default

def save_ai_setting(key: str, value: str):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT)")
    cur.execute("INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, str(value).strip()))
    conn.commit()
    conn.close()

def get_gemini_api_key(user: Optional[dict] = None) -> str:
    if user and user.get("custom_gemini_api_key"):
        return user["custom_gemini_api_key"].strip()
    val = get_ai_setting("gemini_api_key", "")
    if val:
        return val
    return os.environ.get("GEMINI_API_KEY", "").strip()

def save_gemini_api_key(key: str):
    save_ai_setting("gemini_api_key", key)

def get_gemini_paid_key(user: Optional[dict] = None) -> str:
    if user and user.get("custom_gemini_api_key_paid"):
        return user["custom_gemini_api_key_paid"].strip()
    val = get_ai_setting("gemini_api_key_paid", "")
    if val:
        return val
    return os.environ.get("GEMINI_API_KEY_PAID", "").strip()

def save_gemini_paid_key(key: str):
    save_ai_setting("gemini_api_key_paid", key)

def get_gemini_key_mode() -> str:
    mode = get_ai_setting("gemini_key_mode", "").strip().lower()
    if mode in ("free_then_paid", "free_only", "paid_only"):
        return mode
    free_k = get_gemini_api_key()
    paid_k = get_gemini_paid_key()
    if free_k and paid_k:
        return "free_then_paid"
    elif paid_k and not free_k:
        return "paid_only"
    return "free_only"

def save_gemini_key_mode(mode: str):
    m = (mode or "free_then_paid").strip().lower()
    if m in ("free_then_paid", "free_only", "paid_only"):
        save_ai_setting("gemini_key_mode", m)

def get_gemini_thinking_level(mode_type: str = "analysis") -> str:
    val = get_ai_setting("gemini_thinking_level", "").strip().upper()
    if val in ("MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"):
        return val
    return "HIGH" if mode_type == "chat" else "LOW"

def save_gemini_thinking_level(level: str):
    lvl = (level or "LOW").strip().upper()
    if lvl in ("MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"):
        save_ai_setting("gemini_thinking_level", lvl)

PAID_ONLY_GEMINI_MODELS = ("gemini-4-neon", "gemini-4-carbon", "gemini-helium")

def is_paid_only_gemini_model(model_name: Optional[str]) -> bool:
    m = (model_name or "").lower().strip()
    return any(pm in m for pm in PAID_ONLY_GEMINI_MODELS)

def build_gemini_generation_config(
    model_name: str,
    desired_level: Optional[str] = None,
    response_mime_type: str = "application/json",
    max_output_tokens: Optional[int] = None
) -> dict:
    """
    Builds generationConfig safely per model family so invalid thinkingLevel never causes HTTP 400.
    - gemini-4-carbon: supports LOW, MEDIUM, HIGH (clamp MINIMAL -> LOW, XHIGH -> HIGH; omit temperature)
    - gemini-4-neon / gemini-4-hydrogen (other gemini-4-*): supports LOW, MEDIUM, HIGH, XHIGH (clamp MINIMAL -> LOW; omit temperature)
    - gemini-3.8-*: supports LOW, MEDIUM, HIGH (clamp MINIMAL -> LOW, XHIGH -> HIGH; omit temperature)
    - gemini-3.6-*, gemini-3.5-*, gemini-3.1-*: supports MINIMAL, LOW, MEDIUM, HIGH (clamp XHIGH -> HIGH; omit temperature)
    - Legacy / *-latest aliases: include temperature: 0.35 only if needed and handle HTTP 400 defensively.
    - Sets maxOutputTokens to prevent unbounded 30k+ token generation and timeouts.
    """
    level = (desired_level or "LOW").strip().upper()
    if level not in ("MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"):
        level = "LOW"

    m = (model_name or "").lower().strip()

    max_tokens = max_output_tokens
    if max_tokens is None:
        if any(x in m for x in ("gemini-4", "gemini-helium", "gemini-3.8", "gemini-3.6", "gemini-3.5", "gemini-3.1")):
            max_tokens = 16384
        else:
            max_tokens = 8192

    if "gemini-4-carbon" in m:
        if level == "MINIMAL":
            clamped = "LOW"
        elif level == "XHIGH":
            clamped = "HIGH"
        else:
            clamped = level
        return {
            "response_mime_type": response_mime_type,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingLevel": clamped}
        }
    elif "gemini-4" in m or "gemini-helium" in m:
        clamped = "LOW" if level == "MINIMAL" else level
        return {
            "response_mime_type": response_mime_type,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingLevel": clamped}
        }
    elif "gemini-3.8" in m:
        if level == "MINIMAL":
            clamped = "LOW"
        elif level == "XHIGH":
            clamped = "HIGH"
        else:
            clamped = level
        return {
            "response_mime_type": response_mime_type,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingLevel": clamped}
        }
    elif any(x in m for x in ("gemini-3.6", "gemini-3.5", "gemini-3.1")):
        clamped = "HIGH" if level == "XHIGH" else level
        return {
            "response_mime_type": response_mime_type,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingLevel": clamped}
        }
    else:
        clamped = "HIGH" if level == "XHIGH" else level
        if clamped == "MINIMAL":
            clamped = "LOW"
        return {
            "response_mime_type": response_mime_type,
            "temperature": 0.35,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingLevel": clamped}
        }

def get_key_tiers_to_try(user: Optional[dict] = None, custom_key: Optional[str] = None) -> List[Tuple[str, str]]:
    """Returns list of (key_tier, api_key) pairs to try based on key_mode and available keys."""
    if custom_key and custom_key.strip():
        return [("custom", custom_key.strip())]

    free_key = get_gemini_api_key(user)
    paid_key = get_gemini_paid_key(user)
    mode = get_gemini_key_mode()

    tiers: List[Tuple[str, str]] = []
    if mode == "paid_only":
        if paid_key:
            tiers.append(("paid", paid_key))
        elif free_key:
            tiers.append(("free", free_key))
    elif mode == "free_only":
        if free_key:
            tiers.append(("free", free_key))
    else:  # "free_then_paid"
        if free_key:
            tiers.append(("free", free_key))
        if paid_key:
            tiers.append(("paid", paid_key))

    return tiers

def build_tier_model_plan(
    key_tiers: List[Tuple[str, str]],
    preferred_model: str,
    all_candidates: List[str],
    max_models_per_tier: int = 2
) -> Tuple[List[Tuple[str, str, str]], Optional[str]]:
    """
    Builds ordered list of (tier_name, api_key, model_name) attempts.
    - Paid-only models (gemini-4-neon, gemini-4-carbon) are NEVER attempted on the 'free' tier.
    - If preferred_model is paid-only and a 'paid' (or 'custom') key is present, prioritize paid tier first.
    - If preferred_model is paid-only and only a 'free' key is available, skip paid-only models and return a note.
    """
    pref = (preferred_model or "").strip()
    pref_is_paid_only = is_paid_only_gemini_model(pref)

    ordered_tiers = list(key_tiers)
    paid_skip_note: Optional[str] = None

    if pref_is_paid_only:
        has_paid = any(t in ("paid", "custom") for t, _ in ordered_tiers)
        if has_paid:
            ordered_tiers.sort(key=lambda pair: 0 if pair[0] in ("paid", "custom") else 1)
        else:
            paid_skip_note = (
                f"Model '{pref}' vyžaduje placený (Paid) Gemini API klíč — použit bezplatný záložní model."
            )

    plan: List[Tuple[str, str, str]] = []
    for tier_name, api_key in ordered_tiers:
        tier_models: List[str] = []
        source_list = ([pref] if pref else []) + [m for m in all_candidates if m != pref]
        for m in source_list:
            if tier_name == "free" and is_paid_only_gemini_model(m):
                continue
            if m not in tier_models:
                tier_models.append(m)
            if len(tier_models) >= max_models_per_tier:
                break
        for m in tier_models:
            plan.append((tier_name, api_key, m))

    return plan, paid_skip_note

def extract_gemini_response_text(data: dict) -> Tuple[Optional[str], Optional[str]]:
    """
    Safely extracts text content from Gemini API response dictionary.
    Returns (text_content, error_message).
    """
    if not isinstance(data, dict):
        return None, "Neplatný formát odpovědi (není JSON slovník)."

    candidates = data.get("candidates")
    if not candidates or not isinstance(candidates, list) or len(candidates) == 0:
        feedback = data.get("promptFeedback", {})
        block_reason = feedback.get("blockReason")
        if block_reason:
            return None, f"Dotaz byl zablokován bezpečnostním filtrem Gemini ({block_reason})."
        return None, "Model Gemini vrátil prázdný seznam kandidátů (žádná odpověď)."

    cand = candidates[0]
    if not isinstance(cand, dict):
        return None, "Kandidát v odpovědi nemá platný formát."

    finish_reason = cand.get("finishReason")
    if finish_reason in ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT"):
        return None, f"Odpověď modelu byla zablokována bezpečnostním filtrem ({finish_reason})."

    content = cand.get("content", {})
    if not isinstance(content, dict):
        if finish_reason == "MAX_TOKENS":
            return None, "Odpověď modelu byla useknuta z důvodu dosažení maximálního počtu tokenů (MAX_TOKENS)."
        return None, f"Chybí obsah v odpovědi kandidáta (finishReason: {finish_reason or 'neuveden'})."

    parts = content.get("parts", [])
    if not parts or not isinstance(parts, list) or len(parts) == 0:
        if finish_reason == "MAX_TOKENS":
            return None, "Odpověď modelu byla useknuta z důvodu dosažení maximálního počtu tokenů (MAX_TOKENS)."
        return None, f"Odpověď modelu neobsahuje žádné části (finishReason: {finish_reason or 'neuveden'})."

    text_candidates = []
    for p in parts:
        if isinstance(p, dict):
            # Skip internal thinking/reasoning monologue parts
            if p.get("thought") is True:
                continue
            txt = p.get("text", "")
            if txt and str(txt).strip():
                text_candidates.append(str(txt).strip())

    if not text_candidates:
        # Fallback: check all parts
        for p in parts:
            if isinstance(p, dict) and p.get("text"):
                text_candidates.append(str(p.get("text")).strip())

    if not text_candidates:
        if finish_reason == "MAX_TOKENS":
            return None, "Odpověď modelu byla useknuta z důvodu dosažení maximálního počtu tokenů (MAX_TOKENS)."
        return None, f"V odpovědi modelu chybí text (finishReason: {finish_reason or 'neuveden'})."

    text_val = "\n".join(text_candidates)
    if not text_val or not str(text_val).strip():
        return None, f"Textová odpověď modelu je prázdná (finishReason: {finish_reason or 'neuveden'})."

    return str(text_val).strip(), None

def sanitize_ai_log_text(text: Any) -> str:
    """Strips API keys or sensitive query params from error/log strings so raw keys are never logged or exposed."""
    s = str(text or "")
    s = re.sub(r'([?&]key=)[^&\s"\']+', r'\1[REDACTED]', s)
    s = re.sub(r'\b(AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-\.]{20,})\b', '[REDACTED_KEY]', s)
    return s

def format_gemini_response_meta(data: Any) -> str:
    """Extracts finishReason and token usageMetadata from a Gemini API response for diagnostic logging."""
    if not isinstance(data, dict):
        return ""
    parts = []
    try:
        cands = data.get("candidates") or []
        if cands and isinstance(cands[0], dict):
            fr = cands[0].get("finishReason")
            if fr:
                parts.append(f"finish={fr}")
    except Exception:
        pass
    usage = data.get("usageMetadata")
    if isinstance(usage, dict):
        tok_bits = []
        if usage.get("promptTokenCount") is not None:
            tok_bits.append(f"in:{usage['promptTokenCount']}")
        if usage.get("candidatesTokenCount") is not None:
            tok_bits.append(f"out:{usage['candidatesTokenCount']}")
        if usage.get("thoughtsTokenCount") is not None:
            tok_bits.append(f"think:{usage['thoughtsTokenCount']}")
        if tok_bits:
            parts.append("tokens=" + "/".join(tok_bits))
    return ", ".join(parts)

# In-memory live progress tracker for running background AI analyses (per protocol_id)
AI_ANALYSIS_PROGRESS: Dict[int, Dict[str, Any]] = {}

def set_ai_progress(
    proto_id: int,
    stage: str,
    stage_label: str,
    model: Optional[str] = None,
    attempt: Optional[int] = None,
    thinking_level: Optional[str] = None,
    key_tier: Optional[str] = None,
    reset_timer: bool = False
) -> None:
    now = time.time()
    prev = AI_ANALYSIS_PROGRESS.get(proto_id)
    started_at = now if (reset_timer or not prev or not prev.get("started_at")) else prev["started_at"]
    AI_ANALYSIS_PROGRESS[proto_id] = {
        "stage": stage,
        "stage_label": stage_label,
        "model": model or (prev.get("model") if prev and not reset_timer else None),
        "attempt": attempt if attempt is not None else (prev.get("attempt") if prev and not reset_timer else None),
        "thinking_level": thinking_level or (prev.get("thinking_level") if prev and not reset_timer else None),
        "key_tier": key_tier or (prev.get("key_tier") if prev and not reset_timer else None),
        "started_at": started_at,
        "updated_at": now,
    }

def get_ai_progress(proto_id: int) -> Optional[Dict[str, Any]]:
    info = AI_ANALYSIS_PROGRESS.get(proto_id)
    if not info:
        return None
    elapsed = max(0, int(time.time() - float(info.get("started_at", time.time()))))
    return {
        "stage": info.get("stage", "analyzing"),
        "stage_label": info.get("stage_label", "Probíhá analýza protokolu..."),
        "model": info.get("model"),
        "attempt": info.get("attempt"),
        "thinking_level": info.get("thinking_level"),
        "key_tier": info.get("key_tier"),
        "started_at": info.get("started_at"),
        "elapsed_seconds": elapsed,
    }

def clear_ai_progress(proto_id: int) -> None:
    AI_ANALYSIS_PROGRESS.pop(proto_id, None)

def repair_json_latex(raw: str) -> str:
    """
    Escapes unescaped LaTeX backslashes in JSON strings emitted by LLMs (e.g. \\frac, \\text, \\right, \\sqrt, \\sigma)
    so that standard JSON escape sequences (\\f -> form feed, \\r -> carriage return, \\t -> tab, \\b -> backspace)
    and invalid escape chars do not corrupt mathematical formulas.
    """
    cleaned = (raw or "").strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    # Escape LaTeX command backslashes that would otherwise be parsed as JSON escapes or cause syntax errors:
    # \f -> \frac, \footnotesize, etc.
    cleaned = re.sub(r"(?<!\\)\\f(?=[a-zA-Z])", r"\\\\f", cleaned)
    # \b -> \beta, \bar, \begin, etc.
    cleaned = re.sub(r"(?<!\\)\\b(?=[a-zA-Z])", r"\\\\b", cleaned)
    # \r -> \right, \rho, \rangle, etc.
    cleaned = re.sub(r"(?<!\\)\\r(?=[a-zA-Z])", r"\\\\r", cleaned)
    # \t -> \text, \theta, \tau, \times, \to, \tan, \tilde, \triangle, \top, etc.
    cleaned = re.sub(r"(?<!\\)\\t(?=[a-zA-Z])", r"\\\\t", cleaned)
    # \u not followed by 4 hex digits (e.g. \uparrow, \underline, \underbrace, \upsilon)
    cleaned = re.sub(r"(?<!\\)\\u(?![0-9a-fA-F]{4})", r"\\\\u", cleaned)
    # \n followed by specific LaTeX command names (nabla, nu, neq, neg, notin, ne)
    cleaned = re.sub(r"(?<!\\)\\n(?=(?:abla|u|eq|eg|otin|e|ot|atural)\b)", r"\\\\n", cleaned)
    # Any other backslash not followed by valid JSON escape char (" \ / b f n r t u)
    cleaned = re.sub(r"(?<!\\)\\(?![/\"\\bfnrtu])", r"\\\\", cleaned)
    return cleaned

def clean_decoded_obj(val: Any) -> Any:
    """Recursively cleans any residual control characters in decoded JSON values caused by unescaped LaTeX."""
    if isinstance(val, str):
        s = val
        if "\x0c" in s:
            s = s.replace("\x0crac", "\\frac").replace("\x0c", "")
        if "\x08" in s:
            s = s.replace("\x08ar", "\\bar").replace("\x08eta", "\\beta").replace("\x08", "")
        s = re.sub(r"\t(?=(?:ext|heta|au|imes|o\b|an|ilde|riangle))", r"\\t", s)
        s = re.sub(r"\r(?=(?:ight|ho|angle|ef))", r"\\r", s)
        return s
    elif isinstance(val, dict):
        return {k: clean_decoded_obj(v) for k, v in val.items()}
    elif isinstance(val, list):
        return [clean_decoded_obj(x) for x in val]
    return val

def robust_json_loads(text: str) -> dict:
    """
    Safely parses JSON emitted by Gemini / LLMs, automatically stripping code fences
    and repairing unescaped LaTeX backslashes (e.g. \\sigma, \\Delta, \\frac, \\text) that cause
    json.decoder.JSONDecodeError: Invalid \\escape or control char corruption.
    """
    cleaned = repair_json_latex(text)

    try:
        return clean_decoded_obj(json.loads(cleaned))
    except Exception:
        pass

    # Try extracting outermost JSON object {...}
    match = re.search(r'(\{[\s\S]*\})', cleaned)
    if match:
        try:
            return clean_decoded_obj(json.loads(match.group(1)))
        except Exception:
            pass

    # Final attempt with strict=False
    try:
        return clean_decoded_obj(json.loads(cleaned, strict=False))
    except Exception as ex:
        raise ValueError(f"Nelze analyzovat JSON z odpovědi AI modelu: {ex}")

def get_ai_provider(user: Optional[dict] = None) -> str:
    if user and user.get("custom_ai_provider"):
        return user["custom_ai_provider"].strip().lower()
    return get_ai_setting("ai_provider", "gemini").strip().lower()

def get_openai_settings(user: Optional[dict] = None) -> dict:
    base_url = (user.get("custom_openai_base_url") if user else None) or get_ai_setting("openai_base_url", "https://api.groq.com/openai/v1")
    api_key = (user.get("custom_openai_api_key") if user else None) or get_ai_setting("openai_api_key", "")
    model = (user.get("custom_openai_model") if user else None) or get_ai_setting("openai_model", "llama-3.3-70b-versatile")
    return {
        "base_url": (base_url or "https://api.groq.com/openai/v1").rstrip("/"),
        "api_key": (api_key or "").strip(),
        "model": (model or "llama-3.3-70b-versatile").strip()
    }

async def call_openai_compatible(
    messages: List[dict],
    temperature: float = 0.2,
    json_mode: bool = False,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float = 90.0,
    user: Optional[dict] = None
) -> dict:
    cfg = get_openai_settings(user)
    b_url = (base_url or cfg["base_url"]).rstrip("/")
    key = (api_key or cfg["api_key"]).strip()
    mdl = (model or cfg["model"]).strip()

    if not key:
        raise ValueError("Chybí API klíč pro OpenAI-kompatibilního providera. Zadejte jej prosím v Nastavení -> AI Asistent.")

    endpoint = f"{b_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }

    body: Dict[str, Any] = {
        "model": mdl,
        "messages": messages,
        "temperature": temperature
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}

    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(endpoint, headers=headers, json=body)
        if resp.status_code != 200:
            err_text = resp.text
            try:
                err_json = resp.json()
                err_text = err_json.get("error", {}).get("message", err_text)
            except Exception:
                pass
            raise RuntimeError(f"Chyba AI API ({resp.status_code}): {err_text}")

        data = resp.json()
        raw_content = data["choices"][0]["message"]["content"]
        return {
            "content": raw_content,
            "model": data.get("model", mdl)
        }

def get_candidate_models(preferred: Optional[str] = None) -> List[str]:
    pref = (preferred or get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-3.8-flash")).strip()
    candidates = []
    if pref:
        candidates.append(pref)
    for m in [
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-latest",
        "gemini-flash-lite-latest"
    ]:
        if m not in candidates:
            candidates.append(m)
    return candidates

async def generate_task_rubric(raw_text: str, task_name: str, task_number: int, user: Optional[dict] = None) -> str:
    """Uses Gemini or OpenAI-compatible provider to synthesize an uploaded task manual into a concise, high-value evaluation rubric for AI grading."""
    provider = get_ai_provider(user)

    prompt = f"""Jsi vedoucí fyzikálního praktika na univerzitě.
Dostal jsi oficiální návod / zadání k laboratorní úloze:
Úloha {task_number}: {task_name}

TEXT NÁVODU K ÚLOZE:
{raw_text[:35000]}

TVŮJ ÚKOL:
Z tohoto návodu vytvoř stručný, přehledný, strukturovaný a nekompromisní HODNOTÍCÍ MANUÁL pro asistenta a AI, podle kterého se budou opravovat a bodovat studentské protokoly.

Vygeneruj text v češtině s touto pevnou strukturou:
1. CÍL A PRINCIP ÚLOHY:
   - Co přesně má student změřit, ověřit a stanovit.
2. POVINNÉ VÝSTUPY (TABULKY A GRAFY):
   - Které tabulky naměřených dat musí protokol obsahovat (jaké veličiny a jednotky).
   - Jaké grafy musí student sestrojit (co je na ose x a ose y, jaká křivka se fituje).
3. VÝPOČTY, VZORCE A NEJISTOTY:
   - Klíčové vztahy pro zpracování dat.
   - Jaké nejistoty (statistické typu A, z dělení stupnice typu B) musí být spočteny.
4. KRITICKÉ BODY A ČASTÉ CHYBY (na co se přísně zaměřit při opravování):
   - Pravidla zaokrouhlování (nejistoty na 1-2 platné číslice, shoda řádu výsledku).
   - Co nesmí chybět v diskuzi (srovnání s tabulkovou hodnotou, konkrétní systematické vlivy měřicí aparatury).
   - Typické chyby studentů u této konkrétní úlohy.
   - Poznámka: Koeficient determinace (R²) se v praktiku nevyžaduje – nikdy ho do hodnoticího manuálu neuváděj jako požadavek.

Napiš to stručně, jasně, v bodech a odrážkách, bez zbytečné omáčky.
"""

    if provider == "openai_compatible":
        try:
            res = await call_openai_compatible(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                user=user,
                timeout=60.0
            )
            rubric = res.get("content", "").strip()
            if rubric:
                return rubric
        except Exception as e:
            print(f"Error generating rubric with OpenAI provider: {e}")

    key_tiers = get_key_tiers_to_try(user)
    if not key_tiers:
        return raw_text[:20000]

    preferred_model = (get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-3.8-flash")).strip()
    all_candidates = get_candidate_models(preferred_model)
    plan, _ = build_tier_model_plan(key_tiers, preferred_model, all_candidates, max_models_per_tier=3)
    for tier_name, api_key, m in plan:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
        cfg = build_gemini_generation_config(m, "LOW", "text/plain", max_output_tokens=8192)
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(url, json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": cfg
                })
                if resp.status_code == 400 and "thinkingConfig" in cfg:
                    resp = await client.post(url, json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"response_mime_type": "text/plain", "temperature": 0.2}
                    })
                if resp.status_code == 200:
                    data = resp.json()
                    rubric, extract_err = extract_gemini_response_text(data)
                    if rubric:
                        return rubric
        except Exception as e:
            print(f"Error generating rubric with {m} ({tier_name}):", e)
            continue
    return raw_text[:20000]

async def run_background_ai_analysis(
    proto_id: int,
    mode: str = "merge",
    custom_key: Optional[str] = None,
    custom_model: Optional[str] = None,
    language: Optional[str] = None,
    thinking_level: Optional[str] = None,
    user: Optional[dict] = None
):
    """Run AI analysis asynchronously in background and store proposals in database."""
    set_ai_progress(proto_id, "preparing", "Připravuji PDF a pokyny pro AI...", reset_timer=True)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE protocols SET ai_status = 'analyzing' WHERE id = ?", (proto_id,))
    conn.commit()
    conn.close()

    try:
        res = await analyze_protocol(
            proto_id,
            custom_key=custom_key,
            custom_model=custom_model,
            language=language,
            user=user,
            thinking_level=thinking_level
        )

        set_ai_progress(proto_id, "saving", "Ukládám výsledky analýzy do databáze...")
        conn = get_db()
        cur = conn.cursor()

        # If mode == 'merge', combine with existing unapproved proposals if any
        if mode == "merge":
            cur.execute("SELECT ai_proposals_json FROM protocols WHERE id = ?", (proto_id,))
            existing_row = cur.fetchone()
            if existing_row and existing_row["ai_proposals_json"]:
                try:
                    existing_data = json.loads(existing_row["ai_proposals_json"])
                    res = merge_ai_results(existing_data, res)
                except Exception as ex:
                    print("Error merging AI proposals in background:", ex)

        dumped = res.model_dump() if hasattr(res, "model_dump") else res.dict()
        cur.execute("UPDATE protocols SET ai_proposals_json = ?, ai_status = 'ready' WHERE id = ?", (json.dumps(dumped, ensure_ascii=False), proto_id))
        conn.commit()
        conn.close()
        clear_ai_progress(proto_id)

        if user:
            log_event(
                level="INFO",
                category="ai",
                user_id=user.get("id"),
                user_name=user.get("username", "system"),
                action="ai_analysis",
                details=f"Dokončena AI analýza (na pozadí) pro protokol #{proto_id}"
            )
    except Exception as e:
        err_msg = str(e)
        print(f"Background AI analysis failed for protocol {proto_id}:", err_msg)
        conn = get_db()
        cur = conn.cursor()
        err_payload = json.dumps({"error": err_msg, "failed_at": datetime.now().isoformat()}, ensure_ascii=False)
        cur.execute("UPDATE protocols SET ai_status = 'failed', ai_proposals_json = ? WHERE id = ?", (err_payload, proto_id))
        conn.commit()
        conn.close()
        clear_ai_progress(proto_id)

async def analyze_protocol(
    proto_id: int, 
    custom_key: Optional[str] = None, 
    custom_model: Optional[str] = None, 
    language: Optional[str] = None, 
    user: Optional[dict] = None,
    thinking_level: Optional[str] = None
) -> AIAnalysisResult:
    provider = get_ai_provider(user)

    target_lang = (language or get_ai_setting("ai_language", "cs")).strip().lower()
    if target_lang == "sk":
        lang_directive = "JAZYK VÝSTUPŮ: Veškeré komentáře ('comment'), důvody srážek ('reason') i celkový souhrn ('summary') generuj striktně a výhradně ve SLOVENŠTINĚ."
    elif target_lang == "en":
        lang_directive = "LANGUAGE OF SUGGESTIONS: Generate all comments ('comment'), deduction reasons ('reason'), and the summary ('summary') strictly and exclusively in ENGLISH."
    elif target_lang == "auto":
        lang_directive = "JAZYK VÝSTUPŮ: Jazyk komentářů, srážek i souhrnu přizpůsob jazyku protokolu (čeština nebo slovenština)."
    else:
        lang_directive = "JAZYK VÝSTUPŮ: Veškeré komentáře ('comment'), důvody srážek ('reason') i celkový souhrn ('summary') generuj striktně a výhradně v ČEŠTINĚ."

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT p.*, m.name as measurement_name, m.number as measurement_number, m.code as measurement_code, m.instructions_text as measurement_instructions
    FROM protocols p
    JOIN measurements m ON p.measurement_id = m.id
    WHERE p.id = ?
    """, (proto_id,))
    row = cur.fetchone()

    # Load active teacher deduction presets from DB
    preset_rows = []
    try:
        cur.execute("SELECT category, pts, text FROM presets WHERE type = 'deduction' ORDER BY category, pts DESC")
        preset_rows = cur.fetchall()
    except Exception as e:
        print("Error fetching presets:", e)
    conn.close()

    if not row:
        raise ValueError("Protokol nenalezen")

    source_path = row["source_path"]
    if not source_path or not os.path.isfile(source_path):
        raise ValueError("Soubor protokolu nebyl nalezen na disku")

    doc = fitz.open(source_path)
    total_pages = len(doc)

    pdf_b64 = None
    try:
        with open(source_path, "rb") as f:
            pdf_bytes = f.read()
        if len(pdf_bytes) <= 20 * 1024 * 1024:
            pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    except Exception as e:
        print(f"Error reading PDF bytes for multimodal Gemini input: {e}")

    pages_text = []
    for idx, page in enumerate(doc):
        t = page.get_text()
        pages_text.append(f"--- STRANA {idx + 1} ---\n{t}")
    combined_text = "\n\n".join(pages_text)

    instructions = ""
    try:
        instructions = (row["measurement_instructions"] or "").strip()
    except Exception:
        pass
    instructions_block = f"\nMETODICKÉ POKYNY A ZADÁNÍ ÚLOHY:\n{instructions}\n" if instructions else ""

    presets_block = ""
    if preset_rows:
        p_lines = [f"- [{r['category'].upper()}] -{r['pts']} b: {r['text']}" for r in preset_rows]
        presets_block = "\nTYPICKÉ PŘEDVOLBY A ČASTÉ CHYBY NASTAVENÉ VYUČUJÍCÍM (Použij přednostně tyto formulace a přesné bodové sazby, pokud student udělal odpovídající chybu):\n" + "\n".join(p_lines) + "\n"

    # Call Gemini via REST API with candidate models
    prompt = f"""Jsi vedoucí fyzikálního praktika (garant předmětů FPRA1, FPRA2, ZFM2).
Tvým úkolem je detailně, nekompromisně a systematicky projít odevzdaný studentský laboratorní protokol, najít VŠECHNY faktické, konceptuální, formátové, typografické a syntaktické chyby a poskytnout studentovi maximálně bohatou a precizní zpětnou vazbu.

{lang_directive}

DŮLEŽITÉ POKYNY K HODNOCENÍ A VYHLEDÁVÁNÍ CHYB:
1. VYSOKÝ POČET NÁVRHŮ ANOTACÍ (EXHAUSTIVNÍ KONTROLA):
   - Vyhledej a označ v textu CO NEJVÍCE konkrétních chyb a nedostatků (usiluj o nalezení 15 až 40+ konkrétních míst k opravě, pokud jsou v textu nedostatky).
   - Nepřehlížej žádné drobné chyby! Zkontroluj každou větu, vzorec, číslo, jednotku, graf a tabulku.
2. INTERPUNKCE VZORCŮ A ZÁKAZ INDEXOVÝCH HALUCINACÍ (VELMI DŮLEŽITÉ!):
   - PŘÍSNÝ ZÁKAZ VYMEJŠLENÍ CHYB VE VZORCÍCH (INDEXY A MEZERY): Extrakce surového textu z PDF maže formátování indexů (např. m₂c₂ se extrahuje jako m2c2) a mezery u mocnin (např. K⁻¹.Tento). NIKDY nekritizuj chybějící dolní/horní indexy ve vzorcích a chemických značkách, kurzívu písma veličin ani chybějící mezery u matematických zápisů – ve vysázeném PDF jsou tyto prvky v pořádku!
   - INTERPUNKCE U VZORCŮ: Každý vzorec je součástí věty a musí mít odpovídající interpunkci (čárka nebo tečka na konci vzorce).
   - ČÁRKA PŘED ", kde": Pokud po samostatném vzorci následuje výčet veličin se slovem "kde", MUSÍ být za vzorcem čárka a pokračování malým písmenem ", kde ...". Chybějící čárka nebo velké "Kde" je závažná chyba.
   - SROZUMITELNOST A FORMULACE: Pokud je nějaká věta v textu skutečně nesrozumitelná, nedává smysl, má rozpadlý slovosled nebo obsahuje zakázanou 1. osobu jednotného čísla ("vyšlo mi"), označ ji a navrhni jasnou akademickou opravu.
   - DESETINNÁ ČÁRKA: V běžném textu se používá desetinná čárka (např. 3,14), nikoliv desetinná tečka.
3. GRAFY, TABULKY A KŘÍŽOVÉ ODKAZY:
   - Chybové úsečky v grafech se nazývají "errorbary" a jsou povinné u všech experimentálních bodů.
   - Všechny tabulky a grafy MUSÍ být citovány a diskutovány v souvislém textu (např. "jak je vidět na Obr. 1", "hodnoty v Tab. 2"). Tabulky i grafy musí mít popisky.
   - Osy grafů musí obsahovat symbol veličiny a jednotku v hranatých závorkách (např. T [s]).
   - U rovnice fitu musí být uvedeny chyby parametrů fitu. PŘÍSNÝ ZÁKAZ vyžadovat, hodnotit nebo zmiňovat koeficient determinace (R² / R^2 / R2) u fitů a grafů – v našem praktiku se R² nepoužívá, jeho absence NENÍ chyba, nikdy za něj nestrhávej body ani k němu nevytvářej anotace!
4. SOUHRNNÉ ANOTACE PRO HLAVNÍ SEKCE – VÝHRADNĚ KRITICKÝ ROZBOR NEDOSTATKŮ (PŘÍSNÝ ZÁKAZ POCHVAL!):
   - Na nadpis hlavní sekce protokolu umísti souhrnnou anotaci (search_text nastaven na název daného nadpisu) VÝHRADNĚ tehdy, pokud sekce obsahuje výhrady a nedostatky.
   - PŘÍSNÝ ZÁKAZ CHVÁLIT A KONSTATOVAT, CO JE V POŘÁDKU! Žádné úvody typu 'Teorie je zpracována dobře', 'Cíle jsou splněny', 'Diskuze je hezky napsaná'.
   - Komentář MUSÍ jít ihned k věcné kritice: co v dané sekci chybí, jaké fyzikální rozbory student opomněl, co má přeformulovat a jak chyby napravit.
   - Pokud je sekce bez chyb, vůbec ji nechval a nevytvářej k ní žádnou anotaci.
     * Úvod / Teoretický úvod (search_text: "Teoretický úvod" nebo "Úvod"): vypiš výhradně výhrady k teorii, chybějící principy jevu, chybějící číslování vzorců a nedefinované symboly.
     * Postup měření / Metodika (search_text: "Postup měření" nebo "Metodika"): zkritizuj nesprávný styl (zákaz 1. os. j. č., požadavek na 1. os. mn. č. přítomný čas), nedostatečnou reprodukovatelnost či neuvedený počet opakování.
     * Výsledky / Vypracování (search_text: "Výsledky" nebo "Vypracování"): zkritizuj nesplněné úkoly ze zadání, nedohledatelné mezivýsledky, chybějící jednotky nebo nedostatky v tabulkách a grafech.
     * Diskuze (search_text: "Diskuze" nebo "Diskusia"): nekompromisní rozbor chyb – absence porovnání s tabulkou v násobcích σ, nepřípustné výmluvy na lidský faktor místo rozboru systematických chyb aparatury, chybějící návrh opatření.
     * Závěr (search_text: "Závěr" nebo "Záver"): výtky k nezodpovězeným úkolům, nesprávnému zaokrouhlení, nesouladu čísel s naměřenými daty či chybějícím jednotkám.
5. MÍRNĚJŠÍ ZNÁMKOVÁNÍ (CÍLIT TYPICKY NA ZNÁMKY B A C):
   - Mnoho anotací v textu pomáhá studentovi se učit, ale nesmí zničit celkovou známku.
   - Seskupuj opakující se formální prohřešky v 'deductions' do rozumných souhrnných položek (např. jedna srážka -0.25 b za chybějící interpunkci u vzorců a mezery před jednotkami v celém protokolu).
6. STRIKTNÍ ZAMĚŘENÍ VÝHRADNĚ NA KRITIKU A CHYBY (ABSOLUTNÍ ZÁKAZ POCHVAL A PRÁZDNÝCH KONSTATOVÁNÍ):
   - V celkovém souhrnu ('summary'), v sekčních souhrnech i ve všech dílčích anotacích ('annotations') formuluj VÝHRADNĚ věcnou kritiku, nalezené nedostatky a instrukce k nápravě.
   - PŘÍSNÝ ZÁKAZ jakýchkoliv pochval, pozitivních hodnocení a konstatování, co student udělal dobře (např. 'úkoly jsou opsány správně', 'cíl je v pořádku', 'vzorec sedí', 'teoretický úvod je pěkný').
   - Anotace v textu slouží studentovi jako výtky k nápravě, nikoliv jako pochvalný list!
7. ANOTACE VÝHRADNĚ JAKO ZVÝRAZNĚNÍ (HIGHLIGHT):
   - Všechny položky v 'annotations' MUSÍ mít "type": "highlight".
8. TERMINOLOGIE:
   - Chybové úsečky v grafech striktně označuj pojmem "errorbary".
9. MULTIMODÁLNÍ VIZUÁLNÍ KONTROLA GRAFŮ A TABULEK (PŘÍMÉ PDF VSTUPY):
   - K dispozici máš originální vysázené PDF (připojené v datech) a zároveň extrahovaný text.
   - Využij vizuální vnímání PDF ke kontrole grafů (zda jsou vyneseny errorbary, zda osy mají symboly veličin a jednotky v hranatých závorkách, zda body nejsou spojeny lomenou čarou, zda je u fitu uvedena rovnice s chybami parametrů) a formátování tabulek.

ZADÁNÍ A HODNOTÍCÍ METODIKA ÚLOHY:
Úloha {row['measurement_number']}: {row['measurement_name']}
STUDENT: {row['student_name']}
{instructions_block}
{presets_block}
ZÁVAZNÁ KRITÉRIA PRO HODNOCENÍ:
{DEFAULT_PHYSICS_GUIDELINES}

SPECIÁLNÍ POŽADAVKY NA DETAIL A HLOUBKU KONTROLY (KONTROLUJ SYSTEMATICKY KAŽDOU STRANU):
1. KONTROLA CHYB V TEXTU: Projdi systematicky celý protokol od 1. do poslední strany a označ každou skutečnou chybu.
2. VÝSLEDKY A VYPRACOVÁNÍ (max 3.0 b):
   - Zkontroluj splnění VŠECH bodů ze zadání.
   - Zkontroluj jednotky ve všech tabulkách, vzorcích a grafech.
   - Jsou grafy kompletní? Mají grafy popsány obě osy včetně jednotek v [ ]? Jsou vyneseny errorbary? Jsou uvedeny parametry fitu s nejistotami?
   - Nejsou data v grafu spojena lomenou čarou? Nemá graf titulek uvnitř plátna?
3. DISKUZE A ZÁVĚR (max 3.0 b):
   - Je diskuze pouze suchým výčtem naměřených čísel ze závěru? Pokud ano, strhni 0.25 b!
   - Chybí porovnání výsledku s tabulkovou nebo referenční hodnotou v počtu směrodatných odchylek σ či v %? Pokud ano, strhni body!
   - Používá student výmluvy na "chybu lidského faktoru", "nepřesné měřidlo", "zastaralý přístroj"? Zkritizuj to – v diskuzi musí být konkrétní fyzikální rozbor systematických chyb (tření, tepelné ztráty, reakční doba aparatury)!
4. CHYBY A ZAOKROUHLOVÁNÍ (max 2.0 b):
   - Platné cifry: Nejistota (chyba měření) smí mít maximálně 1 platnou číslici (2 pouze pokud začíná číslicí 1)!
   - Výsledná hodnota MUSÍ končit na stejném řádovém místě jako její nejistota (např. v = (12.3 ± 0.2) m/s).
   - Každé nesmyslné číslo s mnoha desetinnými místy v textu označ!
5. FORMÁT A AKADEMICKÝ STYL (max 2.0 b):
   - Je dodržena pevná osnova protokolu?
   - Je v textu odkaz na každý graf a tabulku?
   - Je dodržen akademický styl (3. osoba / trpný rod v úvodu a diskuzi, 1. os. mn. č. v postupu, zákaz 1. os. jednotného čísla)?
   - Vzorce mají čísla a interpunkci, symboly jsou definovány, reference citovány dle ČSN ISO 690 před přílohami.

PRAVIDLA PRO BODOVÉ SRÁŽKY:
- Bodové srážky musí být VÝHRADNĚ v násobcích 0.125 b (0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 1.0).
- Celkové skóre by u dokončených protokolů mělo typicky odpovídat známce B nebo C (cca 7.5 - 8.75 bodů).

TEXT ODEVZDANÉHO PROTOKOLU:
{combined_text[:35000]}

ODPOVĚZ VÝHRADNĚ VE FORMÁTU PŘÍSNÉHO JSON S TOUTO STRUKTUROU:
{{
  "scores": {{
    "vysledky": 2.625,
    "diskuze": 2.5,
    "format": 1.5,
    "chyby": 1.625,
    "total_points": 8.25
  }},
  "deductions": [
    {{
      "category": "chyby",
      "pts": 0.25,
      "reason": "Chybné zaokrouhlení výsledků a nejistot na více místech protokolu (chyba smí mít max 1-2 platné číslice a hodnota musí končit na stejném řádu)."
    }},
    {{
      "page": 2,
      "category": "diskuze",
      "pts": 0.25,
      "reason": "V diskuzi chybí kvantitativní porovnání výsledku v násobcích σ s tabulkovou hodnotou a rozbor systematických chyb aparatury."
    }},
    {{
      "page": 3,
      "category": "format",
      "pts": 0.25,
      "reason": "Graf 1 a Tabulka 2 nejsou referencovány v textu protokolu a graf obsahuje nevhodný titulek uvnitř obrázku."
    }},
    {{
      "page": 1,
      "category": "format",
      "pts": 0.125,
      "reason": "Neakademický styl vyjadřování (použita 1. osoba j.č. 'změřil jsem' místo neosobního pasiva)."
    }},
    {{
      "page": 3,
      "category": "chyby",
      "pts": 0.25,
      "reason": "V grafech zcela chybí errorbary pro naměřené body."
    }}
  ],
  "annotations": [
    {{
      "page": 2,
      "type": "highlight",
      "search_text": "Diskuze",
      "comment": "Souhrnné zhodnocení diskuze: V diskuzi chybí porovnání odchylky v násobcích σ s tabulkovou hodnotou a fyzikální rozbor systematických chyb aparatury (tření na dráze). Doporučuji doplnit kvantitativní zhodnocení a navrhnout opatření k minimalizaci chyb."
    }},
    {{
      "page": 1,
      "type": "highlight",
      "search_text": "9.812345",
      "comment": "Chyba zaokrouhlování: zaokrouhli výsledek na 1 až 2 platné číslice odpovídající nejistotě."
    }},
    {{
      "page": 2,
      "type": "highlight",
      "search_text": "chybou měření byl lidský faktor",
      "comment": "Lidský faktor není fyzikální vysvětlení – rozeber konkrétní vlivy (tření, reakční doba aparatury)."
    }},
    {{
      "page": 2,
      "type": "highlight",
      "search_text": "změřil jsem závislost",
      "comment": "Neakademický styl: používej neosobní trpný rod (např. 'byla změřena závislost')."
    }},
    {{
      "page": 3,
      "type": "highlight",
      "search_text": "Graf 1:",
      "comment": "Graf není v textu protokolu přímo referencován a postrádá errorbary."
    }}
  ],
  "summary": "Podrobný a konstruktivní souhrn hlavních nedostatků protokolu a doporučení pro studenta."
}}

ZÁVAZNÁ PRAVIDLA:
1. Srážky bodů musí být v násobcích 0.125 b!
2. Pro každou anotaci musí 'search_text' obsahovat PŘESNÝ fragment textu (2 až 6 po sobě jdoucích slov) přímo z odevzdaného protokolu na dané straně 'page'.
3. Všechny anotace MUSÍ mít type: "highlight".
4. Vytvoř anotace v textu POUZE pro skutečné chyby a nedostatky. Každá anotace musí studentovi věcně sdělovat, co má špatně a jak to opravit. Žádná prázdná konstatování ani komentáře k věcem, které jsou v pořádku.
5. STYL OSLOVENÍ (TYKÁNÍ): Ve všech komentářích ('comment'), důvodech srážek ('reason') i souhrnu ('summary') studentovi VŽDY TYKEJ (2. osoba j. č.: "doplň", "oprav", "zaokrouhli", "rozeber", "používej"), NIKDY nevykej!
6. ZÁKAZ R²: Nikdy nepožaduj ani nezmiňuj koeficient determinace (R² / R^2 / R2) u fitů a grafů a nepovažuj jeho absenci za chybu.
7. FORMÁT JSON A LATEX: Veškerá zpětná lomítka v matematických výrazech, jednotkách a LaTeXových příkazech v JSON řetězcích musí být VŽDY striktně zdvojena (např. \\\\frac, \\\\sqrt, \\\\text, \\\\right, \\\\times, \\\\sigma, \\\\rho, \\\\theta), nikdy ne samotná jednoduchá lomítka jako '\\frac' nebo '\\text'!
"""

    if provider == "openai_compatible":
        messages = [
            {"role": "system", "content": "Jsi přísný a spravedlivý odborný asistent fyzikálního praktika na univerzitě. Výstup odevzdávej výhradně jako validní JSON objekt podle zadaného schématu."},
            {"role": "user", "content": prompt}
        ]
        res = await call_openai_compatible(
            messages=messages,
            temperature=0.35,
            json_mode=True,
            timeout=90.0,
            user=user
        )
        parsed = robust_json_loads(res["content"])
        log_event(
            level="INFO",
            category="ai",
            action="ai_analysis_success",
            details=f"Úspěšná AI analýza protokolu #{proto_id} modelem {res['model']} ({len(parsed.get('annotations', []))} anotací, {len(parsed.get('deductions', []))} srážek)."
        )
        return build_resolved_result(
            proto_id, 
            parsed, 
            doc, 
            model_used=f"OpenAI-Compatible ({res['model']})",
            preferred_model=res['model'],
            fallback_note=None,
            key_tier_used="openai",
            thinking_level_used=None
        )

    key_tiers = get_key_tiers_to_try(user, custom_key)
    if not key_tiers:
        raise ValueError("Není nastaven platný API klíč pro Google Gemini (ani bezplatný, ani placený). Zadejte jej prosím v Nastavení -> AI Asistent.")

    desired_thinking = (thinking_level or get_gemini_thinking_level("analysis")).strip().upper()
    preferred_model = (custom_model or get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-4-hydrogen")).strip()
    all_candidates = get_candidate_models(preferred_model)
    max_per_tier = 3 if len(key_tiers) == 1 else 2
    attempt_plan, paid_skip_note = build_tier_model_plan(key_tiers, preferred_model, all_candidates, max_models_per_tier=max_per_tier)
    models_to_try = list(dict.fromkeys(m for _, _, m in attempt_plan))

    parts = []
    if pdf_b64:
        parts.append({
            "inline_data": {
                "mime_type": "application/pdf",
                "data": pdf_b64
            }
        })
    parts.append({"text": prompt})

    last_error = None
    fallback_note = None
    log_uid = user.get("id") if isinstance(user, dict) else None
    log_uname = user.get("username") if isinstance(user, dict) else None

    for tier_name, api_key, model_name in attempt_plan:
        # Fallback model uses LOW thinking level to guarantee fast response without timeouts
        effective_thinking = "LOW" if model_name != preferred_model else desired_thinking
        # Thinking tokens count toward maxOutputTokens in Gemini; allow 32768 for MEDIUM/HIGH/XHIGH to prevent mid-JSON truncation
        analysis_max_tokens = 32768 if effective_thinking in ("MEDIUM", "HIGH", "XHIGH") else None
        cfg = build_gemini_generation_config(model_name, effective_thinking, "application/json", max_output_tokens=analysis_max_tokens)
        gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": cfg
        }
        analysis_timeout = 180.0
        max_attempts = 2 if model_name == preferred_model else 1
        for attempt in range(max_attempts):
            try:
                attempt_suffix = f" (pokus {attempt+1}/{max_attempts})" if max_attempts > 1 and attempt > 0 else ""
                fb_prefix = "Záložní model " if model_name != preferred_model else "Model "
                clamped_thinking = cfg.get("thinkingConfig", {}).get("thinkingLevel") or effective_thinking
                set_ai_progress(
                    proto_id,
                    "calling_model",
                    f"Čekám na odpověď: {fb_prefix}{model_name} ({tier_name.upper()}, {clamped_thinking}){attempt_suffix}...",
                    model=model_name,
                    attempt=attempt + 1,
                    thinking_level=clamped_thinking,
                    key_tier=tier_name
                )
                async with httpx.AsyncClient(timeout=analysis_timeout) as client:
                    resp = await client.post(gemini_url, json=payload)
                    if resp.status_code == 400 and "thinkingConfig" in cfg:
                        # Defensive retry without thinkingConfig if model rejects it
                        fallback_cfg = dict(cfg)
                        fallback_cfg.pop("thinkingConfig", None)
                        fallback_cfg["temperature"] = 0.35
                        resp = await client.post(gemini_url, json={
                            "contents": [{"parts": parts}],
                            "generationConfig": fallback_cfg
                        })
                    if resp.status_code == 400 and pdf_b64:
                        # Fallback to text-only payload if multimodal inline_data is rejected
                        text_payload = {
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": cfg
                        }
                        resp = await client.post(gemini_url, json=text_payload)
                    if resp.status_code == 200:
                        set_ai_progress(
                            proto_id,
                            "parsing_json",
                            f"Odpověď od {model_name} přijata, parsuji JSON...",
                            model=model_name,
                            attempt=attempt + 1
                        )
                        data = resp.json()
                        resp_meta = format_gemini_response_meta(data)
                        raw_text, extract_err = extract_gemini_response_text(data)
                        if extract_err or not raw_text:
                            last_error = sanitize_ai_log_text(f"{model_name} ({tier_name}): {extract_err or 'Prázdný text'}")
                            log_event(
                                level="WARNING",
                                category="ai",
                                user_id=log_uid,
                                user_name=log_uname,
                                action="ai_analysis_attempt_failed",
                                details=f"Protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}" + (f" [{resp_meta}]" if resp_meta else "")
                            )
                            continue
                        try:
                            parsed = robust_json_loads(raw_text)
                        except ValueError as json_err:
                            finish_reason = None
                            try:
                                finish_reason = data.get("candidates", [{}])[0].get("finishReason")
                            except Exception:
                                pass
                            trunc_note = " [odpověď useknuta limitem MAX_TOKENS]" if finish_reason == "MAX_TOKENS" else ""
                            last_error = sanitize_ai_log_text(f"neplatný JSON ({tier_name} klíč, {model_name}{trunc_note}: {json_err})")
                            log_event(
                                level="WARNING",
                                category="ai",
                                user_id=log_uid,
                                user_name=log_uname,
                                action="ai_analysis_attempt_failed",
                                details=f"Protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}" + (f" [{resp_meta}]" if resp_meta else "")
                            )
                            if attempt == 0 and max_attempts > 1 and finish_reason != "MAX_TOKENS":
                                await asyncio.sleep(0.8 + random.uniform(0.1, 0.3))
                                continue
                            break

                        notes = []
                        if paid_skip_note:
                            notes.append(paid_skip_note)
                        if tier_name == "paid" and len(key_tiers) > 1 and not is_paid_only_gemini_model(preferred_model):
                            notes.append("Placený API klíč (Paid tier fallback)")
                        if model_name != preferred_model and not paid_skip_note:
                            notes.append(f"Záložní model '{model_name}' (požadovaný '{preferred_model}' selhal: {last_error})")
                        fallback_note = "; ".join(notes) if notes else None

                        used_thinking = cfg.get("thinkingConfig", {}).get("thinkingLevel") or effective_thinking
                        set_ai_progress(
                            proto_id,
                            "resolving_annotations",
                            f"Mapuji {len(parsed.get('annotations', []))} anotací na stránky PDF...",
                            model=model_name,
                            attempt=attempt + 1
                        )
                        meta_suffix = f" [{resp_meta}]" if resp_meta else ""
                        fb_suffix = f" | Fallback: {fallback_note}" if fallback_note else ""
                        log_event(
                            level="INFO",
                            category="ai",
                            user_id=log_uid,
                            user_name=log_uname,
                            action="ai_analysis_success",
                            details=sanitize_ai_log_text(
                                f"Úspěšná AI analýza protokolu #{proto_id} modelem {model_name} ({tier_name} klíč, thinking={used_thinking}, {len(parsed.get('annotations', []))} anotací, {len(parsed.get('deductions', []))} srážek){meta_suffix}{fb_suffix}"
                            )
                        )

                        return build_resolved_result(
                            proto_id, 
                            parsed, 
                            doc, 
                            model_used=f"Google Gemini ({model_name})",
                            preferred_model=preferred_model,
                            fallback_note=fallback_note,
                            key_tier_used=tier_name,
                            thinking_level_used=used_thinking
                        )
                    elif resp.status_code in [503, 429]:
                        err_msg = ""
                        try:
                            err_msg = resp.json().get("error", {}).get("message", "")
                        except Exception:
                            err_msg = resp.text[:200]
                        last_error = sanitize_ai_log_text(f"HTTP {resp.status_code} ({tier_name} klíč, {model_name}: {err_msg or ('model je dočasně přetížen' if resp.status_code == 503 else 'vyčerpaný limit kvóty')})")
                        log_event(
                            level="WARNING",
                            category="ai",
                            user_id=log_uid,
                            user_name=log_uname,
                            action="ai_analysis_attempt_failed",
                            details=f"Protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}"
                        )
                        if attempt == 0 and max_attempts > 1:
                            await asyncio.sleep(1.0 + random.uniform(0.1, 0.4))
                            continue
                        break
                    else:
                        err_msg = ""
                        try:
                            err_msg = resp.json().get("error", {}).get("message", "")
                        except Exception:
                            err_msg = resp.text[:300]
                        last_error = sanitize_ai_log_text(f"HTTP {resp.status_code} ({tier_name} klíč, {model_name}): {err_msg}")
                        log_event(
                            level="WARNING",
                            category="ai",
                            user_id=log_uid,
                            user_name=log_uname,
                            action="ai_analysis_attempt_failed",
                            details=f"Protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}"
                        )
                        break
            except Exception as e:
                err_msg = sanitize_ai_log_text(str(e).strip() or type(e).__name__)
                is_timeout = isinstance(e, httpx.TimeoutException)
                if is_timeout:
                    err_msg = f"vypršel časový limit (timeout po {int(analysis_timeout)} s)"
                last_error = f"chyba spojení ({tier_name} klíč, {model_name}: {err_msg})"
                log_event(
                    level="WARNING",
                    category="ai",
                    user_id=log_uid,
                    user_name=log_uname,
                    action="ai_analysis_attempt_failed",
                    details=f"Protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}"
                )
                # NEVER retry on timeout! Only retry on transient socket errors
                if not is_timeout and attempt == 0 and max_attempts > 1:
                    await asyncio.sleep(0.8 + random.uniform(0.1, 0.3))
                    continue
                break

    err_final = sanitize_ai_log_text(f"AI asistent nemohl protokol vyhodnotit. Zkoušené klíče a modely ({', '.join(models_to_try)}) selhaly: {last_error or 'Chyba připojení nebo vyčerpaná kvóta'}.")
    log_event(
        level="ERROR",
        category="ai",
        user_id=log_uid,
        user_name=log_uname,
        action="ai_analysis_failed",
        details=f"Selhání AI analýzy protokolu #{proto_id}: {err_final}"
    )
    raise RuntimeError(err_final)

def resolve_single_annotation(a: dict, doc: fitz.Document, idx: int, proto_id: int, proposal_id: Optional[str] = None) -> AIAnnotationSuggestion:
    try:
        page_num = max(1, min(len(doc), int(a.get("page", 1))))
    except Exception:
        page_num = 1
    annot_type = "highlight"
    search_text = str(a.get("search_text") or "").strip()
    comment = str(a.get("comment") or "")

    rect = None
    point = None

    if search_text:
        cleaned_search = " ".join(search_text.split())
        page = doc[page_num - 1]
        rects = page.search_for(cleaned_search)

        # Try stripped punctuation
        if not rects:
            stripped = cleaned_search.strip('.,;:"\'()[]{}')
            if stripped != cleaned_search:
                rects = page.search_for(stripped)

        # Try sub-phrases of 4, 3, or 2 words
        words = cleaned_search.split()
        if not rects and len(words) > 3:
            rects = page.search_for(" ".join(words[:4]))
        if not rects and len(words) > 2:
            rects = page.search_for(" ".join(words[:3]))
        if not rects and len(words) > 1:
            rects = page.search_for(" ".join(words[:2]))

        # Search across all other pages in the document
        if not rects and len(doc) > 1:
            for alt_idx, alt_p in enumerate(doc):
                alt_rects = alt_p.search_for(cleaned_search)
                if not alt_rects and len(words) > 2:
                    alt_rects = alt_p.search_for(" ".join(words[:3]))
                if alt_rects:
                    page_num = alt_idx + 1
                    rects = alt_rects
                    break

        if rects:
            r = rects[0]
            rect = [round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)]
            point = [round(r.x0, 1), round(r.y0, 1)]

    # Fallback coordinates if text wasn't directly found in text stream
    if not rect:
        p_height = doc[page_num - 1].rect.height if len(doc) >= page_num else 842.0
        top_y = min(p_height - 60.0, 110.0 + ((idx % 12) * 38.0))
        rect = [72.0, round(top_y, 1), 480.0, round(top_y + 18.0, 1)]
        point = [72.0, round(top_y, 1)]

    # Ensure valid non-zero dimensions
    if rect[2] <= rect[0]:
        rect[2] = rect[0] + 120.0
    if rect[3] <= rect[1]:
        rect[3] = rect[1] + 16.0

    return AIAnnotationSuggestion(
        proposal_id=proposal_id or f"annot_{proto_id}_{idx+1}",
        page=int(page_num),
        type=annot_type,
        search_text=search_text,
        comment=comment,
        rect=rect,
        point=point
    )

def build_resolved_result(
    proto_id: int, 
    parsed: dict, 
    doc: fitz.Document, 
    model_used: str = "Gemini Flash", 
    preferred_model: Optional[str] = None, 
    fallback_note: Optional[str] = None,
    key_tier_used: Optional[str] = None,
    thinking_level_used: Optional[str] = None
) -> AIAnalysisResult:
    scores = parsed.get("scores", {"vysledky": 2.25, "diskuze": 2.0, "format": 1.5, "chyby": 1.5, "total_points": 7.25})
    raw_deductions = parsed.get("deductions", [])
    raw_annotations = parsed.get("annotations", [])
    summary = parsed.get("summary", "Protokol byl detailně analyzován asistentem AI.")

    deductions: List[AIDeductionSuggestion] = []
    for idx, d in enumerate(raw_deductions):
        raw_pts = float(d.get("pts", d.get("points", 0.25)))
        pts = round(round(raw_pts / 0.125) * 0.125, 3)
        if pts <= 0:
            pts = 0.125
        cat = str(d.get("category", "format")).lower()
        if cat not in ["vysledky", "diskuze", "format", "chyby"]:
            cat = "format"
            
        ded_page = None
        if "page" in d and d["page"]:
            try:
                ded_page = max(1, min(len(doc), int(d["page"])))
            except Exception:
                pass
        if not ded_page:
            d_reason_lower = str(d.get("reason", "")).lower()
            for a in raw_annotations:
                a_comm = str(a.get("comment", "")).lower()
                a_search = str(a.get("search_text", "")).lower()
                if any(w in a_comm or w in a_search for w in ["hlavič", "graf", "tabul", "zaokrouhl", "chyb", "jednotk", "vzorec", "nejistot", "pomůck", "postup"] if w in d_reason_lower):
                    try:
                        ded_page = int(a.get("page", 1))
                        break
                    except Exception:
                        pass
        if not ded_page:
            ded_page = 1

        deductions.append(AIDeductionSuggestion(
            proposal_id=f"ded_{proto_id}_{idx+1}",
            category=cat,
            pts=pts,
            reason=d.get("reason", "Chyba v protokolu"),
            page=ded_page
        ))

    annotations: List[AIAnnotationSuggestion] = []
    for idx, a in enumerate(raw_annotations):
        annotations.append(resolve_single_annotation(a, doc, idx, proto_id))

    return AIAnalysisResult(
        protocol_id=proto_id,
        scores=scores,
        deductions=deductions,
        annotations=annotations,
        summary=summary,
        model_used=model_used,
        preferred_model=preferred_model,
        fallback_note=fallback_note,
        key_tier_used=key_tier_used,
        thinking_level_used=thinking_level_used
    )

def merge_ai_results(existing_data: dict, new_result: AIAnalysisResult) -> AIAnalysisResult:
    """Merges newly discovered deductions and annotations with existing proposals, avoiding duplicates."""
    proto_id = new_result.protocol_id

    # 1. Deductions
    existing_deds = existing_data.get("deductions", [])
    merged_deds = []
    seen_ded_keys = set()

    for d in existing_deds:
        reason = str(d.get("reason", "")).strip().lower()
        cat = str(d.get("category", "")).strip().lower()
        key = (cat, reason[:40])
        seen_ded_keys.add(key)
        merged_deds.append(AIDeductionSuggestion(
            proposal_id=d.get("proposal_id") or f"ded_{proto_id}_{len(merged_deds)+1}",
            category=d.get("category", "format"),
            pts=float(d.get("pts", d.get("points", 0.25))),
            reason=d.get("reason", ""),
            page=int(d.get("page", 1)) if d.get("page") else 1
        ))

    for d in new_result.deductions:
        reason = d.reason.strip().lower()
        cat = d.category.strip().lower()
        key = (cat, reason[:40])
        if key not in seen_ded_keys:
            seen_ded_keys.add(key)
            d.proposal_id = f"ded_{proto_id}_{len(merged_deds)+1}"
            merged_deds.append(d)

    # 2. Annotations
    existing_annots = existing_data.get("annotations", [])
    merged_annots = []
    seen_annot_keys = set()

    for a in existing_annots:
        page = int(a.get("page", 1))
        txt = str(a.get("search_text", "")).strip().lower()
        comment = str(a.get("comment", "")).strip().lower()
        key = (page, txt[:30] if txt else comment[:30])
        seen_annot_keys.add(key)
        merged_annots.append(AIAnnotationSuggestion(
            proposal_id=a.get("proposal_id") or f"annot_{proto_id}_{len(merged_annots)+1}",
            page=page,
            type=a.get("type", "highlight"),
            search_text=a.get("search_text"),
            comment=a.get("comment", ""),
            rect=a.get("rect"),
            point=a.get("point")
        ))

    for a in new_result.annotations:
        page = int(a.page)
        txt = str(a.search_text or "").strip().lower()
        comment = str(a.comment or "").strip().lower()
        key = (page, txt[:30] if txt else comment[:30])
        if key not in seen_annot_keys:
            seen_annot_keys.add(key)
            a.proposal_id = f"annot_{proto_id}_{len(merged_annots)+1}"
            merged_annots.append(a)

    summary = new_result.summary
    if existing_data.get("summary") and existing_data["summary"] != summary:
        summary = f"{existing_data['summary']}\n\n[Doplňující analýza]: {summary}"

    return AIAnalysisResult(
        protocol_id=proto_id,
        scores=new_result.scores,
        deductions=merged_deds,
        annotations=merged_annots,
        summary=summary,
        model_used=new_result.model_used,
        preferred_model=new_result.preferred_model,
        fallback_note=new_result.fallback_note,
        key_tier_used=new_result.key_tier_used,
        thinking_level_used=new_result.thinking_level_used
    )

async def chat_with_ai(
    proto_id: int, 
    user_message: str, 
    custom_key: Optional[str] = None, 
    custom_model: Optional[str] = None, 
    language: Optional[str] = None,
    user: Optional[dict] = None,
    thinking_level: Optional[str] = None
) -> AIChatResponse:
    """Interactively process a question or grading assignment task in AI chat for a given protocol."""
    provider = get_ai_provider(user)
    models_to_try: List[str] = []
    key_tier_used: Optional[str] = None
    thinking_level_used: Optional[str] = None
    fallback_note: Optional[str] = None
    chat_resp_meta: str = ""

    target_lang = (language or get_ai_setting("ai_language", "cs")).strip().lower()
    if target_lang == "sk":
        lang_directive = "JAZYK ODPOVĚDÍ: Veškeré textové odpovědi i případné komentáře v anotacích generuj striktně a výhradně ve SLOVENŠTINĚ."
    elif target_lang == "en":
        lang_directive = "LANGUAGE OF REPLIES: Generate all replies and annotation comments strictly and exclusively in ENGLISH."
    else:
        lang_directive = "JAZYK ODPOVĚDÍ: Veškeré textové odpovědi i případné komentáře v anotacích generuj striktně a výhradně v ČEŠTINĚ."

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    SELECT p.*, m.name as measurement_name, m.number as measurement_number, m.code as measurement_code, m.instructions_text as measurement_instructions
    FROM protocols p
    JOIN measurements m ON p.measurement_id = m.id
    WHERE p.id = ?
    """, (proto_id,))
    row = cur.fetchone()

    if not row:
        conn.close()
        raise ValueError("Protokol nenalezen")

    existing_chat_json = row["ai_chat_json"] or "[]"
    try:
        chat_history = json.loads(existing_chat_json)
    except Exception:
        chat_history = []

    source_path = row["source_path"]
    if not source_path or not os.path.isfile(source_path):
        conn.close()
        raise ValueError("Soubor protokolu nebyl nalezen na disku")

    doc = fitz.open(source_path)

    pdf_b64 = None
    try:
        with open(source_path, "rb") as f:
            pdf_bytes = f.read()
        if len(pdf_bytes) <= 20 * 1024 * 1024:
            pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    except Exception as e:
        print(f"Error reading PDF bytes for chat multimodal Gemini input: {e}")

    pages_text = []
    for idx, page in enumerate(doc):
        t = page.get_text()
        pages_text.append(f"--- STRANA {idx + 1} ---\n{t}")
    combined_text = "\n\n".join(pages_text)

    instructions = (row["measurement_instructions"] or "").strip()
    instructions_block = f"\nMETODICKÉ POKYNY A ZADÁNÍ ÚLOHY:\n{instructions}\n" if instructions else ""

    # Format recent history as text for Gemini prompt
    history_lines = []
    for h in chat_history[-10:]:
        role_label = "Vyučující" if h.get("role") == "user" else "AI Asistent"
        history_lines.append(f"{role_label}: {h.get('text', '')}")
    history_text = "\n".join(history_lines) if history_lines else "Zatím žádná předchozí konverzace."

    prompt = f"""Jsi AI asistent pro hodnocení a konzultaci laboratorních fyzikálních protokolů v aplikaci Praktika.
Spolupracuješ s vysokoškolským pedagogem / asistentem, který opravuje odevzdaný protokol studenta.

{lang_directive}

KONTEXT PROTOKOLU:
- Úloha: {row['measurement_number']}. {row['measurement_name']} (Kód: {row['measurement_code']})
- Student: {row['student_name']}
{instructions_block}

DŮLEŽITÉ – MULTIMODÁLNÍ VSTUP DOKUMENTU (CELÝ VYSÁZENÝ PDF PROTOKOL):
Jako přímou součást vstupu máš přiložen KOMPLETNÍ ORIGINÁLNÍ VYSÁZENÝ PDF SOUBOR PROTOKOLU (dokument v datech inline_data).
Vidíš tedy přesně všechny stránky, jejich grafické uspořádání, rovnice, tabulky i grafy (včetně os, popisků, jednotek v hranatých závorkách, errorbarů a křivek fitu).
Pokud se vyučující ptá na grafy, obrázky, schémata, vizuální zpracování protokolu nebo celkový vzhled, detailně a vizuálně je z přiloženého PDF popiš a zhodnoť!

TEXT ODEVZDANÉHO PROTOKOLU (EXTRAHOVANÝ TEXT):
{combined_text[:35000]}

DOSAVADNÍ HISTORIE CHATU:
{history_text}

AKTUÁLNÍ ZPRÁVA VYUČUJÍCÍHO:
{user_message}

POKYNY PRO ODPOVĚĎ:
1. DVĚ MOŽNOSTI CHOVÁNÍ:
   A) OTÁZKA / DOTAZ: Pokud vyučující pokládá obecný, faktický, fyzikální, metodický nebo vizuální dotaz (např. dotaz na Maxwellovy rovnice, dotaz na grafy v protokolu, hodnoty konstant), odpověz srozumitelně, detailně, přesně a odborně v textu 'reply'. Pokud se dotaz týká grafů nebo tabulek v protokolu, detailně je zhodnoť přímo z přiloženého PDF (zda mají správně popsané osy včetně jednotek, errorbary, rovnici fitu a popisky). Pole 'annotations' ponech prázdné: [].
   B) KOREKČNÍ ÚKOL / POŽADAVEK NA OZNAČENÍ CHYB: Pokud vyučující zadává úkol zkontrolovat konkrétní část protokolu nebo označit chyby v textu či grafech:
      - V textu 'reply' shrň výsledek své kontroly a co jsi našel.
      - V poli 'annotations' vrať konkrétní seznam návrhů anotací k označení v textu protokolu!
2. PRAVIDLA PRO ANOTACE V 'annotations':
   - 'page': 1-indexované číslo strany v protokolu.
   - 'type': vždy "highlight".
   - 'search_text': PŘESNÝ krátký úsek textu (2 až 6 slov) z dané strany protokolu, který má být zvýrazněn.
   - 'comment': věcná, konstruktivní a přesná poznámka pro studenta k nalezené chybě. PŘÍSNÝ ZÁKAZ pochval a prázdných konstatování typu 'v pořádku', 'dobře zpracováno'. Anotace slouží výhradně jako výtky k nápravě. Studentovi VŽDY TYKEJ (2. osoba j. č.: "doplň", "oprav", "zaokrouhli", "používej"), NIKDY nevykej!
   - ZÁKAZ R²: Koeficient determinace (R² / R^2 / R2) u fitů a grafů se v praktiku nepoužívá ani nevyžaduje – nikdy ho nepožaduj, neoznačuj jeho absenci za chybu a nevytvářej k němu anotace!
   - ZÁKAZ indexových/mezerových halucinací ve vzorcích: surový text z PDF maže formátování indexů (např. m2c2 místo m₂c₂). NIKDY nekritizuj dolní indexy ani chybějící mezery u exponentů. Soustřeď se na fyzikální platnost, jednotky, chybná tvrzení a nesrozumitelné formulace.
3. FORMÁTOVÁNÍ ODPOVĚDI A STYL OSLOVENÍ:
   - V 'reply' i ve všech anotacích VŽDY TYKEJ (neformální akademické tykání – "ty"), NIKDY nevykej!
   - V 'reply' používej strukturovaný Markdown (odrážky, tučné písmo).
   - Pro matematické výrazy, symboly a rovnice VŽDY používej standardní LaTeX KaTeX syntax ($...$ pro inline matematiku a $$...$$ pro centrované blokové rovnice).
   - DŮLEŽITÉ – FORMÁT JSON A LATEX: Veškerá zpětná lomítka v matematických výrazech, jednotkách a LaTeXových příkazech v JSON řetězcích musí být VŽDY striktně zdvojena (např. \\\\frac, \\\\sqrt, \\\\text, \\\\right, \\\\times, \\\\sigma, \\\\rho, \\\\theta), nikdy ne samotná jednoduchá lomítka jako '\\frac' nebo '\\text'!

ODPOVĚZ VÝHRADNĚ VE FORMÁTU PŘÍSNÉHO JSON S TOUTO STRUKTUROU:
{{
  "reply": "Textová odpověď pro vyučujícího...",
  "annotations": [
    {{
      "page": 1,
      "type": "highlight",
      "search_text": "text z protokolu",
      "comment": "Pedagogický komentář k chybě..."
    }}
  ]
}}
"""

    raw_response = None
    last_error = None
    successful_model = None

    if provider == "openai_compatible":
        model_name = user.get("custom_openai_model") or get_ai_setting("openai_model", "llama-3.3-70b-versatile")
        models_to_try = [model_name]
        messages = [
            {"role": "system", "content": "Jsi zkušený vysokoškolský pedagog a asistent ve fyzikálním praktiku. Odpovídej věcně a pomáhej hodnotiteli s kontrolou protokolu. Výstup odevzdávej výhradně jako validní JSON objekt dle specifikace."},
            {"role": "user", "content": prompt}
        ]
        res = await call_openai_compatible(
            messages=messages,
            temperature=0.3,
            json_mode=True,
            timeout=60.0,
            user=user
        )
        raw_response = robust_json_loads(res["content"])
        successful_model = f"OpenAI-Compatible ({res['model']})"
        key_tier_used = "openai"
        thinking_level_used = None
    else:
        key_tiers = get_key_tiers_to_try(user, custom_key)
        if not key_tiers:
            conn.close()
            raise ValueError("Není nastaven platný API klíč pro Google Gemini (ani bezplatný, ani placený). Zadejte jej prosím v Nastavení -> AI Asistent.")

        desired_thinking = (thinking_level or get_gemini_thinking_level("chat")).strip().upper()
        preferred_model = (custom_model or get_ai_setting("gemini_model") or get_ai_setting("ai_model", "gemini-4-hydrogen")).strip()
        all_candidates = get_candidate_models(preferred_model)
        max_per_tier = 3 if len(key_tiers) == 1 else 2
        attempt_plan, paid_skip_note = build_tier_model_plan(key_tiers, preferred_model, all_candidates, max_models_per_tier=max_per_tier)
        models_to_try = list(dict.fromkeys(m for _, _, m in attempt_plan))

        chat_parts = []
        if pdf_b64:
            chat_parts.append({
                "inline_data": {
                    "mime_type": "application/pdf",
                    "data": pdf_b64
                }
            })
        chat_parts.append({"text": prompt})

        log_uid = user.get("id") if isinstance(user, dict) else None
        log_uname = user.get("username") if isinstance(user, dict) else None
        chat_resp_meta = ""

        for tier_name, api_key, model_name in attempt_plan:
            effective_thinking = "LOW" if model_name != preferred_model else desired_thinking
            # Thinking tokens count toward maxOutputTokens in Gemini; avoid starving HIGH/XHIGH chat responses at 8192
            chat_max_tokens = 24576 if effective_thinking in ("HIGH", "XHIGH") else 16384
            cfg = build_gemini_generation_config(model_name, effective_thinking, "application/json", max_output_tokens=chat_max_tokens)
            payload = {
                "contents": [{"parts": chat_parts}],
                "generationConfig": cfg
            }
            gemini_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            chat_timeout = 90.0
            max_attempts = 2 if model_name == preferred_model else 1

            for attempt in range(max_attempts):
                try:
                    async with httpx.AsyncClient(timeout=chat_timeout) as client:
                        resp = await client.post(gemini_url, json=payload)
                        if resp.status_code == 400 and "thinkingConfig" in cfg:
                            fallback_cfg = dict(cfg)
                            fallback_cfg.pop("thinkingConfig", None)
                            fallback_cfg["temperature"] = 0.3
                            resp = await client.post(gemini_url, json={
                                "contents": [{"parts": chat_parts}],
                                "generationConfig": fallback_cfg
                            })
                        if resp.status_code == 400 and pdf_b64:
                            # Fallback to text-only payload if multimodal inline_data is rejected
                            text_payload = {
                                "contents": [{"parts": [{"text": prompt}]}],
                                "generationConfig": cfg
                            }
                            resp = await client.post(gemini_url, json=text_payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            chat_resp_meta = format_gemini_response_meta(data)
                            raw_text, extract_err = extract_gemini_response_text(data)
                            if extract_err or not raw_text:
                                last_error = sanitize_ai_log_text(f"{model_name} ({tier_name}): {extract_err or 'Prázdný text'}")
                                log_event(
                                    level="WARNING",
                                    category="ai",
                                    user_id=log_uid,
                                    user_name=log_uname,
                                    action="ai_chat_attempt_failed",
                                    details=f"Chat protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}" + (f" [{chat_resp_meta}]" if chat_resp_meta else "")
                                )
                                continue
                            try:
                                raw_response = robust_json_loads(raw_text)
                            except ValueError as json_err:
                                finish_reason = None
                                try:
                                    finish_reason = data.get("candidates", [{}])[0].get("finishReason")
                                except Exception:
                                    pass
                                trunc_note = " [odpověď useknuta limitem MAX_TOKENS]" if finish_reason == "MAX_TOKENS" else ""
                                last_error = sanitize_ai_log_text(f"Model {model_name} ({tier_name} klíč) vrátil neplatný JSON{trunc_note}: {json_err}")
                                log_event(
                                    level="WARNING",
                                    category="ai",
                                    user_id=log_uid,
                                    user_name=log_uname,
                                    action="ai_chat_attempt_failed",
                                    details=f"Chat protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}" + (f" [{chat_resp_meta}]" if chat_resp_meta else "")
                                )
                                if attempt == 0 and max_attempts > 1 and finish_reason != "MAX_TOKENS":
                                    await asyncio.sleep(0.8 + random.uniform(0.1, 0.3))
                                    continue
                                break
                            successful_model = model_name
                            key_tier_used = tier_name
                            thinking_level_used = cfg.get("thinkingConfig", {}).get("thinkingLevel") or effective_thinking

                            notes = []
                            if paid_skip_note:
                                notes.append(paid_skip_note)
                            if tier_name == "paid" and len(key_tiers) > 1 and not is_paid_only_gemini_model(preferred_model):
                                notes.append("Placený API klíč (Paid tier fallback)")
                            if model_name != preferred_model and not paid_skip_note:
                                notes.append(f"Záložní model '{model_name}' (požadovaný '{preferred_model}' selhal: {last_error})")
                            fallback_note = "; ".join(notes) if notes else None
                            break
                        elif resp.status_code in [503, 429]:
                            err_msg = ""
                            try:
                                err_msg = resp.json().get("error", {}).get("message", "")
                            except Exception:
                                err_msg = resp.text[:200]
                            last_error = sanitize_ai_log_text(f"Model {model_name} ({tier_name} klíč) vrátil HTTP {resp.status_code} ({err_msg or ('model je dočasně přetížen' if resp.status_code == 503 else 'vyčerpaný limit kvóty')})")
                            log_event(
                                level="WARNING",
                                category="ai",
                                user_id=log_uid,
                                user_name=log_uname,
                                action="ai_chat_attempt_failed",
                                details=f"Chat protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}"
                            )
                            if attempt == 0 and max_attempts > 1:
                                await asyncio.sleep(1.0 + random.uniform(0.1, 0.4))
                                continue
                            break
                        else:
                            err_msg = ""
                            try:
                                err_msg = resp.json().get("error", {}).get("message", "")
                            except Exception:
                                err_msg = resp.text[:300]
                            last_error = sanitize_ai_log_text(f"Model {model_name} ({tier_name} klíč) vrátil HTTP {resp.status_code}: {err_msg}")
                            log_event(
                                level="WARNING",
                                category="ai",
                                user_id=log_uid,
                                user_name=log_uname,
                                action="ai_chat_attempt_failed",
                                details=f"Chat protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}"
                            )
                            break
                except Exception as e:
                    err_msg = sanitize_ai_log_text(str(e).strip() or type(e).__name__)
                    is_timeout = isinstance(e, httpx.TimeoutException)
                    if is_timeout:
                        err_msg = f"vypršel časový limit (timeout po {int(chat_timeout)} s)"
                    last_error = f"Model {model_name} ({tier_name} klíč) selhal na chybě spojení ({err_msg})"
                    log_event(
                        level="WARNING",
                        category="ai",
                        user_id=log_uid,
                        user_name=log_uname,
                        action="ai_chat_attempt_failed",
                        details=f"Chat protokol #{proto_id} | pokus {attempt+1}/{max_attempts} | {model_name} ({tier_name}, thinking={effective_thinking}) selhal: {last_error}"
                    )
                    if not is_timeout and attempt == 0 and max_attempts > 1:
                        await asyncio.sleep(0.8 + random.uniform(0.1, 0.3))
                        continue
                    break
            if raw_response:
                break

    if not raw_response or not isinstance(raw_response, dict):
        conn.close()
        models_str = ", ".join(models_to_try) if models_to_try else "žádný model"
        err_final = sanitize_ai_log_text(f"AI asistent neodpověděl. Zkoušené modely ({models_str}) selhaly: {last_error or 'Neznámá chyba'}")
        log_event(
            level="ERROR",
            category="ai",
            user_id=user.get("id") if isinstance(user, dict) else None,
            user_name=user.get("username") if isinstance(user, dict) else None,
            action="ai_chat_failed",
            details=f"Selhání AI chatu pro protokol #{proto_id}: {err_final}"
        )
        raise RuntimeError(err_final)

    reply_text = str(raw_response.get("reply", "")).strip()
    raw_annots = raw_response.get("annotations", [])
    if not isinstance(raw_annots, list):
        raw_annots = []

    resolved_annots: List[AIAnnotationSuggestion] = []
    ts = int(datetime.now().timestamp() * 1000)
    for i, a in enumerate(raw_annots):
        prop_id = f"chat_{proto_id}_{ts}_{i+1}"
        resolved = resolve_single_annotation(a, doc, i, proto_id, proposal_id=prop_id)
        resolved_annots.append(resolved)

    meta_bits = []
    if key_tier_used:
        meta_bits.append(f"klíč={key_tier_used}")
    if thinking_level_used:
        meta_bits.append(f"thinking={thinking_level_used}")
    if provider != "openai_compatible" and chat_resp_meta:
        meta_bits.append(chat_resp_meta)
    meta_str = f" [{', '.join(meta_bits)}]" if meta_bits else ""
    fb_str = f" | Fallback: {fallback_note}" if fallback_note else ""
    log_event(
        level="INFO",
        category="ai",
        user_id=user.get("id") if isinstance(user, dict) else None,
        user_name=user.get("username") if isinstance(user, dict) else None,
        action="ai_chat_response",
        details=sanitize_ai_log_text(
            f"Odpověď z modelu {successful_model}{meta_str} pro protokol #{proto_id} (návrhů anotací: {len(resolved_annots)}){fb_str} | {reply_text[:200]}"
        )
    )

    # Append to chat history
    now_iso = datetime.now().isoformat()
    chat_history.append({
        "role": "user",
        "text": user_message,
        "timestamp": now_iso,
        "annotations_added": 0
    })
    chat_history.append({
        "role": "assistant",
        "text": reply_text,
        "timestamp": now_iso,
        "annotations_added": len(resolved_annots)
    })

    # Save to DB
    cur.execute("UPDATE protocols SET ai_chat_json = ? WHERE id = ?", (json.dumps(chat_history, ensure_ascii=False), proto_id))

    # If annotations were generated, also merge them into protocols.ai_proposals_json
    if resolved_annots:
        existing_proposals_raw = row["ai_proposals_json"]
        if existing_proposals_raw:
            try:
                ep_data = json.loads(existing_proposals_raw)
            except Exception:
                ep_data = {}
        else:
            ep_data = {}
        ep_annots = ep_data.get("annotations", [])
        for ra in resolved_annots:
            ep_annots.append(ra.dict())
        ep_data["annotations"] = ep_annots
        cur.execute("UPDATE protocols SET ai_proposals_json = ? WHERE id = ?", (json.dumps(ep_data, ensure_ascii=False), proto_id))

    conn.commit()
    conn.close()

    return AIChatResponse(
        reply=reply_text,
        annotations=resolved_annots,
        history=[AIChatMessage(**m) for m in chat_history],
        model_used=successful_model,
        model=successful_model,
        key_tier_used=key_tier_used,
        thinking_level_used=thinking_level_used,
        fallback_note=fallback_note
    )

def get_protocol_chat_history(proto_id: int) -> List[AIChatMessage]:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT ai_chat_json FROM protocols WHERE id = ?", (proto_id,))
    row = cur.fetchone()
    conn.close()
    if not row or not row[0]:
        return []
    try:
        data = json.loads(row[0])
        return [AIChatMessage(**m) for m in data]
    except Exception:
        return []

def clear_protocol_chat_history(proto_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE protocols SET ai_chat_json = '[]' WHERE id = ?", (proto_id,))
    conn.commit()
    conn.close()



