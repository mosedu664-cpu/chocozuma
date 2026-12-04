# -*- coding: utf-8 -*-
"""Pure helpers (no ORM): phone normalisation, codes, Turkish text matching."""
import re
import secrets
import unicodedata

# Crockford base32 without I, L, O, U: no look-alike characters on a receipt.
CODE_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LEN = 8
CODE_RE = re.compile(r"ZUMA[\s\-_:.]*([0-9A-Z]{4})[\s\-]?([0-9A-Z]{4})(?![0-9A-Z])", re.IGNORECASE)
# A guest who cannot scan may type only the serial printed on the banknote: "ABCD EFGH".
BARE_RE = re.compile(r"^\W*([0-9A-Z]{4})[\s\-]?([0-9A-Z]{4})\W*$", re.IGNORECASE)
# Look-alikes a guest may type for characters the code never uses.
_ALIAS = str.maketrans({"O": "0", "I": "1", "L": "1", "U": "V"})
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def new_order_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))


def new_reward_token():
    # Digits only: USB scanners act as keyboards and the Turkish Q layout garbles letters.
    return "99" + "".join(secrets.choice("0123456789") for _ in range(10))


def normalize_phone(raw):
    """Return +90XXXXXXXXXX for Turkish mobiles, +<digits> for others, or False."""
    if not raw:
        return False
    digits = re.sub(r"\D", "", str(raw))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("05"):
        digits = "90" + digits[1:]
    elif len(digits) == 10 and digits.startswith("5"):
        digits = "90" + digits
    if len(digits) < 8 or len(digits) > 15:
        return False
    return "+" + digits


def norm_text(text):
    """Lowercase, Turkish-safe, accents removed: 'KÂSE', 'Kase', 'kâse' -> 'kase'."""
    if not text:
        return ""
    t = text.replace("İ", "i").replace("I", "i").replace("ı", "i")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t.lower()).strip()


def _clean_code_text(text):
    t = unicodedata.normalize("NFKC", text).translate(_DIGITS)
    return t.replace("İ", "I").replace("ı", "I").upper()


def extract_code(text):
    """The receipt code in a message: from the prefilled QR text, or typed by hand."""
    code, _bare = extract_code_ex(text)
    return code


def extract_code_ex(text):
    """(code, bare). bare=True when the guest typed only the 8 characters, without 'ZUMA'."""
    if not text:
        return False, False
    t = _clean_code_text(text)
    m = CODE_RE.search(t)
    bare = False
    if not m:
        m = BARE_RE.match(t.strip())
        bare = True
    if not m:
        return False, False
    code = (m.group(1) + m.group(2)).translate(_ALIAS)
    if not all(c in CODE_ALPHABET for c in code):
        return False, False
    if bare and not any(c.isdigit() for c in code):
        return False, False  # "TESEKKUR" and other plain words are not codes
    return code, bare


# On the shop's own number guests also chat about orders, so only words nobody uses in an order
# conversation act at any time. "evet" / "hayır" answer the consent question only (24 hours after it).
KEYWORDS = {
    "balance": {"kese", "kesem", "bakiye"},
    "code": {"kod", "kodum"},
    "optin": {"evet"},
    "consent_no": {"hayir", "hayir, tesekkurler"},
    "optout": {"durdur", "stop"},
}
CONSENT_WINDOW_HOURS = 24


def keyword_intent(text):
    t = norm_text(text)
    t = re.sub(r"[^a-z, ]", "", t).strip(" ,")
    for intent, words in KEYWORDS.items():
        if t in words:
            return intent
    return False


def bean_row(beans, small_at, cycle_len):
    """● ● ● ○ up to the next gift."""
    total = small_at if beans < small_at else cycle_len
    beans = max(0, min(beans, total))
    return " ".join(["●"] * beans + ["○"] * (total - beans))


def fmt_token(token):
    return " ".join(token[i:i + 4] for i in range(0, len(token), 4))


GIFT_NAMES = {"small": "Şefin İkramı", "big": "Hazine Tabağı"}

# Customer-facing texts (Turkish). "siz" form, only the ✦ mark, hospitality words (ikram, misafir).
MESSAGES = {
    "prelaunch_intro": "Kakao Hazinesi {day}'ta açılıyor ✦",
    "prelaunch": "Kakao Hazinesi {day}'ta açılıyor ✦ Taneniz şimdiden kesenizde, sizi bekliyor.",
    "welcome": "Kakao Hazinesi'ne hoş geldiniz{name} ✦\nFişinizden 1 tane + hoş geldin hediyesi 1 tane = 2 tane.\n{row}\n{gift}'na {left} tane kaldı.{contact}",
    "consent": "Choco Zuma'nın size özel ikram, kampanya ve duyurularını ara sıra WhatsApp'tan göndermesine onay veriyor musunuz? Onay için «Evet», istemiyorsanız «Hayır» yazın. Cevabınız kesenizi etkilemez; onayınızı dilediğiniz an «durdur» yazarak geri alabilirsiniz.\nAydınlatma metni: {kvkk_url}",
    "credit": "Kakao taneniz kesenize eklendi ✦\n{row}\n{gift}'na {left} tane kaldı.",
    "gift_small": "Dördüncü kakao taneniz kesenizde ✦\nŞefin İkramı sizi bekliyor: {dish}, bizden size.\nBir sonraki gelişinizde sipariş verirken bu kodu göstermeniz yeterli:\n{token}\nSon gün: {expiry}",
    "gift_big": "Keseniz doldu ✦\nHazine Tabağı artık sizin: {dish}, bizden size.\nBir sonraki gelişinizde sipariş verirken bu kodu göstermeniz yeterli:\n{token}\nSon gün: {expiry}\nKeseniz yeni taneler için yeniden açıldı.",
    "balance": "Kesenizde {beans} kakao tanesi var ✦\n{row}\n{gift}'na {left} tane kaldı.",
    "code_line": "{gift} kodunuz: {token} (son gün {expiry})",
    "no_code": "Şu an bekleyen bir ikramınız yok. {gift}'na {left} tane kaldı.",
    "already_yours": "Bu fişin tanesi zaten kesenizde ✦\n{row}\n{gift}'na {left} tane kaldı.",
    "used": "Bu fişin tanesi daha önce bir keseye eklenmiş. Bir karışıklık varsa buradan yazın, hemen bakalım.",
    "expired": "Bu fişin süresi dolmuş. Bir sonraki gelişinizde taneniz sizi bekliyor olacak.",
    "invalid": "Bu kodu bulamadık. Fişteki QR'ı bir kez daha okutabilir misiniz?",
    "pending": "Hesabınız kapandığında taneniz kesenize kendiliğinden eklenecek ✦",
    "daily": "Bugünkü taneniz zaten kesenizde. Yarın görüşmek üzere ✦",
    "small_order": "Bu fiş Kakao Hazinesi'ne dahil değil. Yine bekleriz ✦",
    "optin": "Teşekkür ederiz. İkramınız hazır olduğunda haber vereceğiz ✦",
    "intro": "Merhaba, Choco Zuma'ya hoş geldiniz ✦\nBu numara Kakao Hazinesi'nin numarasıdır. Her ziyaretinizde fişinizdeki kodu kameranızla okutun; kakao taneleriniz burada birikir.\n{small_at} tanede Şefin İkramı, {cycle_len} tanede Hazine Tabağı sizin.\nBakiyeniz için «kese», ikram kodlarınız için «kod» yazmanız yeterli.{contact}",
    "contact_line": "\nSipariş, rezervasyon ve diğer sorularınız için: wa.me/{number}",
    "optout": "Bilgilendirme mesajlarını durdurduk. Keseniz aynen devam ediyor.",
    "branch_no_member": "Kakao Hazinesi'nde henüz bir keseniz yok ✦\nBir sonraki ziyaretinizde fişinizdeki QR'ı kameranızla okutmanız yeterli; ilk tanenizle birlikte hoş geldin hediyeniz de kesenize eklenir.",
}
