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

CHECK_INTERVAL_SEC = int(os.getenv("CHECK_INTERVAL_SEC", "10"))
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
    re.compile(r"enter\s+this\s+code\s+to\s+sign(?:\
