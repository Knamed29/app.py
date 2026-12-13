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


def log(msg: str) -> None:
    print(msg, flush=True)


BOT_TOKEN = os.getenv("BOT_TOKEN", "ضع_هنا_TOKEN_البوت").strip()
GROUP_CHAT_ID = os.getenv("GROUP_CHAT_ID", "-1005853368633").strip()
PRIVATE_CHAT_ID = os.getenv("PRIVATE_CHAT_ID", "877080296").strip()
DISNEY_SEND_PRIVATE = os.getenv("DISNEY_SEND_PRIVATE", "false").lower() in ("1", "true", "yes")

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

CHECK_INTERVAL_SEC = int(os.getenv("CHECK_INTERVAL_SEC", "12"))
DISNEY_CHECK_INTERVAL_SEC = int(os.getenv("DISNEY_CHECK_INTERVAL_SEC", "3"))
CODE_COOLDOWN_SEC = int(os.getenv("CODE_COOLDOWN_SEC", "0"))
MESSAGE_TTL_SEC = int(os.getenv("MESSAGE_TTL_SEC", "86400"))
STATE_FILE = "sent_messages.json"

STATE_LOCK = threading.Lock()
IMAGE_EXTENSIONS_PATTERN = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|svg|ico)$", re.I)

BLOCKED_SENDERS_PATTERN = re.compile(
    r"(?:stream\.max\.com|surfshark\.com|samsung\.com|no-reply@google\.com|espn@mktg\.espnmail\.com|@(?:\w+\.)?espnmail\.com|@(?:\w+\.)?espn\.com)",
    re.I,
)

EMAIL_CHANGE_BLOCK_PATTERN = re.compile(
    r"(?:"
    r"change\s+(?:your\s+)?email|email\s+(?:address\s+)?change|update\s+(?:your\s+)?email|new\s+email\s+address|"
    r"adresse\s+(?:e-?mail|email)|changer\s+(?:votre\s+)?(?:adresse\s+)?(?:e-?mail|email)|modifier\s+(?:votre\s+)?(?:adresse\s+)?(?:e-?mail|email)|"
    r"cambiar\s+(?:tu\s+)?(?:direcci[oó]n\s+de\s+)?(?:correo|email)|alterar\s+(?:seu\s+)?(?:e-?mail|email)|"
    r"modifica\s+(?:il\s+tuo\s+)?(?:indirizzo\s+)?email|e-?mail-adresse\s+[äa]ndern|"
    r"e-?posta\s+adresini\s+de[gğ]i[sş]tir|zmiana\s+adresu\s+e-?mail|e-?mailadres\s+wijzigen|[aä]ndra\s+e-?postadress|"
    r"endre\s+e-?postadresse|[aæ]ndr\s+e-?mailadresse|schimbarea\s+adresei\s+de\s+e-?mail|zm[eě]na\s+e-?mailov[eé]\s+adresy|"
    r"e-?mail-c[ií]m\s+m[oó]dos[ií]t[aá]sa|αλλαγή\s+διεύθυνσης\s+email|ubah\s+alamat\s+email|thay\s+[đd][oổ]i\s+[đd][iị]a\s+ch[iỉ]\s+email|"
    r"เปลี่ยนที่อยู่อีเมล|изменение\s+адреса\s+электронной\s+почты|зміна\s+адреси\s+електронної\s+пошти|"
    r"メールアドレスの変更|이메일\s*주소\s*변경|更改电子邮件|更改電子郵件|"
    r"تغيير\s*(?:عنوان\s*)?(?:البريد|الإيميل|الايميل)|تحديث\s*(?:عنوان\s*)?(?:البريد|الإيميل|الايميل)"
    r")",
    re.I,
)

NEW_LOGIN_DEVICE_BLOCK_PATTERN = re.compile(
    r"(?:"
    r"new\s+login\s+to\s+disney\+|noticed\s+a\s+new\s+login\s+to\s+disney\+|"
    r"a\s+new\s+device\s+is\s+using\s+your\s+account|new\s+device\s+signed\s+in|"
    r"using\s+a\s+new\s+device\s+to\s+sign\s+in|new\s+device\s+to\s+sign\s+in|"
    r"استخدام\s+جهاز\s+جديد\s+لتسجيل\s+الدخول|"
    r"URL_ACCOUNT_PASSWORD_CHANGE|"
    r"un\s+nouvel\s+appareil\s+utilise\s+votre\s+compte|"
    r"un\s+nuovo\s+dispositivo\s+(?:sta|stanno)\s+usando\s+il\s+tuo\s+account|nuovo\s+dispositivo|"
    r"un\s+nuevo\s+dispositivo\s+est[aá]\s+usando\s+tu\s+cuenta|un\s+dispositivo\s+nuevo\s+est[aá]\s+usando\s+tu\s+cuenta"
    r")",
    re.I,
)

BLOCKED_PATTERNS = [
    re.compile(r"netflix\.com/val\?[^\s]*nftoken=", re.I),
    re.compile(r"أوشكت\s+على\s+إكمال\s+عملية\s+التسجيل|اوشكت\s+على\s+إكمال\s+عملية\s+التسجيل|أوشكت\s+على\s+اكمال\s+عملية\s+التسجيل", re.I),
    re.compile(r"finish\s+signing\s+up|complete\s+your\s+sign[\s-]?up|almost\s+done\s+signing\s+up", re.I),
    re.compile(r"termina\s+de\s+registrarte|completa\s+tu\s+registro|termine\s+votre\s+inscription|finalisez\s+votre\s+inscription", re.I),
    re.compile(r"schlie[sß]e\s+deine\s+registrierung\s+ab|completa\s+la\s+registrazione|conclua\s+seu\s+cadastro|kayd[iı]n[iı]z[iı]\s+tamamlay[iı]n", re.I),
    re.compile(r"voltooi\s+je\s+registratie|slutf[oö]r\s+din\s+registrering|fullf[oø]r\s+registreringen|fuldf[oø]r\s+din\s+registrering", re.I),
    re.compile(r"finalizeaz[aă]\s+înregistrarea|dokon[cč]te\s+registraci|fejez[eé]je\s+be\s+a\s+regisztr[aá]ci[oó]t|ολοκληρώστε\s+την\s+εγγραφή", re.I),
    re.compile(r"selesaikan\s+pendaftaran|hoàn\s+t[aấ]t\s+[đd][aă]ng\s+k[yý]|เสร็จสิ้นการสมัคร|завершите\s+регистрацию|завершіть\s+реєстрацію", re.I),
    re.compile(r"登録を完了|가입\s*완료|完成注册|完成註冊", re.I),
    re.compile(r"protection\s+par\s+code\s+PIN|code\s+PIN\s+du\s+profil|profil(?:e)?[\s-]?PIN|PIN[\s-]?(?:protection|lock|activ[ée]+|gesetzt|aktualisiert|enabled|disabled|changed)", re.I),
    re.compile(r"c[oó]digo\s+PIN\s+del\s+perfil|c[oó]digo\s+PIN\s+do\s+perfil|codice\s+PIN\s+del\s+profilo|رمز\s*PIN\s*(?:للملف|الملف)", re.I),
    re.compile(r"profiel[\s-]?PIN|profil[\s-]?PIN[\s-]?(?:aktiverad|aktivert|aktiveret|beskyttelse|skydd)", re.I),
    re.compile(r"cod\s+PIN\s+(?:pentru\s+)?profil|PIN[\s-]?kod\s+(?:pro\s+profil|a\s+profilhoz)|κωδικός\s+PIN\s+προφίλ", re.I),
    re.compile(r"PIN\s+profil|m[aã]\s+PIN\s+h[oồ]\s+s[oơ]|รหัส\s*PIN\s*โปรไฟล์|PIN[\s-]?код\s+профиля|ПІН-код\s+профілю", re.I),
    re.compile(r"プロフィール\s*PIN|프로필\s*PIN|个人资料\s*PIN|個人資料\s*PIN", re.I),
    EMAIL_CHANGE_BLOCK_PATTERN,
    NEW_LOGIN_DEVICE_BLOCK_PATTERN,
    re.compile(r"un\s+nouvel\s+appareil\s+utilise\s+votre\s+compte|a\s+new\s+device\s+is\s+using\s+your\s+account", re.I),
    re.compile(r"un\s+nuovo\s+dispositivo\s+(?:sta|stanno)\s+usando\s+il\s+tuo\s+account|nuovo\s+dispositivo", re.I),
    re.compile(r"un\s+nuevo\s+dispositivo\s+est[aá]\s+usando\s+tu\s+cuenta", re.I),
    re.compile(r"\breminder\s*:|\brappel\s*:|\brecordatorio\s*:|\blembrete\s*:|\berinnerung\s*:|\bpromemoria\s*:|\bprzypomnienie\s*:|\bتذكير\s*:", re.I),
]

ALLOWED_PATTERNS = [
    re.compile(r"enter\s+this\s+code\s+to\s+sign(?:\s+in)?|sign[\s-]?in\s*(code|link)?|approve\s+sign[\s-]?in|requested\s+a\s+sign[\s-]?in|temporary\s*(code|access)|verification\s*code|login\s*code|one[\s-]?time\s*(code|passcode)", re.I),
    re.compile(r"household|primary[\s-]?location|update[\s-]?primary[\s-]?location|confirmed", re.I),
    re.compile(r"ingresa\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|introduce\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|c[oó]digo\s+de\s+inicio\s+de\s+sesi[oó]n|c[oó]digo\s+temporal|c[oó]digo\s+de\s+acceso", re.I),
    re.compile(r"confirma\s+el\s+cambio|cambio\s+de\s+cuenta|cambio\s+en\s+la\s+informaci[oó]n|este\s+c[oó]digo|confirmado", re.I),
    re.compile(r"hogar\s+con\s+netflix|actualizar\s+(la\s+)?ubicaci[oó]n\s+principal", re.I),
    re.compile(r"digite\s+este\s+c[oó]digo\s+para\s+entrar|insira\s+este\s+c[oó]digo\s+para\s+entrar|c[oó]digo\s+de\s+acesso|c[oó]digo\s+tempor[aá]rio|resid[eê]ncia\s+netflix|atualizar\s+resid[eê]ncia\s+principal", re.I),
    re.compile(r"saisissez\s+ce\s+code\s+pour\s+vous\s+connecter|entrez\s+ce\s+code\s+pour\s+vous\s+connecter|code\s+de\s+connexion|code\s+temporaire|foyer|mettre\s+[àa]\s+jour\s+votre\s+foyer|approuver\s+la\s+connexion|confirm[ée]", re.I),
    re.compile(r"gib\s+diesen\s+code\s+ein,\s*um\s+dich\s+anzumelden|geben\s+sie\s+diesen\s+code\s+ein,\s*um\s+sich\s+anzumelden|anmeldecode|tempor[aä]rer\s+code|haushalt|prim[aä]ren\s+standort\s+aktualisieren|anmeldung\s+best[aä]tigen|best[aä]tigt", re.I),
    re.compile(r"inserisci\s+questo\s+codice\s+per\s+accedere|codice\s+di\s+accesso|codice\s+temporaneo|nucleo\s+domestico|aggiorna\s+la\s+posizione\s+principale|approva\s+l'accesso|confermato", re.I),
    re.compile(r"oturum\s+a[cç]mak\s+i[cç]in\s+bu\s+kodu\s+girin|oturum\s+a[cç]ma\s+kodu|ge[cç]ici\s+kod|hane|birincil\s+konumu\s+g[uü]ncelle|onayland[iı]", re.I),
    re.compile(r"wpisz\s+ten\s+kod,\s*aby\s+si[eę]\s+zalogowa[cć]|wprowad[zź]\s+ten\s+kod|aby\s+si[eę]\s+zalogowa[cć]|kod\s+logowania|kod\s+tymczasowy|gospodarstwo\s+domowe|potwierdzone", re.I),
    re.compile(r"voer\s+deze\s+code\s+in\s+om\s+in\s+te\s+loggen|ange\s+den\s+h[aä]r\s+koden\s+f[oö]r\s+att\s+logga\s+in|angi\s+denne\s+koden\s+for\s+[aå]\s+logge\s+inn|indtast\s+denne\s+kode\s+for\s+at\s+logge\s+ind|inlogcode|tijdelijke\s+code|huishouden|inloggingskode|midlertidig\s+kode|husstand|hush[aå]ll|bevestigd|bekr[aä]ftats|bekreftet|bekr[aæ]ftet", re.I),
    re.compile(r"introdu\s+acest\s+cod\s+pentru\s+a\s+te\s+conecta|zadejte\s+tento\s+k[oó]d\s+pro\s+p[rř]ihl[aá][sš]en[ií]|[ií]rja\s+be\s+ezt\s+a\s+k[oó]dot\s+a\s+bejelentkez[eé]shez|εισάγετε\s+αυτόν\s+τον\s+κωδικό\s+για\s+να\s+συνδεθείτε|cod\s+de\s+conectare|cod\s+temporar|locuin[tț][aă]|p[rř]ihlašovac[ií]\s+k[oó]d|do[cč]asn[yý]\s+k[oó]d|dom[aá]cnost|confirmat[aă]|potvrzena|meger[oő]s[ií]tve|επιβεβαιώθηκε", re.I),
    re.compile(r"bejelentkez[eé]si\s+k[oó]d|ideiglenes\s+k[oó]d|h[aá]ztart[aá]s|κωδικός\s+σύνδεσης|προσωρινός\s+κωδικός|νοικοκυριό", re.I),
    re.compile(r"masukkan\s+kode\s+ini\s+untuk\s+masuk|nh[aậ]p\s+m[aã]\s+n[àa]y\s+[đd][ểe]\s+[đd][aă]ng\s+nh[aậ]p|ป้อนรหัสนี้เพื่อเข้าสู่ระบบ|kode\s+(masuk|sementara|verifikasi)|rumah\s+tangga|m[aã]\s+[đd][aă]ng\s+nh[aậ]p|m[aã]\s+t[aạ]m\s+th[oờ]i|รหัสเข้าสู่ระบบ|รหัสชั่วคราว|ครัวเรือน|dikonfirmasi|x[aá]c\s+nh[aậ]n|ยืนยันแล้ว", re.I),
    re.compile(r"أدخل\s*هذا\s*الرمز\s*لتسجيل\s*الدخول|ادخل\s*هذا\s*الرمز\s*لتسجيل\s*الدخول|رمز\s*(الدخول|التحقق|مؤقت)|تسجيل\s*الدخول|المنزل|الأسرة|الاسرة|الموافقة\s*على\s*تسجيل\s*الدخول|تأكيد|تاكيد", re.I),
    re.compile(r"введите\s+этот\s+код,\s+чтобы\s+войти|введіть\s+цей\s+код,\s+щоб\s+увійти|код\s*(входа|подтверждения|доступа)|домохозяйство|код\s+входу|тимчасовий\s+код|домогосподарство|подтверждено|підтверджено", re.I),
    re.compile(r"ログインするにはこのコードを入力してください|로그인하려면\s*이\s*코드를\s*입력하세요|输入此代码即可登录|輸入此代碼即可登入|ログインコード|一時コード|世帯|로그인\s*코드|임시\s*코드|가구|登录代码|臨時代碼|临时代码|同住家庭|確認されました|완료되었습니다|已确认|已確認", re.I),
]

HOUSEHOLD_PATTERN = re.compile(
    r"household|foyer|المنزل|الأسرة|الاسرة|primary[\s-]?location|gospodarstwo\s+domowe|haushalt|nucleo\s+domestico|hogar|resid[eê]ncia|hane|домохозяйство|世帯|가구|同住家庭",
    re.I,
)

DISNEY_PATTERN = re.compile(r"disney\s*\+|disneyplus\.com|@disney\.com|@mail\.disneyplus\.com|@mail2\.disneyplus\.com", re.I)

INVALID_CODE_YEARS = {"2023", "2024", "2025", "2026", "2027", "2028"}

HEADER_FIELDS = "SUBJECT FROM TO REPLY-TO DELIVERED-TO X-FORWARDED-TO X-ORIGINAL-TO MESSAGE-ID"


def get_netflix_accounts() -> list[tuple[str, int, str, str]]:
    accounts = []

    if EMAIL_USER and EMAIL_PASS and "your_email@" not in EMAIL_USER:
        accounts.append((IMAP_HOST, IMAP_PORT, EMAIL_USER, EMAIL_PASS))

    if EXTRA_MAIL_ACCOUNTS.strip():
        for item in EXTRA_MAIL_ACCOUNTS.split(","):
            item = item.strip()
            if ":" in item:
                addr, pwd = item.split(":", 1)
                addr, pwd = addr.strip(), pwd.strip()
                if addr and pwd:
                    accounts.append((EXTRA_IMAP_HOST, EXTRA_IMAP_PORT, addr, pwd))

    return accounts


def load_state() -> tuple[set, dict, dict]:
    if not os.path.exists(STATE_FILE):
        return set(), {}, {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return set(data), {}, {}
            if isinstance(data, dict):
                sent_ids = set(data.get("sent_ids", []))
                recent_codes = data.get("recent_codes", {})
                if not isinstance(recent_codes, dict):
                    recent_codes = {}
                sent_messages = data.get("sent_messages", {})
                if not isinstance(sent_messages, dict):
                    sent_messages = {}
                cleaned_messages = {
                    k: float(ts) for k, ts in sent_messages.items()
                    if isinstance(ts, (int, float))
                }
                return sent_ids, recent_codes, cleaned_messages
    except Exception:
        pass
    return set(), {}, {}


def save_state(sent_ids: set, recent_codes: dict, sent_messages: dict) -> None:
    now = time.time()
    cleaned_codes = {
        k: ts for k, ts in recent_codes.items()
        if isinstance(ts, (int, float)) and (now - ts) < max(CODE_COOLDOWN_SEC * 2, 120)
    }
    max_age = max(MESSAGE_TTL_SEC, 86400)
    cleaned_messages = {
        k: ts for k, ts in sent_messages.items()
        if isinstance(ts, (int, float)) and (now - ts) < max_age
    }
    payload = {
        "sent_ids": list(sent_ids)[-2000:],
        "recent_codes": cleaned_codes,
        "sent_messages": cleaned_messages,
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def build_disney_message_keys(user: str, msg, subject: str, account_email: str, code: str, raw_bytes: bytes) -> list[str]:
    keys = []
    message_id = (msg.get("Message-ID") or "").strip()
    if message_id:
        keys.append(f"disney:{user}:mid:{message_id}")

    content_sig = f"disney|{(account_email or '').strip().lower()}|{subject.strip()}|{code.strip()}|{hashlib.sha256(raw_bytes).hexdigest()[:16]}"
    sig_hash = hashlib.sha256(content_sig.encode("utf-8")).hexdigest()[:24]
    keys.append(f"disney:{user}:msg:{sig_hash}")
    return keys


def is_disney_message_already_sent(keys: list[str], sent_messages: dict) -> bool:
    if MESSAGE_TTL_SEC <= 0:
        return False
    now = time.time()
    for k in keys:
        ts = sent_messages.get(k)
        if isinstance(ts, (int, float)) and (now - ts) < MESSAGE_TTL_SEC:
            return True
    return False


def mark_disney_message_sent(keys: list[str], sent_messages: dict) -> None:
    if MESSAGE_TTL_SEC <= 0:
        return
    now = time.time()
    for k in keys:
        sent_messages[k] = now


def is_duplicate_code(account_email: str, code: str, recent_codes: dict) -> bool:
    if CODE_COOLDOWN_SEC <= 0 or not code or not account_email or account_email == "غير معروف":
        return False
    key = f"{account_email.lower()}:{code}"
    last_ts = recent_codes.get(key)
    if isinstance(last_ts, (int, float)) and (time.time() - last_ts) < CODE_COOLDOWN_SEC:
        return True
    return False


def record_code(account_email: str, code: str, recent_codes: dict) -> None:
    if CODE_COOLDOWN_SEC <= 0 or not code or not account_email or account_email == "غير معروف":
        return
    key = f"{account_email.lower()}:{code}"
    recent_codes[key] = time.time()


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
    was_decoded_by_email = True
    payload = part.get_payload(decode=True)
    if payload is None:
        was_decoded_by_email = False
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

    if not was_decoded_by_email and "=" in text and re.search(r"=[0-9A-Fa-f]{2}", text):
        try:
            qp_decoded = quopri.decodestring(text.encode("utf-8", errors="replace")).decode(charset, errors="replace")
            if qp_decoded:
                text = qp_decoded
        except Exception:
            pass
    return text


def extract_bodies(msg, include_html: bool = True) -> tuple[str, str]:
    plain_parts = []
    html_parts = []

    if msg.is_multipart():
        for part in msg.walk():
            ctype = (part.get_content_type() or "").lower()
            disp = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disp or ctype.startswith("image/"):
                continue
            if not include_html and ctype == "text/html":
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
        if not ctype.startswith("image/") and (include_html or ctype != "text/html"):
            text = decode_part_payload(msg)
            if text:
                if ctype == "text/html":
                    html_parts.append(text)
                else:
                    plain_parts.append(text)

    return "\n".join(plain_parts), "\n".join(html_parts)


def extract_headers_blob(msg) -> tuple[str, str, str]:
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
    return subject, from_addr, headers_blob


def peek_header_message(mail, num: bytes):
    status, hdr_data = mail.fetch(num, f"(BODY.PEEK[HEADER.FIELDS ({HEADER_FIELDS})])")
    if status != "OK" or not hdr_data:
        return None
    raw_hdr = b""
    for item in hdr_data:
        if isinstance(item, tuple) and len(item) >= 2 and isinstance(item[1], bytes):
            raw_hdr = item[1]
            break
    if not raw_hdr:
        return None
    return email.message_from_bytes(raw_hdr)


def fetch_full_message(mail, num: bytes) -> tuple[bytes | None, object | None]:
    status, msg_data = mail.fetch(num, "(RFC822)")
    if status != "OK" or not msg_data:
        return None, None
    raw_bytes = b""
    for item in msg_data:
        if isinstance(item, tuple) and len(item) >= 2 and isinstance(item[1], bytes):
            raw_bytes = item[1]
            break
    if not raw_bytes:
        return None, None
    return raw_bytes, email.message_from_bytes(raw_bytes)


def normalize_digits(text: str) -> str:
    ar_map = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
    return text.translate(ar_map)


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


def find_spaced_code(text: str, forbidden_nums: set[str] | None = None) -> str:
    forbidden = forbidden_nums or set()
    for m in re.finditer(r"(?:^|[^\d])(\d(?:[ \t\r\n\-–—|•·:]{1,20}\d){3,7})(?:[^\d]|$)", text):
        cand = re.sub(r"\D+", "", m.group(1))
        if 4 <= len(cand) <= 8 and cand not in INVALID_CODE_YEARS and cand not in forbidden:
            return cand
    return ""


def extract_code(subject: str, body: str, html_body: str, forbidden_nums: set[str] | None = None) -> str:
    forbidden = forbidden_nums or set()
    no_urls_body = re.sub(r"[\xa0\u200b\u200c\u200d]+", " ", html_lib.unescape(re.sub(r"https?://\S+", " ", body or "")))
    stripped_html = clean_html_for_code(html_body or "")

    norm_subject = normalize_digits(subject or "")
    norm_body = normalize_digits(no_urls_body)
    norm_html = normalize_digits(stripped_html)

    for source in (norm_body, norm_html, norm_subject):
        spaced_code = find_spaced_code(source, forbidden)
        if spaced_code:
            return spaced_code

    kw_pattern = (
        r"(?:code|c[oó]digo|kod|codice|رمز|sign[\s-]?in|verification|login|tempor[aá]rio|مؤقت)"
        r"[^\d\n]{0,120}(\d(?:[ \t\r\n\-–—]*\d){3,7})"
    )
    for source in (norm_body, norm_html, norm_subject):
        for raw_cand in re.findall(kw_pattern, source, re.I):
            cand = re.sub(r"\D+", "", raw_cand)
            if 4 <= len(cand) <= 8 and cand not in INVALID_CODE_YEARS and cand not in forbidden:
                return cand

    after_phrase = re.search(
        r"(?:enter\s+this\s+code\s+to\s+sign(?:\s+in)?|sign[\s-]?in\s*code|c[oó]digo\s+de\s+inicio\s+de\s+sesi[oó]n)[^\d]{0,140}(\d{4,8})\b",
        f"{norm_body} {norm_html}",
        re.I,
    )
    if after_phrase and after_phrase.group(1) not in INVALID_CODE_YEARS and after_phrase.group(1) not in forbidden:
        return after_phrase.group(1)

    subj_match = re.search(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", norm_subject)
    if subj_match and subj_match.group(1) not in INVALID_CODE_YEARS and subj_match.group(1) not in forbidden:
        return subj_match.group(1)

    return ""


def extract_disney_code(subject: str, body: str, html_body: str, forbidden_nums: set[str]) -> str:
    code = extract_code(subject, body, html_body, forbidden_nums)
    if code:
        return code

    no_urls_body = re.sub(r"[\xa0\u200b\u200c\u200d]+", " ", html_lib.unescape(re.sub(r"https?://\S+", " ", body or "")))
    for m in re.finditer(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", normalize_digits(no_urls_body)):
        cand = m.group(1)
        if cand not in INVALID_CODE_YEARS and cand not in forbidden_nums:
            return cand

    if html_body:
        stripped_html = clean_html_for_code(html_body)
        for m in re.finditer(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", normalize_digits(stripped_html)):
            cand = m.group(1)
            if cand not in INVALID_CODE_YEARS and cand not in forbidden_nums:
                return cand
    return ""


def extract_account_email(headers_text: str, subject: str, body: str, html_body: str, my_email: str) -> str:
    raw_emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", f"{headers_text}\n{subject}\n{body}\n{html_body}")
    all_emails = [e for e in raw_emails if not IMAGE_EXTENSIONS_PATTERN.search(e)]
    my_lower = my_email.lower()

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
    unescaped_content = unescaped_content.replace("\ufffd", "")
    raw_links = re.findall(
        r"https?://(?:[\w-]+\.)?netflix\.com/[^\s<>\")\]'\ufffd]+",
        unescaped_content,
        re.I,
    )
    unique_links = []
    for link in raw_links:
        clean = re.sub(r"[.,;]+$", "", link).strip()
        clean = re.sub(r"^https?://", "https://", clean, flags=re.I)
        clean = re.sub(r"&g(?=[^=&\s]+)", "&g=", clean, flags=re.I)
        if not clean or re.search(r"\[object", clean, re.I):
            continue
        if clean not in unique_links:
            unique_links.append(clean)

    if not unique_links:
        return ""

    if is_household:
        for u in unique_links:
            if re.search(r"update-primary-location|household|primary-location", u, re.I) and not re.search(r"password|reset", u, re.I):
                return u
        for u in unique_links:
            if not re.search(r"password|reset", u, re.I):
                return u
    else:
        for u in unique_links:
            if re.search(r"verify|signin|sign-in|login|code|approve|accountaccess", u, re.I) and not re.search(r"URL_ACCOUNT_PASSWORD_CHANGE", u, re.I):
                return u

    return unique_links[0]


def is_allowed_message(subject: str, body: str, full_content: str, code: str, link: str) -> bool:
    if NEW_LOGIN_DEVICE_BLOCK_PATTERN.search(full_content):
        return False
    if any(p.search(subject) or p.search(body) for p in ALLOWED_PATTERNS):
        return True
    if re.search(r"netflix", full_content, re.I):
        if code:
            return True
        if link and re.search(r"accountaccess|verify|signin|sign-in|login|update-primary-location|household|approve", link, re.I):
            return True
    return False


def send_telegram(chat_id: str, text: str, max_retries: int = 3) -> bool:
    if not chat_id or not BOT_TOKEN:
        return False
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True
    }).encode("utf-8")

    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    return True
        except Exception as e:
            if attempt < max_retries:
                time.sleep(1.0 * attempt)
                continue
            log(f"فشل الإرسال إلى {chat_id}: {e}")
            return False
    return False


def process_disney_account(host: str, port: int, user: str, password: str, sent_ids: set, recent_codes: dict, sent_messages: dict) -> bool:
    mail = imaplib.IMAP4_SSL(host, port, timeout=12)
    changed = False
    try:
        mail.login(user, password)
        mail.select("INBOX")

        # UNSEEN strictly restricts the search to unread messages in INBOX
        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return False

        msg_nums = data[0].split()[-1:]

        for num in msg_nums:
            hdr_msg = peek_header_message(mail, num)
            if hdr_msg is not None:
                hdr_mid = (hdr_msg.get("Message-ID") or "").strip()
                if hdr_mid:
                    with STATE_LOCK:
                        if is_disney_message_already_sent([f"disney:{user}:mid:{hdr_mid}"], sent_messages):
                            continue

                subject, from_addr, headers_blob = extract_headers_blob(hdr_msg)
                hdr_check = f"{from_addr}\n{headers_blob}\n{subject}"
                if BLOCKED_SENDERS_PATTERN.search(hdr_check):
                    continue
                if EMAIL_CHANGE_BLOCK_PATTERN.search(subject) or NEW_LOGIN_DEVICE_BLOCK_PATTERN.search(subject):
                    continue
                if re.search(r"netflix\.com", hdr_check, re.I):
                    continue

            raw_bytes, msg = fetch_full_message(mail, num)
            if not raw_bytes or msg is None:
                continue

            subject, from_addr, headers_blob = extract_headers_blob(msg)
            if BLOCKED_SENDERS_PATTERN.search(f"{from_addr}\n{headers_blob}\n{subject}"):
                continue

            if EMAIL_CHANGE_BLOCK_PATTERN.search(subject) or NEW_LOGIN_DEVICE_BLOCK_PATTERN.search(subject):
                continue

            body, html_body = extract_bodies(msg, include_html=True)
            full_check_blob = f"{from_addr}\n{headers_blob}\n{subject}\n{body}\n{html_body}"

            if BLOCKED_SENDERS_PATTERN.search(full_check_blob):
                continue

            if EMAIL_CHANGE_BLOCK_PATTERN.search(full_check_blob) or NEW_LOGIN_DEVICE_BLOCK_PATTERN.search(full_check_blob):
                continue

            full_content = f"{subject}\n{body}\n{html_body}"
            if not DISNEY_PATTERN.search(full_content) or re.search(r"netflix\.com", full_content, re.I):
                continue

            forbidden_nums = collect_email_number_tokens(f"{headers_blob}\n{subject}\n{body}")
            code = extract_disney_code(subject, body, "", forbidden_nums)
            if not code:
                forbidden_nums = collect_email_number_tokens(f"{headers_blob}\n{subject}\n{body}\n{html_body}")
                code = extract_disney_code(subject, body, html_body, forbidden_nums)

            account_email = extract_account_email(headers_blob, subject, body, html_body, user)

            if not code:
                log(f"[DISNEY] رسالة غير مقروءة مطابقة بدون كود | from={from_addr} | subj={subject} | email={account_email}")
                continue

            with STATE_LOCK:
                msg_keys = build_disney_message_keys(user, msg, subject, account_email, code, raw_bytes)
                if is_disney_message_already_sent(msg_keys, sent_messages):
                    continue

            text = (
                f"🏰 Disney+\n"
                f"📧 الإيميل: {account_email}\n"
                f"🔑 الكود: {code}"
            )

            sent_group = send_telegram(GROUP_CHAT_ID, text)
            sent_private = send_telegram(PRIVATE_CHAT_ID, text) if DISNEY_SEND_PRIVATE else False

            if sent_group or sent_private:
                with STATE_LOCK:
                    mark_disney_message_sent(msg_keys, sent_messages)
                    save_state(sent_ids, recent_codes, sent_messages)
                log(f"[DISNEY] تم إرسال الكود {code} لحساب {account_email}")
                changed = True

        return changed
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def process_netflix_account(host: str, port: int, user: str, password: str, sent_ids: set, recent_codes: dict) -> bool:
    mail = imaplib.IMAP4_SSL(host, port, timeout=15)
    changed = False
    try:
        mail.login(user, password)
        mail.select("INBOX")

        # UNSEEN strictly restricts the search to unread messages in INBOX
        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return False

        msg_nums = data[0].split()[-20:]

        for num in msg_nums:
            hdr_msg = peek_header_message(mail, num)
            if hdr_msg is not None:
                raw_hdr_uid = (hdr_msg.get("Message-ID") or "").strip() or num.decode("utf-8", errors="ignore")
                hdr_uid = f"{user}:{raw_hdr_uid}"
                with STATE_LOCK:
                    if hdr_uid in sent_ids or raw_hdr_uid in sent_ids:
                        continue

                subject, from_addr, headers_blob = extract_headers_blob(hdr_msg)
                hdr_blob = f"{from_addr}\n{headers_blob}\n{subject}"
                if BLOCKED_SENDERS_PATTERN.search(hdr_blob) or any(p.search(hdr_blob) for p in BLOCKED_PATTERNS):
                    with STATE_LOCK:
                        sent_ids.add(hdr_uid)
                    changed = True
                    continue

            raw_bytes, msg = fetch_full_message(mail, num)
            if not raw_bytes or msg is None:
                continue

            raw_uid = (msg.get("Message-ID") or "").strip() or num.decode("utf-8", errors="ignore")
            msg_uid = f"{user}:{raw_uid}"
            with STATE_LOCK:
                if msg_uid in sent_ids or raw_uid in sent_ids:
                    continue

            subject, from_addr, headers_blob = extract_headers_blob(msg)
            body, html_body = extract_bodies(msg, include_html=True)
            combined_text = f"{subject}\n{body}"

            full_check_blob = f"{from_addr}\n{headers_blob}\n{subject}\n{body}\n{html_body}"
            if BLOCKED_SENDERS_PATTERN.search(full_check_blob):
                with STATE_LOCK:
                    sent_ids.add(msg_uid)
                changed = True
                continue

            if any(p.search(full_check_blob) for p in BLOCKED_PATTERNS):
                with STATE_LOCK:
                    sent_ids.add(msg_uid)
                changed = True
                continue

            full_content = f"{subject}\n{body}\n{html_body}"
            is_household = bool(HOUSEHOLD_PATTERN.search(combined_text))
            code = extract_code(subject, body, html_body)
            link = extract_netflix_link(full_content, is_household)

            if not is_allowed_message(subject, body, full_content, code, link):
                continue

            account_email = extract_account_email(headers_blob, subject, body, html_body, user)

            with STATE_LOCK:
                if is_duplicate_code(account_email, code, recent_codes):
                    sent_ids.add(msg_uid)
                    changed = True
                    continue

            code_line = f"\n🔑 الكود: {code}" if code else ""
            link_line = f"\n🔗 الرابط:\n{link}" if link else ""

            text = (
                f"🎬 Netflix\n"
                f"📧 الإيميل: {account_email}\n"
                f"📌 {subject}"
                f"{code_line}"
                f"{link_line}"
            )

            sent_group = send_telegram(GROUP_CHAT_ID, text)
            sent_private = send_telegram(PRIVATE_CHAT_ID, text)

            if sent_group or sent_private:
                with STATE_LOCK:
                    sent_ids.add(msg_uid)
                    record_code(account_email, code, recent_codes)
                changed = True

        return changed
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def netflix_worker_loop(sent_ids: set, recent_codes: dict, sent_messages: dict) -> None:
    log("بدأ تشغيل حلقة مراقبة أكواد Netflix (الرسائل غير المقروءة فقط)...")
    while True:
        try:
            any_changed = False
            for host, port, user, password in get_netflix_accounts():
                try:
                    if process_netflix_account(host, port, user, password, sent_ids, recent_codes):
                        any_changed = True
                except Exception as e:
                    log(f"خطأ أثناء فحص حساب Netflix {user}: {e}")
            if any_changed:
                with STATE_LOCK:
                    save_state(sent_ids, recent_codes, sent_messages)
        except Exception as e:
            log(f"خطأ أثناء فحص Netflix: {e}")
        time.sleep(CHECK_INTERVAL_SEC)


def disney_worker_loop(sent_ids: set, recent_codes: dict, sent_messages: dict) -> None:
    if not (DISNEY_EMAIL_USER and DISNEY_EMAIL_PASS):
        log("[DISNEY] لم يتم ضبط DISNEY_EMAIL_USER أو DISNEY_EMAIL_PASS.")
        return

    log(f"[DISNEY] بدأ تشغيل حلقة مراقبة Disney+ السريعة (الرسائل غير المقروءة فقط) لحساب {DISNEY_EMAIL_USER} كل {DISNEY_CHECK_INTERVAL_SEC} ثوانٍ...")
    while True:
        try:
            process_disney_account(
                DISNEY_IMAP_HOST,
                DISNEY_IMAP_PORT,
                DISNEY_EMAIL_USER,
                DISNEY_EMAIL_PASS,
                sent_ids,
                recent_codes,
                sent_messages,
            )
        except Exception as e:
            log(f"خطأ أثناء فحص حساب Disney+ {DISNEY_EMAIL_USER}: {e}")
        time.sleep(DISNEY_CHECK_INTERVAL_SEC)


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        return


def main():
    sent_ids, recent_codes, sent_messages = load_state()

    t_netflix = threading.Thread(
        target=netflix_worker_loop,
        args=(sent_ids, recent_codes, sent_messages),
        daemon=True,
    )
    t_netflix.start()

    t_disney = threading.Thread(
        target=disney_worker_loop,
        args=(sent_ids, recent_codes, sent_messages),
        daemon=True,
    )
    t_disney.start()

    port = int(os.getenv("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    log(f"خادم المراقبة يعمل على المنفذ {port}...")
    server.serve_forever()


if __name__ == "__main__":
    main()
