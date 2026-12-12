import imaplib
import email
from email.header import decode_header
import quopri
import base64
import hashlib
import html as html_lib
import os
import re
import time
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.request

BOT_TOKEN = os.getenv("BOT_TOKEN", "ضع_هنا_TOKEN_البوت").strip()

GROUP_CHAT_ID = os.getenv("GROUP_CHAT_ID", "-1005853368633").strip()
DISNEY_SEND_PRIVATE = os.getenv("DISNEY_SEND_PRIVATE", "false").lower() in ("1", "true", "yes")
PRIVATE_CHAT_ID = os.getenv("PRIVATE_CHAT_ID", "877080296").strip()

IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com").strip()
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
EMAIL_USER = os.getenv("EMAIL_USER", "your_email@example.com").strip()
EMAIL_PASS = os.getenv("EMAIL_PASS", "your_app_password_or_password").strip()

# صندوق مستقل مخصص لرسائل Disney+ (يُرسل عبر البوت نفسه إلى GROUP_CHAT_ID)
DISNEY_EMAIL_USER = os.getenv("DISNEY_EMAIL_USER", "").strip()
DISNEY_EMAIL_PASS = os.getenv("DISNEY_EMAIL_PASS", "").strip()
DISNEY_IMAP_HOST = os.getenv("DISNEY_IMAP_HOST", "imap.gmail.com").strip()
DISNEY_IMAP_PORT = int(os.getenv("DISNEY_IMAP_PORT", "993"))

# صيغة الحسابات الإضافية (لـ Netflix): email1:pass1,email2:pass2
EXTRA_MAIL_ACCOUNTS = os.getenv("EXTRA_MAIL_ACCOUNTS", "")
EXTRA_IMAP_HOST = os.getenv("EXTRA_IMAP_HOST", "outlook.office365.com").strip()
EXTRA_IMAP_PORT = int(os.getenv("EXTRA_IMAP_PORT", "993"))

CHECK_INTERVAL_SEC = int(os.getenv("CHECK_INTERVAL_SEC", "30"))
MESSAGE_TTL_SEC = int(os.getenv("MESSAGE_TTL_SEC", "86400"))
STATE_FILE = "sent_messages.json"

IMAGE_EXTENSIONS_PATTERN = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|svg|ico)$", re.I)

# حظر صريح لأي رسالة أو كود يتعلق بتغيير أو تحديث البريد الإلكتروني (بجميع اللغات)
EMAIL_CHANGE_BLOCK_PATTERN = re.compile(
    r"(?:"
    r"change\s+(?:your\s+|my\s+|the\s+)?(?:e-?mail|email)(?:\s+address)?|"
    r"(?:e-?mail|email)\s+(?:address\s+)?(?:change|update|verification\s+code|code)|"
    r"update\s+(?:your\s+|my\s+|the\s+)?(?:e-?mail|email)(?:\s+address)?|"
    r"new\s+(?:e-?mail|email)(?:\s+address)?|"
    r"verify\s+(?:your\s+)?new\s+(?:e-?mail|email)|"
    r"تغيير\s*(?:عنوان\s*)?(?:البريد(?:\s*الإلكتروني|\s*الالكتروني)?|الإيميل|الايميل)|"
    r"تحديث\s*(?:عنوان\s*)?(?:البريد(?:\s*الإلكتروني|\s*الالكتروني)?|الإيميل|الايميل)|"
    r"رمز\s*(?:تغيير|تحديث)\s*(?:البريد|الإيميل|الايميل)|"
    r"البريد(?:\s*الإلكتروني|\s*الالكتروني)?\s*الجديد|"
    r"cambiar\s+(?:tu\s+|mi\s+)?(?:direcci[oó]n\s+de\s+)?(?:correo(?:\s+electr[oó]nico)?|email)|"
    r"actualizar\s+(?:tu\s+|mi\s+)?(?:correo(?:\s+electr[oó]nico)?|email)|"
    r"nuevo\s+(?:correo(?:\s+electr[oó]nico)?|email)|"
    r"changer\s+(?:votre\s+|mon\s+)?(?:adresse\s+)?(?:e-?mail|email)|"
    r"modifier\s+(?:votre\s+|mon\s+)?(?:adresse\s+)?(?:e-?mail|email)|"
    r"nouvelle\s+adresse\s+(?:e-?mail|email)|"
    r"(?:e-?mail-adresse|email-adresse)\s+[äa]ndern|neue\s+(?:e-?mail-adresse|email-adresse)|"
    r"modifica(?:re)?\s+(?:il\s+tuo\s+)?(?:indirizzo\s+)?(?:e-?mail|email)|nuovo\s+indirizzo\s+(?:e-?mail|email)|"
    r"alterar\s+(?:o\s+seu\s+|seu\s+)?(?:e-?mail|email)|novo\s+(?:e-?mail|email)|"
    r"(?:e-?posta|mail)\s+de[gğ]i[sş]ikli[gğ]i|yeni\s+(?:e-?posta|mail)|"
    r"zmiana\s+adresu\s+(?:e-?mail|email)|nowy\s+adres\s+(?:e-?mail|email)|"
    r"смена\s+(?:адреса\s+)?(?:электронной\s+почты|почты|e-?mail)|новый\s+e-?mail|"
    r"メールアドレスの(?:変更|更新)|新しいメールアドレス|"
    r"이메일\s*(?:주소\s*)?(?:변경|수정)|새\s*이메일|"
    r"更改(?:电子)?邮箱|修改(?:电子)?邮箱|更新(?:电子)?邮箱|新(?:电子)?邮箱|更改(?:電子)?信箱|修改(?:電子)?信箱|更新(?:電子)?信箱"
    r")",
    re.I,
)

# حظر رسائل التوصيات والعروض الترويجية للأفلام والمسلسلات والرياضة
PROMO_BLOCK_PATTERN = re.compile(
    r"(?:"
    r"hier\s+ist\s+etwas,\s+das\s+ihnen\s+gefallen\s+k[öo]nnte|meine\s+liste|\babspielen\b|"
    r"something\s+you\s+might\s+like|my\s+list|watch\s+now|new\s+releases|trending\s+now|"
    r"algo\s+que\s+te\s+podr[ií]a\s+gustar|mi\s+lista|ver\s+ahora|"
    r"quelque\s+chose\s+qui\s+pourrait\s+vous\s+plaire|ma\s+liste|regarder|"
    r"qualcosa\s+che\s+potrebbe\s+piacerti|la\s+mia\s+lista|guarda\s+ora|"
    r"algo\s+que\s+voc[eê]\s+pode\s+gostar|minha\s+lista|assistir|"
    r"قد\s+يعجبك|قائمتي|شاهد\s+الآن|أحدث\s+الأعمال|عروض\s+ترويجية"
    r")",
    re.I,
)

BLOCKED_SENDERS_PATTERN = re.compile(
    r"(?:stream\.max\.com|surfshark\.com|samsung\.com|no-reply@google\.com|espn@mktg\.espnmail\.com|@(?:\w+\.)?espnmail\.com|@(?:\w+\.)?espn\.com)",
    re.I,
)

BLOCKED_PATTERNS = [
    # حظر العروض الترويجية والتوصيات
    PROMO_BLOCK_PATTERN,
    # حظر رسائل تعليق الحساب وتحديث الدفع
    re.compile(r"account\s+on\s+hold|update\s+required\s*[–-]\s*netflix\s+account|simplemember/accountpayment|accountpayment|payment[\s_-]?method|update\s+your\s+payment", re.I),
    re.compile(r"cuenta\s+suspendida|suspensi[oó]n\s+de\s+cuenta|actualizar\s+(?:tu\s+)?pago|compte\s+suspendu|mettre\s+[àa]\s+jour\s+votre\s+paiement", re.I),
    re.compile(r"konto\s+(?:gesperrt|zur[uü]ckgestellt|pausiert)|zahlungsinformationen\s+aktualisieren|account\s+sospeso|aggiorna\s+(?:il\s+)?pagamento|conta\s+suspensa|atualizar\s+pagamento", re.I),
    re.compile(r"تعليق\s+الحساب|الحساب\s+معل[قّ]|تحديث\s+طريقة\s+الدفع|تجديد\s+الدفع", re.I),
    # حظر رسائل إكمال التسجيل وروابط /val?nftoken=
    re.compile(r"netflix\.com/val\?[^\s]*nftoken=", re.I),
    re.compile(r"أوشكت\s+على\s+إكمال\s+عملية\s+التسجيل|اوشكت\s+على\s+إكمال\s+عملية\s+التسجيل|أوشكت\s+على\s+اكمال\s+عملية\s+التسجيل", re.I),
    re.compile(r"finish\s+signing\s+up|complete\s+your\s+sign[\s-]?up|almost\s+done\s+signing\s+up", re.I),
    re.compile(r"termina\s+de\s+registrarte|completa\s+tu\s+registro|termine\s+votre\s+inscription|finalisez\s+votre\s+inscription", re.I),
    # حظر إشعارات رمز PIN للملفات الشخصية
    re.compile(r"protection\s+par\s+code\s+PIN|code\s+PIN\s+du\s+profil|profil(?:e)?[\s-]?PIN|PIN[\s-]?(?:protection|lock|activ[ée]+|gesetzt|aktualisiert|enabled|disabled|changed)", re.I),
    re.compile(r"c[oó]digo\s+PIN\s+del\s+perfil|c[oó]digo\s+PIN\s+do\s+perfil|codice\s+PIN\s+del\s+profilo|رمز\s*PIN\s*(?:للملف|الملف)", re.I),
    # حظر تغيير البريد الإلكتروني
    EMAIL_CHANGE_BLOCK_PATTERN,
    # إشعارات جهاز جديد أو تأكيد المنزل
    re.compile(r"un\s+nouvel\s+appareil\s+utilise\s+votre\s+compte|a\s+new\s+device\s+is\s+using\s+your\s+account", re.I),
    re.compile(r"un\s+nuovo\s+dispositivo\s+(sta|stanno)\s+usando\s+il\s+tuo\s+account|nuovo\s+dispositivo", re.I),
    re.compile(r"un\s+nuevo\s+dispositivo\s+est[aá]\s+usando\s+tu\s+cuenta|un\s+dispositivo\s+nuevo\s+est[aá]\s+usando\s+tu\s+cuenta", re.I),
    re.compile(r"confirmation\s*:\s*votre\s+foyer\s+netflix\s+a\s+[ée]t[ée]\s+confirm[ée]|your\s+netflix\s+household\s+has\s+been\s+confirmed|تم\s*تأكيد\s*(المنزل|الأسرة|الاسرة)", re.I),
    re.compile(r"\breminder\s*:|\brappel\s*:|\brecordatorio\s*:|\bتذكير\s*:", re.I),
]

ALLOWED_PATTERNS = [
    re.compile(r"enter\s+this\s+code\s+to\s+sign(?:\s+in)?|sign[\s-]?in\s*(code|link)?|approve\s+sign[\s-]?in|requested\s+a\s+sign[\s-]?in|temporary\s*(code|access)|verification\s*code|login\s*code|one[\s-]?time\s*(code|passcode)", re.I),
    re.compile(r"household|primary[\s-]?location|update[\s-]?primary[\s-]?location|haushalt|reise-?code|haushaltsbest[äa]tigung|mit\s+diesem\s+code\s+verifizieren|auf\s+ihr\s+konto\s+zugreifen", re.I),
    re.compile(r"ingresa\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|introduce\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|escribe\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|c[oó]digo\s+de\s+inicio\s+de\s+sesi[oó]n|c[oó]digo\s+de\s+verificaci[oó]n|c[oó]digo\s+temporal|c[oó]digo\s+de\s+acceso", re.I),
    re.compile(r"digite\s+este\s+c[oó]digo\s+para\s+entrar|insira\s+este\s+c[oó]digo\s+para\s+entrar|saisissez\s+ce\s+code\s+pour\s+vous\s+connecter|code\s+de\s+connexion|code\s+de\s+v[ée]rification|code\s+[àa]\s+usage\s+unique", re.I),
    re.compile(r"gib\s+diesen\s+code\s+ein,\s*um\s+dich\s+anzumelden|anmeldecode|best[aä]tigungscode|einmalcode|inserisci\s+questo\s+codice\s+per\s+accedere|codice\s+di\s+accesso|codice\s+di\s+verifica|codice\s+monouso", re.I),
    re.compile(r"oturum\s+a[cç]mak\s+i[cç]in\s+bu\s+kodu\s+girin|oturum\s+a[cç]ma\s+kodu|do[gğ]rulama\s+kodu|wpisz\s+ten\s+kod,\s*aby\s+si[eę]\s+zalogowa[cć]|kod\s+logowania|kod\s+weryfikacyjny", re.I),
    re.compile(r"أدخل\s*هذا\s*الرمز\s*لتسجيل\s*الدخول|ادخل\s*هذا\s*الرمز\s*لتسجيل\s*الدخول|رمز\s*(الدخول|التحقق|مؤقت)|تسجيل\s*الدخول|المنزل|الأسرة|الاسرة", re.I),
    re.compile(r"введите\s+этот\s+код,\s+чтобы\s+войти|код\s*(входа|подтверждения)|ログインするにはこのコードを入力してください|로그인하려면\s*이\s*코드를\s*입력하세요|输入此代码即可登录|輸入此代碼即可登入", re.I),
]

HOUSEHOLD_PATTERN = re.compile(
    r"household|foyer|المنزل|الأسرة|الاسرة|primary[\s-]?location|hogar|resid[eê]ncia|haushalt|nucleo\s+domestico|reise-?code",
    re.I,
)

DISNEY_PATTERN = re.compile(r"disney\s*\+|disneyplus\.com|@disney\.com|@mail\.disneyplus\.com", re.I)

INVALID_CODE_YEARS = {"2023", "2024", "2025", "2026", "2027", "2028"}


def get_accounts() -> list[tuple[str, str, int, str, str]]:
    """يرجع قائمة بصيغة: (mode, host, port, user, password) حيث mode إما 'netflix' أو 'disney'."""
    accounts = []

    if EMAIL_USER and EMAIL_PASS and "your_email@" not in EMAIL_USER:
        accounts.append(("netflix", IMAP_HOST, IMAP_PORT, EMAIL_USER, EMAIL_PASS))

    if EXTRA_MAIL_ACCOUNTS.strip():
        for item in EXTRA_MAIL_ACCOUNTS.split(","):
            item = item.strip()
            if ":" in item:
                addr, pwd = item.split(":", 1)
                addr, pwd = addr.strip(), pwd.strip()
                if addr and pwd:
                    accounts.append(("netflix", EXTRA_IMAP_HOST, EXTRA_IMAP_PORT, addr, pwd))

    if DISNEY_EMAIL_USER and DISNEY_EMAIL_PASS:
        accounts.append(("disney", DISNEY_IMAP_HOST, DISNEY_IMAP_PORT, DISNEY_EMAIL_USER, DISNEY_EMAIL_PASS))

    return accounts


def load_state() -> dict:
    if not os.path.exists(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                sent_msgs = data.get("sent_messages", data)
                if isinstance(sent_msgs, dict):
                    return {
                        k: float(v) for k, v in sent_msgs.items()
                        if isinstance(v, (int, float))
                    }
    except Exception:
        pass
    return {}


def save_state(sent_msgs: dict) -> None:
    now = time.time()
    max_age = max(MESSAGE_TTL_SEC, 86400)
    cleaned = {
        k: ts for k, ts in sent_msgs.items()
        if isinstance(ts, (int, float)) and (now - ts) < max_age
    }
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"sent_messages": cleaned}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def build_message_keys(mode: str, user: str, msg, subject: str, account_email: str, code: str, link: str, raw_bytes: bytes) -> list[str]:
    keys = []
    message_id = (msg.get("Message-ID") or "").strip()
    if message_id:
        keys.append(f"{mode}:{user}:mid:{message_id}")

    content_sig = f"{mode}|{(account_email or '').strip().lower()}|{subject.strip()}|{code.strip()}|{link.strip()}|{hashlib.sha256(raw_bytes).hexdigest()[:16]}"
    sig_hash = hashlib.sha256(content_sig.encode("utf-8")).hexdigest()[:24]
    keys.append(f"{mode}:{user}:msg:{sig_hash}")
    return keys


def is_message_already_sent(keys: list[str], sent_msgs: dict) -> bool:
    if MESSAGE_TTL_SEC <= 0:
        return False
    now = time.time()
    for k in keys:
        ts = sent_msgs.get(k)
        if isinstance(ts, (int, float)) and (now - ts) < MESSAGE_TTL_SEC:
            return True
    return False


def mark_message_sent(keys: list[str], sent_msgs: dict) -> None:
    if MESSAGE_TTL_SEC <= 0:
        return
    now = time.time()
    for k in keys:
        sent_msgs[k] = now


def decode_mime_words(s: str) -> str:
    if not s:
        return ""
    parts = decode_header(s)
    out = []
    for content, enc in parts:
        if isinstance(content, bytes):
            try:
                out.append(content.decode(enc or "utf-8", errors="replace"))
            except LookupError:
                out.append(content.decode("utf-8", errors="replace"))
        else:
            out.append(str(content))
    return "".join(out)


def decode_part_payload(part) -> str:
    payload = part.get_payload(decode=True)
    if payload is None:
        raw = part.get_payload()
        if isinstance(raw, str):
            cte = str(part.get("Content-Transfer-Encoding") or "").lower()
            try:
                if "quoted-printable" in cte:
                    payload = quopri.decodestring(raw.encode("utf-8", errors="replace"))
                elif "base64" in cte:
                    payload = base64.b64decode(raw, validate=False)
                else:
                    payload = raw.encode("utf-8", errors="replace")
            except Exception:
                payload = raw.encode("utf-8", errors="replace")
        else:
            return ""

    charset = part.get_content_charset() or "utf-8"
    try:
        text = payload.decode(charset, errors="replace")
    except LookupError:
        text = payload.decode("utf-8", errors="replace")

    if "=" in text and re.search(r"=[0-9A-Fa-f]{2}", text):
        try:
            qp_decoded = quopri.decodestring(text.encode("utf-8", errors="replace")).decode(charset, errors="replace")
            if qp_decoded:
                text = qp_decoded
        except Exception:
            pass
    return text


def extract_bodies(msg) -> tuple[str, str]:
    plain_parts = []
    html_parts = []

    if msg.is_multipart():
        for part in msg.walk():
            ctype = (part.get_content_type() or "").lower()
            disp = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disp or ctype.startswith("image/"):
                continue
            text = decode_part_payload(part)
            if not text:
                continue

            if ctype == "text/plain":
                plain_parts.append(text)
            elif ctype == "text/html":
                html_parts.append(text)
    else:
        ctype = (msg.get_content_type() or "").lower()
        if not ctype.startswith("image/"):
            text = decode_part_payload(msg)
            if text:
                if ctype == "text/html":
                    html_parts.append(text)
                else:
                    plain_parts.append(text)

    return "\n".join(plain_parts), "\n".join(html_parts)


def normalize_digits(text: str) -> str:
    trans_map = str.maketrans(
        "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹０１２３４５６７８９",
        "012345678901234567890123456789",
    )
    return text.translate(trans_map)


def clean_html_for_code(html_body: str) -> str:
    if not html_body:
        return ""
    no_script_style = re.sub(r"<(?:style|script)[^>]*>.*?</(?:style|script)>", " ", html_body, flags=re.S | re.I)
    no_img = re.sub(r"<img\b[^>]*/?>", " ", no_script_style, flags=re.I)
    no_urls = re.sub(r"https?://\S+", " ", no_img)
    block_spaced = re.sub(r"</?(?:br|p|div|tr|td|th|table|span|font|b|strong|center|li|ul|ol)[^>]*>", " ", no_urls, flags=re.I)
    stripped = re.sub(r"<[^>]+>", " ", block_spaced)
    unescaped = html_lib.unescape(stripped)
    return re.sub(r"[\xa0\u200b\u200c\u200d]+", " ", unescaped)


def collect_email_number_tokens(text: str) -> set[str]:
    forbidden = set()
    for addr in re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text or ""):
        local_part = addr.split("@", 1)[0]
        for num_seq in re.findall(r"\d{2,}", normalize_digits(local_part)):
            forbidden.add(num_seq)
    return forbidden


def is_valid_code_candidate(cand: str, forbidden_nums: set[str]) -> bool:
    if not cand or not (4 <= len(cand) <= 8):
        return False
    if cand in INVALID_CODE_YEARS:
        return False
    if cand in forbidden_nums:
        return False
    for bad in forbidden_nums:
        if len(bad) >= 4 and cand == bad:
            return False
    return True


def find_spaced_code(text: str, forbidden_nums: set[str]) -> str:
    for m in re.finditer(r"(?:^|[^\d])(\d(?:[ \t\r\n\-–—|•·:]{1,12}\d){3,7})(?:[^\d]|$)", text):
        cand = re.sub(r"\D+", "", m.group(1))
        if is_valid_code_candidate(cand, forbidden_nums):
            return cand
    return ""


def extract_code(subject: str, body: str, html_body: str, forbidden_nums: set[str] | None = None) -> str:
    if forbidden_nums is None:
        forbidden_nums = set()

    no_urls_body = re.sub(r"[\xa0\u200b\u200c\u200d]+", " ", html_lib.unescape(re.sub(r"https?://\S+", " ", body or "")))
    stripped_html = clean_html_for_code(html_body or "")

    norm_subject = normalize_digits(subject or "")
    norm_body = normalize_digits(no_urls_body)
    norm_html = normalize_digits(stripped_html)

    for source in (norm_body, norm_html, norm_subject):
        spaced_code = find_spaced_code(source, forbidden_nums)
        if spaced_code:
            return spaced_code

    kw_pattern = (
        r"(?:code|c[oó]digo|kod|codice|senha|passwort|mot\s+de\s+passe|رمز|كود|باسورد|كلمة\s+المرور|"
        r"sign[\s-]?in|log[\s-]?in|verification|v[ée]rification|login|passcode|otp|one[\s-]?time|tempor[aá]rio|مؤقت|"
        r"inicio\s+de\s+sesi[oó]n|connexion|anmeldung|acceso|entrar|oturum|logowania|код|пароль|コード|코드|代码|密碼)"
        r"[^\d\n]{0,120}(\d(?:[ \t\r\n\-–—]*\d){3,7})"
    )
    for source in (norm_body, norm_html, norm_subject):
        for raw_cand in re.findall(kw_pattern, source, re.I):
            cand = re.sub(r"\D+", "", raw_cand)
            if is_valid_code_candidate(cand, forbidden_nums):
                return cand

    subj_match = re.search(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", norm_subject)
    if subj_match and is_valid_code_candidate(subj_match.group(1), forbidden_nums):
        return subj_match.group(1)

    for source in (norm_body, norm_html):
        for m in re.finditer(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", source):
            cand = m.group(1)
            if is_valid_code_candidate(cand, forbidden_nums):
                return cand

    return ""


def extract_account_email(headers_text: str, subject: str, body: str, html_body: str, my_email: str) -> str:
    scoped_text = f"{headers_text}\n{subject}\n{body}\n{html_body}"
    raw_emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", scoped_text)
    all_emails = [e for e in raw_emails if not IMAGE_EXTENSIONS_PATTERN.search(e)]
    my_lower = (my_email or "").lower()

    for cand in all_emails:
        c_low = cand.lower()
        if re.search(r"(hotmail|outlook|live|msn|kuku\.lu|instaddr|tapi\.re)", c_low) and c_low != my_lower:
            return cand

    for cand in all_emails:
        c_low = cand.lower()
        if c_low != my_lower and not re.search(r"(?:netflix|disneyplus|disney|espn|espnmail)\.com$", c_low):
            return cand

    return all_emails[0] if all_emails else "غير معروف"


def extract_netflix_link(full_content: str, is_household: bool) -> str:
    unescaped_content = html_lib.unescape(full_content or "")
    # التقاط الروابط حتى لو كانت داخل علامات اقتباس أو ترميز HTML
    raw_links = re.findall(r"https?://(?:[\w.-]+\.)?netflix\.com[^\s<>\")\]']*", unescaped_content, re.I)
    unique_links = []
    for link in raw_links:
        clean = re.sub(r"[.,;\"']+.*$", "", link)
        clean = re.sub(r"[.,;]+$", "", clean)
        if not clean or re.search(r"\[object|unsubscribe|help\.netflix|privacy|terms|cookie", clean, re.I):
            continue
        if clean not in unique_links:
            unique_links.append(clean)

    if not unique_links:
        return ""

    if is_household:
        for u in unique_links:
            if re.search(r"update-primary-location|household|primary-location|travel|verify", u, re.I) and not re.search(r"password|reset", u, re.I):
                return u
        for u in unique_links:
            if not re.search(r"password|reset", u, re.I):
                return u
    else:
        for u in unique_links:
            if re.search(r"accountaccess|verify|signin|sign-in|login|code|approve|household|update-primary-location", u, re.I):
                return u
        for u in unique_links:
            if not re.search(r"password|reset", u, re.I):
                return u

    return unique_links[0]


def detect_service(mode: str, full_content: str) -> str:
    if mode == "disney":
        if DISNEY_PATTERN.search(full_content) and not re.search(r"netflix\.com", full_content, re.I):
            return "disney"
        return ""
    if mode == "netflix":
        if re.search(r"netflix", full_content, re.I) and not DISNEY_PATTERN.search(full_content):
            return "netflix"
        return ""
    return ""


def is_allowed_message(service: str, subject: str, body: str, html_body: str, code: str, link: str) -> bool:
    if not service:
        return False

    cleaned_all = f"{subject}\n{body}\n{clean_html_for_code(html_body)}"
    if EMAIL_CHANGE_BLOCK_PATTERN.search(cleaned_all):
        return False

    if service == "disney":
        return bool(code)

    if PROMO_BLOCK_PATTERN.search(cleaned_all):
        return False

    if code:
        return True

    if link and re.search(r"accountaccess|verify|signin|sign-in|login|update-primary-location|household|primary-location|approve|code", link, re.I):
        return True

    if any(p.search(subject) or p.search(body) or p.search(cleaned_all) for p in ALLOWED_PATTERNS):
        return bool(code or link)

    return False


def send_telegram(chat_id: str, text: str) -> bool:
    if not chat_id or not BOT_TOKEN:
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return 200 <= resp.status < 300
    except Exception as e:
        print(f"فشل الإرسال إلى {chat_id}: {e}")
        return False


def process_account(mode: str, host: str, port: int, user: str, password: str, sent_msgs: dict) -> bool:
    mail = imaplib.IMAP4_SSL(host, port)
    changed = False
    try:
        mail.login(user, password)
        mail.select("INBOX")

        status, data = mail.search(None, "ALL")
        if status != "OK" or not data or not data[0]:
            return False

        msg_nums = data[0].split()[-40:]

        for num in msg_nums:
            status, msg_data = mail.fetch(num, "(RFC822)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue

            raw_bytes = msg_data[0][1]
            msg = email.message_from_bytes(raw_bytes)

            subject = decode_mime_words(msg.get("Subject") or "")
            from_addr = decode_mime_words(msg.get("From") or "")
            headers_blob = "\n".join([
                from_addr,
                decode_mime_words(msg.get("To") or ""),
                decode_mime_words(msg.get("Reply-To") or ""),
                decode_mime_words(msg.get("Delivered-To") or ""),
                decode_mime_words(msg.get("X-Forwarded-To") or ""),
                decode_mime_words(msg.get("X-Original-To") or ""),
            ])

            body, html_body = extract_bodies(msg)
            combined_text = f"{subject}\n{body}"

            full_check_blob = f"{from_addr}\n{headers_blob}\n{subject}\n{body}\n{html_body}"
            if BLOCKED_SENDERS_PATTERN.search(full_check_blob):
                continue

            if EMAIL_CHANGE_BLOCK_PATTERN.search(full_check_blob):
                continue

            if mode == "netflix" and any(p.search(full_check_blob) for p in BLOCKED_PATTERNS):
                continue

            full_content = f"{subject}\n{body}\n{html_body}"
            service = detect_service(mode, full_content)
            if not service:
                continue

            forbidden_nums = collect_email_number_tokens(f"{headers_blob}\n{subject}\n{body}\n{html_body}")
            is_household = bool(HOUSEHOLD_PATTERN.search(combined_text))
            code = extract_code(subject, body, html_body, forbidden_nums)
            link = "" if service == "disney" else extract_netflix_link(full_content, is_household)

            if not is_allowed_message(service, subject, body, html_body, code, link):
                continue

            account_email = extract_account_email(headers_blob, subject, body, html_body, user)

            msg_keys = build_message_keys(mode, user, msg, subject, account_email, code, link, raw_bytes)
            if is_message_already_sent(msg_keys, sent_msgs):
                continue

            title_header = "🏰 Disney+" if service == "disney" else "🎬 Netflix"
            if code and link and service == "netflix":
                text = (
                    f"{title_header}\n"
                    f"📧 الإيميل: {account_email}\n"
                    f"🔑 الكود: {code}\n"
                    f"🔗 الرابط:\n{link}"
                )
            elif code:
                text = (
                    f"{title_header}\n"
                    f"📧 الإيميل: {account_email}\n"
                    f"🔑 الكود: {code}"
                )
            else:
                text = (
                    f"{title_header}\n"
                    f"📧 الإيميل: {account_email}\n"
                    f"🔗 الرابط:\n{link}"
                )

            sent_group = send_telegram(GROUP_CHAT_ID, text)
            sent_private = False
            if service == "disney":
                if DISNEY_SEND_PRIVATE:
                    sent_private = send_telegram(PRIVATE_CHAT_ID, text)
            else:
                sent_private = send_telegram(PRIVATE_CHAT_ID, text)

            if sent_group or sent_private:
                mark_message_sent(msg_keys, sent_msgs)
                changed = True

        return changed
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def process_once(sent_msgs: dict) -> None:
    any_changed = False
    for mode, host, port, user, password in get_accounts():
        try:
            if process_account(mode, host, port, user, password, sent_msgs):
                any_changed = True
        except Exception as e:
            print(f"خطأ أثناء فحص الحساب {user}: {e}")
    if any_changed:
        save_state(sent_msgs)


def worker_loop():
    sent_msgs = load_state()
    print("بدأ تشغيل حلقة مراقبة أكواد Netflix و Disney+ بشكل مستمر 24/24...")
    while True:
        try:
            process_once(sent_msgs)
        except Exception as e:
            print(f"خطأ أثناء الفحص: {e}")
        time.sleep(CHECK_INTERVAL_SEC)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        return


def main():
    t = threading.Thread(target=worker_loop, daemon=True)
    t.start()

    port = int(os.getenv("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    print(f"خادم المراقبة يعمل على المنفذ {port}...")
    server.serve_forever()


if __name__ == "__main__":
    main()
