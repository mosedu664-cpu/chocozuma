# -*- coding: utf-8 -*-
"""Kakao Hattı ✦ — pure Turkish text helpers (no Odoo import).

Everything here is plain Python (re, difflib, unicodedata) so it can be unit
tested without a database:

* normalisation (Turkish-locale lowercase, accent folding);
* conversation tags (Sipariş, Adres, Ödeme, Durum, Şikayet, Soru, Rezervasyon);
* closers ("teşekkürler", "tamam", "geliyorum", a lone emoji) that never start a timer;
* the order parser behind "Sepete Dök" (segments, quantities, pack sizes,
  modifiers, address and payment lines) and the fuzzy product matcher;
* the thread state machine ("waiting for us", stale or answered) and the honest
  waiting timer, shared by the live hook and the backfill.
"""
import difflib
import re
import unicodedata
from datetime import datetime, timedelta

# --------------------------------------------------------------------------- normalisation
_TR_UPPER = {"I": "ı", "İ": "i"}
_APOSTROPHES = "'’‘`´ʼ"


def tr_lower(text):
    """Turkish-locale lowercase: I → ı, İ → i (Python's lower() gets both wrong)."""
    if not text:
        return ""
    return "".join(_TR_UPPER.get(c, c) for c in str(text)).lower()


def fold(text):
    """tr_lower + ç ğ ı ö ş ü (and â î û) folded to ASCII. Punctuation is kept."""
    t = tr_lower(text).replace("ı", "i")
    t = unicodedata.normalize("NFKD", t)
    return "".join(c for c in t if not unicodedata.combining(c))


def norm(text):
    """fold + apostrophes split ("11'li" → "11 li") + punctuation removed + spaces collapsed."""
    t = fold(text)
    for a in _APOSTROPHES:
        t = t.replace(a, " ")
    t = t.replace("×", " x ")
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def tokens(text):
    return norm(text).split()


# --------------------------------------------------------------------------- tags
TAG_WEIGHTS = {
    "sikayet": 2.0,
    "durum": 1.6,
    "siparis": 1.5,
    "adres": 1.4,
    "odeme": 1.3,
    "rezervasyon": 1.0,
    "soru": 1.0,
}
TAG_LABELS = {
    "sikayet": "Şikayet",
    "durum": "Durum",
    "siparis": "Sipariş",
    "adres": "Adres",
    "odeme": "Ödeme",
    "rezervasyon": "Rezervasyon",
    "soru": "Soru",
}

_RX = {
    "siparis": re.compile(
        r"\b(tane|adet|porsiyon|siparis\w*|gonder\w*|istiyorum|isterim|istiyoruz|"
        r"\d+\s*(li|lu|lik|luk)\b|\d+(li|lu)\b|x\s?\d+\b|\d+\s?x\b)"),
    "adres": re.compile(
        r"(\bmah\b|\bmahalle\w*|\bsok\b|\bsokak\w*|\bsk\b|\bcad\b|\bcadde\w*|\bblok\w*|\bdaire\w*|"
        r"\bkat\b|\bno\s*[:.]?\s*\d|\bapt\b|\bapartman\w*|\bsitesi?\b|\badres\w*|"
        r"\b[a-wyz]\d{1,2}\s+(blok\s+)?\d{1,4}\b|\b\d{1,4}\s*/\s*\d{1,4}\b)"),
    "odeme": re.compile(r"(\bkart\w*|\bkredi\w*|\bnakit\w*|\bhavale\w*|\beft\b|\biban\b|\bkapida\b|\btemassiz\b)"),
    "durum": re.compile(
        r"(yola cik\w*|\bnerde\b|\bnerede\b|ne zaman gel\w*|ne zaman ulas\w*|kac (dk|dakika)|hazir mi\b|"
        r"geliyor mu|cikti mi|yolda mi|ne durumda|ne oldu)"),
    # "soğuk" alone is a normal modifier ("soğuk kahve"): only the complaint forms count.
    "sikayet": re.compile(
        r"(\bhala\b|gelmedi|bekliyorum|bekliyoruz|kurye bekliyor|arayabilir misiniz|arar misiniz|"
        r"soguk geldi|soguktu|sogumus|yanlis|eksik|rezalet|berbat|iptal)"),
    "soru": re.compile(r"(\?|fiyat\w*|\bmenu\w*|var mi\b|\bkacta\b|acik mi\b|ne kadar|kac (tl|lira))"),
    "rezervasyon": re.compile(r"(rezervasyon\w*|\bmasa\b|\bmasaya\b|kisilik|yer ayir\w*)"),
}


def classify(text):
    """Tags of a message, strongest first (several are allowed)."""
    f = fold(text)
    for a in _APOSTROPHES:
        f = f.replace(a, " ")
    found = [tag for tag, rx in _RX.items() if rx.search(f)]
    return sorted(found, key=lambda t: -TAG_WEIGHTS[t])


def primary_tag(tags):
    tags = [t for t in (tags or []) if t in TAG_WEIGHTS]
    return max(tags, key=lambda t: TAG_WEIGHTS[t]) if tags else False


# --------------------------------------------------------------------------- closers & greetings
# A "closer" is a guest message that needs no answer. Two kinds:
#   * "ack"    — the guest acknowledges something ("tamam", "peki", "olur", "sorun yok", "5 dakikaya geliyorum");
#   * "thanks" — politeness ("teşekkürler", "rica ederim", "kolay gelsin", "görüşürüz", a lone emoji).
# Words are compared after norm() and after collapsing repeated letters ("tamammm" → "tamam"), and
# split words are glued back ("teşekkür ler", "tamam dır", "sağ ol").
def _squash(tok):
    return re.sub(r"(.)\1+", r"\1", tok)


_ACK_WORDS = {_squash(w) for w in (
    "tamam", "tamamdir", "tamamdr", "tmm", "tm", "tmmdr", "tmdr", "ok", "okey", "okay", "oki", "okeyy",
    "peki", "pekala", "olur", "oldu", "anladim", "anlasildi", "anlastik", "oldu", "tabi", "tabii",
)}
_THANKS_WORDS = {_squash(w) for w in (
    "tesekkurler", "tesekkur", "tesekkurle", "tesekuler", "tesekkurlar", "tsk", "tskler", "tskr", "tsekkur",
    "tesekkurederim", "tesekkurederiz", "sagol", "sagolun", "saol", "saolun", "sagolasin", "sagolasiniz",
    "eyvallah", "eyv", "eyw", "super", "harika", "mukemmel", "eline", "elinize", "ellerinize",
    "gorusuruz", "hoscakal", "hoscakalin", "bye", "rica",
)}
# "evet" / "hayır" close a conversation only when the shop did not just ask a question.
_WEAK_WORDS = {"evet", "hayir", "aynen", "yok"}
_COMING_WORDS = {_squash(w) for w in (
    "geliyorum", "geliyoruz", "geliyom", "gelicem", "gelicez", "gelecegim", "gelecegiz", "gelirim", "geliriz",
    "cikiyorum", "cikiyoruz", "ciktim", "yoldayim", "yoldayiz", "oradayim", "ordayim", "variyorum",
)}
_COMING_EXTRA = {_squash(w) for w in (
    "dk", "dkya", "dakika", "dakikaya", "dakkaya", "dakikada", "dakkada", "saat", "saate",
    "icinde", "sonra", "birazdan", "simdi", "hemen", "kadar", "ya", "ye", "a", "e", "yarim", "bir", "iki",
    "uc", "bes", "on", "yirmi", "almaya", "ben", "biz",
)}
_CLOSER_EXTRA = {_squash(w) for w in (
    "ederim", "ederiz", "olun", "cok", "iyi", "aksamlar", "gunler", "calismalar", "kolay", "gelsin",
    "guzel", "abi", "abla", "hocam", "afiyet", "olsun", "size", "de", "da", "sizlere", "saglik",
    "hayirli", "isler", "aksam", "gun", "geceler", "o", "zaman", "canim", "kardesim", "efendim", "hanim",
    "bey", "simdiden", "tekrar", "tekrardan", "valla", "vallahi", "ya",
)}
# Whole phrases that count as one closer word.
_CLOSER_PHRASES = sorted((
    (("sorun", "yok"), "ack"), (("problem", "yok"), "ack"), (("onemli", "degil"), "ack"),
    (("sikinti", "yok"), "ack"), (("farketmez",), "ack"), (("fark", "etmez"), "ack"),
    (("kolay", "gelsin"), "thanks"), (("rica", "ederim"), "thanks"), (("rica", "ederiz"), "thanks"),
    (("bir", "sey", "degil"), "thanks"), (("bisey", "degil"), "thanks"), (("ne", "demek"), "thanks"),
    (("gorusmek", "uzere"), "thanks"), (("iyi", "gunler"), "thanks"), (("iyi", "aksamlar"), "thanks"),
    (("iyi", "geceler"), "thanks"), (("iyi", "calismalar"), "thanks"), (("hayirli", "isler"), "thanks"),
    (("hayirli", "aksamlar"), "thanks"), (("hayirli", "geceler"), "thanks"), (("afiyet", "olsun"), "thanks"),
    (("alah", "razi", "olsun"), "thanks"), (("eline", "saglik"), "thanks"), (("elinize", "saglik"), "thanks"),
    (("elerinize", "saglik"), "thanks"), (("kendine", "iyi", "bak"), "thanks"),
), key=lambda p: -len(p[0]))
_CLOSER_PHRASES = [(tuple(_squash(w) for w in words), kind) for words, kind in _CLOSER_PHRASES]
_CLOSER_KNOWN = _ACK_WORDS | _THANKS_WORDS | _WEAK_WORDS | _COMING_WORDS | _CLOSER_EXTRA
_FUZZY_THANKS = ("tesekurler", "tesekur", "sagolun", "eyvalah")  # already squashed
GREETING_WORDS = {
    "merhaba", "merhabalar", "mrb", "mrhb", "selam", "selamlar", "slm", "selamun", "aleykum",
    "kolay", "gelsin", "iyi", "aksamlar", "gunler", "gunaydin", "hayirli", "isler", "calismalar",
    "hosgeldiniz", "abi", "abla", "hocam", "sayin", "efendim", "hanim", "bey",
}
_QUESTION_RX = re.compile(
    r"\b(mi|mu|misin|musun|misiniz|musunuz|miyiz|muyuz|midir|mudur|miydi|muydu|miyim|muyum|"
    r"nasil|hangi|hangisi|kac|kacta|nereye|nerede|nerde|ne zaman|neresi|kim)\b")


def is_question(text):
    """Does this (shop) message ask the guest something? ("?" or a Turkish question particle/word)."""
    if not text:
        return False
    if "?" in str(text):
        return True
    return bool(_QUESTION_RX.search(norm(text)))


def _closer_units(text):
    """Squashed tokens with split words glued back ("tesekkur ler" → "tesekkurler")."""
    toks = [_squash(t) for t in tokens(text)]
    out = []
    i = 0
    while i < len(toks):
        tok = toks[i]
        if i + 1 < len(toks) and toks[i + 1] not in _CLOSER_KNOWN and not toks[i + 1].isdigit():
            glued = _squash(tok + toks[i + 1])
            if glued in _CLOSER_KNOWN and len(toks[i + 1]) <= 4:
                out.append(glued)
                i += 2
                continue
        if (tok not in _CLOSER_KNOWN and i + 1 < len(toks) and not tok.isdigit()
                and _squash(tok + toks[i + 1]) in (_ACK_WORDS | _THANKS_WORDS) and len(tok) <= 4):
            out.append(_squash(tok + toks[i + 1]))  # "sağ ol", "sağ olun"
            i += 2
            continue
        if tok not in _CLOSER_KNOWN and len(tok) >= 6 and not tok.isdigit():
            if difflib.get_close_matches(tok, _FUZZY_THANKS, n=1, cutoff=0.84):
                tok = "tesekurler"
            elif tok.startswith(("tesekur", "tsekur", "tesekkur")) and len(tok) <= 16:
                tok = "tesekurler"  # teşekkürlerrr, teşekkürederim, teşekkürlerimi…
        out.append(tok)
        i += 1
    return out


def closer_kind(text, after_question=False):
    """'ack' | 'thanks' | None — see the comment above. Media-only messages are NOT closers
    (a photo may be a payment receipt); a sticker is handled by the caller.

    after_question: the previous shop message asked something, so a lone "evet"/"hayır" is an
    answer the cashier must read, not a closer.
    """
    if text is None:
        return None
    raw = str(text).strip()
    if not raw:
        return None
    if not re.search(r"[0-9A-Za-zÀ-ɏ]", raw):
        # emoji / punctuation only — but a lone "?" is a question
        return None if "?" in raw else "thanks"
    if "?" in raw:
        return None
    units = _closer_units(raw)
    if not units:
        return "thanks"
    kinds = set()
    rest = []
    i = 0
    while i < len(units):
        for words, kind in _CLOSER_PHRASES:
            if tuple(units[i:i + len(words)]) == words:
                kinds.add(kind)
                i += len(words)
                break
        else:
            rest.append(units[i])
            i += 1
    coming = any(t in _COMING_WORDS for t in rest)
    for tok in rest:
        if tok in _ACK_WORDS or tok in _COMING_WORDS:
            kinds.add("ack")
        elif tok in _THANKS_WORDS:
            kinds.add("thanks")
        elif tok in _WEAK_WORDS:
            kinds.add("weak")
        elif tok in _CLOSER_EXTRA:
            continue
        elif coming and (tok.isdigit() or tok in _COMING_EXTRA):
            continue
        else:
            return None
    if not kinds:
        return None
    if kinds == {"weak"}:
        return None if after_question else "ack"
    return "ack" if ("ack" in kinds or "weak" in kinds) else "thanks"


def is_closer(text, after_question=False):
    """A message that needs no answer: thanks, ok, "geliyorum", a lone emoji."""
    return bool(closer_kind(text, after_question=after_question))


def is_greeting_only(text):
    toks = tokens(text)
    return bool(toks) and all(t in GREETING_WORDS for t in toks)


# --------------------------------------------------------------------------- payment & address
PAYMENT_LABELS = {"nakit": "Nakit", "kart": "Kapıda kart", "havale": "Havale/EFT"}
_PAY_RX = [
    ("kart", re.compile(r"(\bkart\w*|\bkredi\w*|\bpos\b|\btemassiz\b)")),
    ("nakit", re.compile(r"(\bnakit\w*|\bcash\b|\bpesin\w*)")),
    ("havale", re.compile(r"(\bhavale\w*|\beft\b|\biban\b)")),
]


def detect_payment(text):
    """'nakit' | 'kart' | 'havale', or None when absent or ambiguous ("havale ya da nakit?")."""
    f = norm(text)
    found = {key for key, rx in _PAY_RX if rx.search(f)}
    return found.pop() if len(found) == 1 else None


# --------------------------------------------------------------------------- order parsing
NUMBER_WORDS = {
    "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8,
    "dokuz": 9, "on": 10, "yarim": 0.5, "bi": 1, "birer": 1, "ikiser": 2,
}
QTY_UNITS = {"tane", "adet", "porsiyon", "porsiyonluk", "tanesi", "taneden", "adedi"}
SIZE_SUFFIX = {"li", "lu", "lik", "luk"}
SEPARATORS_RX = re.compile(r"\s*(?:[,;+]|\s(?:ve|bir de|birde|bi de|bide|ayrica|ayrıca)\s)\s*", re.IGNORECASE)
MOD_WORDS = {
    "bol", "az", "ekstra", "extra", "duble", "double", "buyuk", "kucuk", "sicak", "soguk", "buzlu",
    "yaninda", "sade", "orta", "sekerli", "light", "ilik",
}
ADDON_WORDS = {
    "sos", "sosu", "soslu", "seker", "sut", "buz", "krema", "kaymak", "bal", "cikolata", "peynir",
    "tereyag", "findik", "karamel", "kopuk", "shot", "espresso", "tarcin", "limon", "nane",
}
STOP_WORDS = GREETING_WORDS | {
    "gonder", "gonderin", "gonderir", "gonderirmisiniz", "gonderebilir", "gonderebilirmisiniz", "gondermek",
    "misiniz", "misin", "mi", "mu", "musunuz", "istiyorum", "isterim", "istiyoruz", "istiyoz", "alabilir",
    "alabilirmiyim", "miyim", "alayim", "alalim", "alicam", "alacagim", "olsun", "olabilir", "de", "da",
    "ve", "ile", "icin", "bana", "bize", "siparis", "siparisi", "siparisim", "vermek", "verecegim",
    "vericem", "ekle", "ekleyin", "ekler", "lutfen", "rica", "ederim", "sey", "birde", "ayrica", "bide",
    "yapar", "yaparmisiniz", "yollar", "yollayin", "getir", "getirin", "getirir", "paket", "eve",
    "adet", "tane", "porsiyon", "tanesi", "cok", "tesekkurler", "tesekkur", "sagolun", "su an", "simdi",
    "hemen", "acil", "bi", "bu", "su", "o", "la", "ya", "ama", "fakat", "yalniz", "sadece",
}
# "su" is water; keep it as a product word when it stands alone (handled in parse_segment).
_KEEP_ALONE = {"su"}

# Turkish words guests write → English words of the POS product names (folded).
TR_EN = {
    "cikolata": "chocolate", "cikolatali": "chocolate", "kruvasan": "croissant", "kruasan": "croissant",
    "kruvasn": "croissant", "sufle": "souffle", "vafel": "waffle", "wafel": "waffle", "vaffle": "waffle",
    "krep": "crepe", "dondurma": "ice cream", "dondurmali": "ice cream", "kahve": "coffee",
    "kahvesi": "coffee", "turk": "turkish", "cay": "tea", "su": "water", "limonata": "lemonade",
    "portakal": "orange", "suyu": "juice", "meyve": "fruit", "meyveli": "fruit", "cilek": "strawberry",
    "cilekli": "strawberry", "muz": "banana", "muzlu": "banana", "findik": "hazelnut",
    "findikli": "hazelnut", "fistik": "pistachio", "fistikli": "pistachio", "beyaz": "white",
    "sutlu": "milk", "bitter": "dark", "karamel": "caramel", "karamelli": "caramel", "tost": "toast",
    "omlet": "omelette", "yumurta": "egg", "peynir": "cheese", "peynirli": "cheese",
    "kahvalti": "breakfast", "kahvaltisi": "breakfast", "tabagi": "plate", "tabak": "plate",
    "pankek": "pancake", "salata": "salad", "makarna": "pasta", "sandvic": "sandwich", "kek": "cake",
    "pasta": "cake", "kurabiye": "cookie", "buzlu": "iced", "soguk": "cold", "sicak": "hot",
    "nar": "pomegranate", "elma": "apple", "limon": "lemon", "nane": "mint", "tatli": "dessert",
    "kase": "bowl", "kutu": "box", "kutusu": "box", "hediye": "gift", "rulo": "roll", "rol": "roll",
    "fondu": "fondue", "kakao": "cocoa", "moka": "mocha", "amerikano": "americano",
    "espiresso": "espresso", "filtre": "filter", "sahlep": "salep", "brovni": "brownie",
    "sut": "milk", "bal": "honey", "kaymak": "cream", "patates": "potato", "kizartmasi": "fries",
    "tavuk": "chicken", "et": "meat", "kofte": "meatball", "sicakcikolata": "hot chocolate",
}

_SUFFIXES = ("lari", "leri", "lar", "ler", "si", "su", "yi", "yu", "ya", "ye", "li", "lu", "i", "u", "a", "e")


def strip_suffix(tok, vocab=()):
    """Light Turkish suffix stripping, only when the stem is a known word (avoids latte → latt)."""
    if tok in vocab or tok in TR_EN or len(tok) < 4:
        return tok
    for suf in _SUFFIXES:
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            stem = tok[: -len(suf)]
            if stem in vocab or stem in TR_EN:
                return stem
    return tok


def translate_tokens(toks, vocab=()):
    out = []
    keys = list(TR_EN)
    for t in toks:
        if t in vocab:
            out.append(t)
            continue
        s = strip_suffix(t, vocab)
        if s in TR_EN:
            out.extend(TR_EN[s].split())
        elif s in vocab:
            out.append(s)
        elif len(s) >= 4:
            close = difflib.get_close_matches(s, keys, n=1, cutoff=0.82)
            out.extend(TR_EN[close[0]].split() if close else [s])
        else:
            out.append(s)
    return out


def _qty_of(tok, nxt):
    """Quantity in a token (and whether the next token is consumed), or (None, False)."""
    if nxt in SIZE_SUFFIX:
        return None, False
    m = re.fullmatch(r"(\d{1,2})x|x(\d{1,2})", tok)
    if m:
        return float(m.group(1) or m.group(2)), False
    if tok.isdigit():
        n = int(tok)
        if 1 <= n <= 50:
            return float(n), nxt in QTY_UNITS or nxt == "x"
        return None, False
    if tok in NUMBER_WORDS:
        # "bir" is also the article ("bir latte"): quantity 1 either way.
        return float(NUMBER_WORDS[tok]), nxt in QTY_UNITS
    return None, False


def _new_item():
    return {"qty": None, "size": None, "mods": [], "words": [], "raw": ""}


def split_segments(text):
    """Lines → segments on newline , ; + 've' 'bir de' … (guests split one order across words)."""
    out = []
    for line in re.split(r"[\r\n]+", str(text or "")):
        for seg in SEPARATORS_RX.split(" %s " % line):
            seg = seg.strip(" .!")
            if seg:
                out.append(seg)
    return out


def parse_segment(seg):
    """One segment → one or more raw items {qty, size, mods, words, raw}."""
    toks = tokens(seg)
    items, cur = [], _new_item()
    i = 0
    while i < len(toks):
        t = toks[i]
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        # pack size: "11 li", "11li", "6'lı" (never a quantity)
        m = re.fullmatch(r"(\d{1,3})(li|lu|lik|luk)", t)
        if m or (t.isdigit() and nxt in SIZE_SUFFIX):
            cur["size"] = "%s li" % (m.group(1) if m else t)
            i += 1 if m else 2
            continue
        if t in ("x", "×") and nxt.isdigit() and cur["words"] and cur["qty"] is None:
            cur["qty"] = float(nxt) if 1 <= int(nxt) <= 50 else None
            i += 2
            continue
        mx = re.fullmatch(r"x(\d{1,2})", t)
        if mx and cur["words"] and cur["qty"] is None:
            cur["qty"] = float(mx.group(1))  # "latte x3": the quantity comes after the product
            i += 1
            continue
        q, consume = _qty_of(t, nxt)
        if q is not None:
            if cur["words"] or cur["size"]:
                items.append(cur)
                cur = _new_item()
            if cur["qty"] is None:
                cur["qty"] = q
            i += 2 if consume else 1
            continue
        if len(t) > 4 and (t.endswith("siz") or t.endswith("suz")):
            cur["mods"].append(t)
            i += 1
            continue
        if t in MOD_WORDS:
            if nxt in ADDON_WORDS:
                cur["mods"].append("%s %s" % (t, nxt))
                i += 2
            else:
                cur["mods"].append(t)
                i += 1
            continue
        if t in STOP_WORDS and not (t in _KEEP_ALONE and not cur["words"] and (not nxt or nxt in STOP_WORDS)):
            i += 1
            continue
        cur["words"].append(t)
        i += 1
    items.append(cur)
    items = [it for it in items if it["qty"] is not None or it["size"] or it["words"] or it["mods"]]
    for it in items:
        it["raw"] = seg
    return items


def item_key(item):
    """Dictionary key of an item: its product words plus the pack size ("kruvasan", "11 li")."""
    parts = list(item.get("words") or [])
    if item.get("size"):
        parts.append(item["size"].replace(" ", ""))
    return " ".join(parts)


def alias_key(text):
    """Normalised dictionary key: "11'li" and "11 li" → "11li"."""
    return re.sub(r"\b(\d+) (li|lu|lik|luk)\b", r"\1\2", norm(text))


def analyse(text):
    """Split guest text into product items, address, payment and leftover notes (no matching yet)."""
    out = {"items": [], "address": [], "payment": None, "notes": [], "ignored": []}
    payments = set()
    for seg in split_segments(text):
        tags = set(classify(seg))
        if is_greeting_only(seg) or is_closer(seg):
            out["ignored"].append(seg)
            continue
        raw_items = parse_segment(seg)
        has_qty = any(it["qty"] is not None or it["size"] for it in raw_items)
        if "odeme" in tags and not has_qty:
            p = detect_payment(seg)
            if p:
                payments.add(p)
            else:
                out["notes"].append(seg)
            continue
        if "adres" in tags and not ("siparis" in tags and has_qty):
            out["address"].append(seg)
            continue
        if tags & {"soru", "durum", "sikayet", "rezervasyon"} and not has_qty:
            out["ignored"].append(seg)
            continue
        for it in raw_items:
            if not it["words"] and not it["size"] and it["mods"]:
                # "şekersiz" on its own line belongs to the item before it
                if out["items"]:
                    out["items"][-1]["mods"].extend(it["mods"])
                else:
                    out["notes"].append(seg)
                continue
            out["items"].append(it)
    out["payment"] = payments.pop() if len(payments) == 1 else None
    out["address"] = ", ".join(out["address"])
    return out


# --------------------------------------------------------------------------- matching
BAND_GREEN = 0.85
BAND_CHECK = 0.6


def _trigrams(s):
    s = "  %s " % s
    return {s[i:i + 3] for i in range(len(s) - 2)}


def _soft_jaccard(a, b):
    if not a or not b:
        return 0.0
    hit = 0.0
    used = set()
    for t in a:
        best, best_j = 0.0, None
        for j, u in enumerate(b):
            if j in used:
                continue
            r = 1.0 if t == u else (difflib.SequenceMatcher(None, t, u).ratio() if abs(len(t) - len(u)) <= 3 else 0.0)
            if r > best:
                best, best_j = r, j
        if best >= 0.8:
            hit += best
            used.add(best_j)
    return hit / (len(a) + len(b) - hit)


def similarity(query_tokens, name_tokens):
    """max(soft token Jaccard, difflib ratio, trigram Jaccard) between two token lists."""
    if not query_tokens or not name_tokens:
        return 0.0
    qa, na = " ".join(query_tokens), " ".join(name_tokens)
    if qa == na:
        return 1.0
    jac = _soft_jaccard(query_tokens, name_tokens)
    seq = difflib.SequenceMatcher(None, qa, na).ratio()
    ta, tb = _trigrams(qa), _trigrams(na)
    tri = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    return max(jac, seq, tri)


def band(score):
    return "green" if score >= BAND_GREEN else ("check" if score >= BAND_CHECK else "grey")


class ProductIndex:
    """Products of one POS (names in every language available) plus the branch dictionary.

    products: iterable of {"id": int, "names": [str, ...]}
    aliases:  iterable of {"key": str, "product_id": int, "confirmed": bool}
    """

    def __init__(self, products, aliases=()):
        self.entries = []
        self.vocab = set()
        for p in products:
            seen = set()
            for name in p.get("names") or []:
                toks = tokens(name)
                key = " ".join(toks)
                if not toks or key in seen:
                    continue
                seen.add(key)
                self.entries.append((p["id"], toks))
                self.vocab.update(toks)
        self.alias = {}
        for a in aliases:
            key = alias_key(a.get("key"))
            if key:
                prev = self.alias.get(key)
                if not prev or (a.get("confirmed") and not prev[1]):
                    self.alias[key] = (a["product_id"], bool(a.get("confirmed")))

    def _variants(self, words, mods):
        """Query forms: as written, suffix-stripped, translated; and translated with the modifiers."""
        core = list(words)
        stripped = [strip_suffix(t, self.vocab) for t in core]
        mod_toks = [t for m in mods for t in m.split()]
        return {"core": [core, stripped, translate_tokens(core, self.vocab)],
                "full": translate_tokens(mod_toks + core, self.vocab)}

    def match(self, item, limit=3):
        """[(product_id, score, via)] best first; via ∈ alias, name, size."""
        key = item_key(item)
        scores = {}

        def put(pid, score, via):
            if score > scores.get(pid, (0, ""))[0]:
                scores[pid] = (score, via)

        if key and alias_key(key) in self.alias:
            pid, confirmed = self.alias[alias_key(key)]
            put(pid, 1.0 if confirmed else 0.84, "alias")
        words, mods = item.get("words") or [], item.get("mods") or []
        if words:
            groups = self._variants(words, mods)
            full = groups["full"]
            for pid, name_toks in self.entries:
                core_score = max(similarity(v, name_toks) for v in groups["core"] if v)
                full_score = similarity(full, name_toks) if full and mods else 0.0
                put(pid, max(full_score, core_score - 0.02 if mods else core_score), "name")
            # confirmed dictionary entries also help near spellings ("kruvasn")
            for akey, (pid, confirmed) in self.alias.items():
                if confirmed:
                    put(pid, similarity(tokens(key), akey.split()) * 0.95, "alias")
        if item.get("size") and not words:
            n = item["size"].split()[0]
            for pid, name_toks in self.entries:
                if n in name_toks or ("%sli" % n) in name_toks or ("%slu" % n) in name_toks:
                    put(pid, 0.7, "size")  # mustard at best: a pack size is never guessed green
        ranked = sorted(scores.items(), key=lambda kv: -kv[1][0])[:limit]
        return [(pid, round(sc, 3), via) for pid, (sc, via) in ranked]


def parse_order(text, index):
    """Guest text → draft cart: lines (with candidates and bands), address, payment, notes."""
    data = analyse(text)
    lines = []
    for it in data["items"]:
        cands = index.match(it) if index else []
        top = cands[0][1] if cands else 0.0
        has_qty = it["qty"] is not None or bool(it["size"])
        if not has_qty and top < BAND_CHECK:
            data["notes"].append(it["raw"])  # free text without a quantity and no product: just a note
            continue
        # modifiers already part of the chosen product name ("buzlu" in "Iced Latte") are not repeated
        mods = list(it["mods"])
        lines.append({
            "key": item_key(it),
            "raw": it["raw"],
            "qty": it["qty"] if it["qty"] is not None else 1.0,
            "size": it["size"],
            "mods": mods,
            "candidates": [{"product_id": pid, "score": sc, "via": via} for pid, sc, via in cands],
            "band": band(top) if cands else "grey",
        })
    return {"lines": lines, "address": data["address"], "payment": data["payment"],
            "notes": data["notes"], "ignored": data["ignored"]}


# --------------------------------------------------------------------------- thread state
WINDOW_HOURS = 24  # WhatsApp free-reply window; an unanswered guest message older than this never alarms
CLOSER_BURST_SECONDS = 120  # "2 latte" + "teşekkürler" right after it: politeness, the order still waits


def new_state():
    return {
        "unanswered": False, "wait_since": False, "tags": [], "preview": "", "last_in_at": False,
        "last_in_msg_id": 0, "last_out_at": False, "last_out_kind": False, "last_out_label": False,
        "last_out_question": False, "last_activity_at": False, "last_msg_id": 0, "hold_until": False,
        "hold_used": False, "reply_delay_sec": 0, "reopened": False,
    }


def _arrived_late(st, msg):
    """True for a guest message written before our last reply, or a reply of ours written
    before the guest's waiting question (both delivered out of order)."""
    when = msg.get("date")
    if not when:
        return False
    try:
        if msg["dir"] == "in":
            return bool(st.get("last_out_at")) and when < st["last_out_at"]
        return bool(st.get("unanswered") and st.get("wait_since")) and when < st["wait_since"]
    except TypeError:
        return False


def fold_thread_state(state, msg):
    """Apply one message to the thread state ("waiting for us" rule of DESIGN 2.2).

    msg: {"id", "date" (naive UTC datetime), "dir": "in"|"out", "text", "media_kind", "media_label",
          "kind": guest|pos|phone|auto|odoo, "label"}
    Returns the new state (the input is not modified). Messages at or below
    state["last_msg_id"] are ignored, so the function is idempotent.

    state["unanswered"] only says "the last real guest message is not answered and is not a closer".
    Whether that still ALARMS depends on the clock: see wait_status().
    """
    st = dict(state)
    if msg["id"] <= (st.get("last_msg_id") or 0):
        return st
    st["last_msg_id"] = msg["id"]
    text = (msg.get("text") or "").strip()
    st["reopened"] = False
    late = _arrived_late(st, msg)
    if not st.get("last_activity_at") or not msg["date"] or msg["date"] >= st["last_activity_at"]:
        st["last_activity_at"] = msg["date"]
    if late:
        # Written before the newest message of the other side but delivered after it (a retried
        # delivery keeps its WhatsApp time): it neither reopens nor closes the conversation.
        if msg["dir"] == "in" and (not st.get("last_in_at") or msg["date"] > st["last_in_at"]):
            st["last_in_at"] = msg["date"]
            st["last_in_msg_id"] = msg["id"]
        if msg["dir"] != "in" and (not st.get("last_out_at") or msg["date"] > st["last_out_at"]):
            st["last_out_at"] = msg["date"]
        return st
    if msg["dir"] == "in":
        prev_in = st.get("last_in_at")
        prev_preview = st.get("preview") or ""
        st["last_in_at"] = msg["date"]
        st["last_in_msg_id"] = msg["id"]
        st["preview"] = (text or msg.get("media_label") or "")[:160]
        if text:
            kind = closer_kind(text, after_question=bool(st.get("last_out_question")))
        else:
            # media only: a sticker is a closer; a photo / video / voice note is not (payment receipt…)
            kind = "thanks" if msg.get("media_kind") == "sticker" else None
        if kind:
            if st.get("unanswered") and kind == "thanks" and prev_in:
                try:
                    gap = (msg["date"] - prev_in).total_seconds()
                except Exception:  # noqa: BLE001
                    gap = None
                if gap is not None and 0 <= gap <= CLOSER_BURST_SECONDS:
                    # politeness sent together with an unanswered request: the request still waits
                    st["preview"] = prev_preview or st["preview"]
                    return st
            st["unanswered"] = False
            st["wait_since"] = False
            st["hold_until"] = False
            return st
        msg_tags = classify(text) if text else []
        if not st.get("unanswered"):
            st["unanswered"] = True
            st["wait_since"] = msg["date"]
            st["tags"] = msg_tags
            st["hold_used"] = False
            st["reply_delay_sec"] = 0
            st["reopened"] = True
        else:
            st["tags"] = sorted(set(st.get("tags") or []) | set(msg_tags), key=lambda t: -TAG_WEIGHTS[t])
        return st
    # ours: POS, phone echo, automatic or Discuss
    if st.get("unanswered") and st.get("wait_since") and not st.get("reply_delay_sec"):
        try:
            st["reply_delay_sec"] = int((msg["date"] - st["wait_since"]).total_seconds())
        except Exception:  # noqa: BLE001
            pass
    st["unanswered"] = False
    st["wait_since"] = False
    st["hold_until"] = False
    st["last_out_at"] = msg["date"]
    st["last_out_kind"] = msg.get("kind") or "odoo"
    st["last_out_label"] = msg.get("label") or False
    st["last_out_question"] = is_question(text)
    if not st.get("preview"):
        st["preview"] = text[:160]
    return st


def wait_status(state, now, window_hours=WINDOW_HOURS):
    """'waiting' | 'stale' | 'answered' at the moment `now` (naive UTC datetime).

    waiting — the guest's last real message is unanswered AND recent (inside the 24 h window): it alarms
              and is counted in the badge;
    stale   — unanswered but older than the window ("Eski · pencere kapandı"): calm, never counted;
    answered — everything else (our reply, a closer, a sticker).
    """
    if not state.get("unanswered"):
        return "answered"
    last_in = state.get("last_in_at") or state.get("wait_since")
    if not last_in:
        return "stale"
    try:
        age = (now - last_in).total_seconds()
    except Exception:  # noqa: BLE001
        return "stale"
    return "waiting" if age < window_hours * 3600 else "stale"


def opening_bounds(now, open_from, open_to):
    """(is_open, last_open_at, previous_close_at) in the branch's LOCAL naive time.

    open_from / open_to are float hours (8.0, 23.5). Equal values = always open → (True, None, None).
    A closing hour below the opening hour means "after midnight" (10:00–02:00).
    """
    open_from = float(open_from or 0.0)
    open_to = float(open_to or 0.0)
    if open_from == open_to:
        return True, None, None
    span = (open_to - open_from) % 24.0
    open_at = datetime(now.year, now.month, now.day) + timedelta(hours=open_from)
    if open_at > now:
        open_at -= timedelta(days=1)
    close_at = open_at + timedelta(hours=span)
    prev_close = open_at - timedelta(hours=24.0 - span)
    return now < close_at, open_at, prev_close


def effective_wait_start(wait_since, now, open_from, open_to):
    """Where the waiting timer starts (local naive datetimes).

    Always the guest's first unanswered message — except a message that arrived while the shop was
    closed (after the last closing, before the last opening): that one starts counting at opening
    time. A message from before the last closing is never moved forward: it really has been waiting.
    """
    _open, open_at, prev_close = opening_bounds(now, open_from, open_to)
    if open_at is None or not wait_since:
        return wait_since
    if prev_close <= wait_since < open_at:
        return open_at
    return wait_since


def wait_minutes(wait_since, now, open_from, open_to):
    """Minutes shown on the timer; 0 while the shop is closed ("Açılışta")."""
    if not wait_since:
        return 0
    is_open, _open_at, _prev_close = opening_bounds(now, open_from, open_to)
    if not is_open:
        return 0
    start = effective_wait_start(wait_since, now, open_from, open_to)
    return max(0, int((now - start).total_seconds() // 60))


def unresolved_placeholders(text):
    """{ad}, {süre}… left in a quick reply the cashier did not fill in."""
    return re.findall(r"\{[^{}\s]{1,20}\}", text or "")
