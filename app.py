import imaplib
import email
from email.header import decode_header
import quopri
import base64
import html as html_lib
import os
import re
import time
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.request

BOT_TOKEN = os.getenv("BOT_TOKEN", "ضع_هنا_TOKEN_البوت")
GROUP_CHAT_ID = os.getenv("GROUP_CHAT_ID", "-1005853368633")
PRIVATE_CHAT_ID = os.getenv("PRIVATE_CHAT_ID", "877080296")

IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
EMAIL_USER = os.getenv("EMAIL_USER", "your_email@example.com")
EMAIL_PASS = os.getenv("EMAIL_PASS", "your_app_password_or_password")

# صيغة الحسابات الإضافية: email1:pass1,email2:pass2
EXTRA_MAIL_ACCOUNTS = os.getenv("EXTRA_MAIL_ACCOUNTS", "")
EXTRA_IMAP_HOST = os.getenv("EXTRA_IMAP_HOST", "outlook.office365.com")
EXTRA_IMAP_PORT = int(os.getenv("EXTRA_IMAP_PORT", "993"))

CHECK_INTERVAL_SEC = int(os.getenv("CHECK_INTERVAL_SEC", "30"))
CODE_COOLDOWN_SEC = int(os.getenv("CODE_COOLDOWN_SEC", "0"))
STATE_FILE = "sent_messages.json"

IMAGE_EXTENSIONS_PATTERN = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|svg|ico)$", re.I)

BLOCKED_SENDERS_PATTERN = re.compile(
    r"(?:stream\.max\.com|surfshark\.com|samsung\.com|no-reply@google\.com)",
    re.I,
)

BLOCKED_PATTERNS = [
    # حظر رسائل تعليق الحساب وتحديث الدفع (متعدد اللغات)
    re.compile(r"account\s+on\s+hold|update\s+required\s*[–-]\s*netflix\s+account|simplemember/accountpayment|accountpayment|payment[\s_-]?method|update\s+your\s+payment", re.I),
    re.compile(r"cuenta\s+suspendida|suspensi[oó]n\s+de\s+cuenta|actualizar\s+(?:tu\s+)?pago|compte\s+suspendu|mettre\s+[àa]\s+jour\s+votre\s+paiement", re.I),
    re.compile(r"konto\s+(?:gesperrt|zur[uü]ckgestellt|pausiert)|zahlungsinformationen\s+aktualisieren|account\s+sospeso|aggiorna\s+(?:il\s+)?pagamento|conta\s+suspensa|atualizar\s+pagamento", re.I),
    re.compile(r"تعليق\s+الحساب|الحساب\s+معل[قّ]|تحديث\s+طريقة\s+الدفع|تجديد\s+الدفع|приостановлен\s+аккаунт|обновите\s+способ\s+оплаты", re.I),
    # حظر رسائل إكمال التسجيل وروابط /val?nftoken= (متعدد اللغات)
    re.compile(r"netflix\.com/val\?[^\s]*nftoken=", re.I),
    re.compile(r"أوشكت\s+على\s+إكمال\s+عملية\s+التسجيل|اوشكت\s+على\s+إكمال\s+عملية\s+التسجيل|أوشكت\s+على\s+اكمال\s+عملية\s+التسجيل", re.I),
    re.compile(r"finish\s+signing\s+up|complete\s+your\s+sign[\s-]?up|almost\s+done\s+signing\s+up", re.I),
    re.compile(r"termina\s+de\s+registrarte|completa\s+tu\s+registro|termine\s+votre\s+inscription|finalisez\s+votre\s+inscription", re.I),
    re.compile(r"schlie[sß]e\s+deine\s+registrierung\s+ab|completa\s+la\s+registrazione|conclua\s+seu\s+cadastro|kayd[iı]n[iı]z[iı]\s+tamamlay[iı]n", re.I),
    re.compile(r"voltooi\s+je\s+registratie|slutf[oö]r\s+din\s+registrering|fullf[oø]r\s+registreringen|fuldf[oø]r\s+din\s+registrering", re.I),
    re.compile(r"finalizeaz[aă]\s+înregistrarea|dokon[cč]te\s+registraci|fejez[eé]je\s+be\s+a\s+regisztr[aá]ci[oó]t|ολοκληρώστε\s+την\s+εγγραφή", re.I),
    re.compile(r"selesaikan\s+pendaftaran|hoàn\s+t[aấ]t\s+[đd][aă]ng\s+k[yý]|เสร็จสิ้นการสมัคร|завершите\s+регистрацию|завершіть\s+реєстрацію", re.I),
    re.compile(r"登録を完了|가입\s*완료|完成注册|完成註冊", re.I),
    # حظر إشعارات رمز PIN للملفات الشخصية (متعدد اللغات)
    re.compile(r"protection\s+par\s+code\s+PIN|code\s+PIN\s+du\s+profil|profil(?:e)?[\s-]?PIN|PIN[\s-]?(?:protection|lock|activ[ée]+|gesetzt|aktualisiert|enabled|disabled|changed)", re.I),
    re.compile(r"c[oó]digo\s+PIN\s+del\s+perfil|c[oó]digo\s+PIN\s+do\s+perfil|codice\s+PIN\s+del\s+profilo|رمز\s*PIN\s*(?:للملف|الملف)", re.I),
    re.compile(r"profiel[\s-]?PIN|profil[\s-]?PIN[\s-]?(?:aktiverad|aktivert|aktiveret|beskyttelse|skydd)", re.I),
    re.compile(r"cod\s+PIN\s+(?:pentru\s+)?profil|PIN[\s-]?kod\s+(?:pro\s+profil|a\s+profilhoz)|κωδικός\s+PIN\s+προφίλ", re.I),
    re.compile(r"PIN\s+profil|m[aã]\s+PIN\s+h[oồ]\s+s[oơ]|รหัส\s*PIN\s*โปรไฟล์|PIN[\s-]?код\s+профиля|ПІН-код\s+профілю", re.I),
    re.compile(r"プロフィール\s*PIN|프로필\s*PIN|个人资料\s*PIN|個人資料\s*PIN", re.I),
    # تغيير البريد الإلكتروني (متعدد اللغات)
    re.compile(r"change\s+your\s+email|email\s+change", re.I),
    re.compile(r"adresse\s+(e-?mail|email)|changer\s+(votre\s+)?(adresse\s+)?(e-?mail|email)", re.I),
    re.compile(r"cambiar\s+(tu\s+)?(correo|email)|alterar\s+(o\s+)?(e-?mail|email)", re.I),
    re.compile(r"e-?mail[\s-]?(adresse\s+)?[a-zäöüß]*dern|cambia\s+(la\s+)?(tua\s+)?email", re.I),
    re.compile(r"e-?posta\s+adresini\s+de[gğ]i[sş]tir|zmiana\s+adresu\s+e-?mail", re.I),
    re.compile(r"e-?mailadres\s+wijzigen|[aä]ndra\s+e-?postadress|endre\s+e-?postadresse|[aæ]ndr\s+e-?mailadresse|schimbarea\s+adresei\s+de\s+e-?mail|zm[eě]na\s+e-?mailov[eé]\s+adresy|e-?mail-c[ií]m\s+m[oó]dos[ií]t[aá]sa|αλλαγή\s+διεύθυνσης\s+email", re.I),
    re.compile(r"ubah\s+alamat\s+email|thay\s+[đd][oổ]i\s+[đd][iị]a\s+ch[iỉ]\s+email|เปลี่ยนที่อยู่อีเมล|изменение\s+адреса\s+электронной\s+почты|зміна\s+адреси\s+електронної\s+пошти|تغيير\s+(البريد|الإيميل|الايميل)", re.I),
    re.compile(r"メールアドレスの変更|이메일\s*주소\s*변경|更改电子邮件|更改電子郵件", re.I),
    # إشعارات جهاز جديد أو تأكيد إتمام المنزل (متعدد اللغات)
    re.compile(r"un\s+nouvel\s+appareil\s+utilise\s+votre\s+compte|a\s+new\s+device\s+is\s+using\s+your\s+account", re.I),
    re.compile(r"un\s+nuovo\s+dispositivo\s+(sta|stanno)\s+usando\s+il\s+tuo\s+account|nuovo\s+dispositivo", re.I),
    re.compile(r"confirmation\s*:\s*votre\s+foyer\s+netflix\s+a\s+[ée]t[ée]\s+confirm[ée]", re.I),
    re.compile(r"your\s+netflix\s+household\s+has\s+been\s+confirmed|تم\s*تأكيد\s*(المنزل|الأسرة|الاسرة)", re.I),
    re.compile(r"nowy\s+urz[aą]dzenie\s+korzysta\s+z\s+twojego\s+konta|gospodarstwo\s+domowe\s+netflix\s+zosta[lł]o\s+potwierdzone", re.I),
    re.compile(r"ein\s+neues\s+ger[aä]t\s+verwendet\s+(?:dein|ihr)\s+konto|(?:best[aä]tigung\s*:\s*)?(?:dein|ihr)\s+netflix-haushalt\s+wurde\s+best[aä]tigt", re.I),
    re.compile(r"un\s+nuevo\s+dispositivo\s+est[aá]\s+usando\s+tu\s+cuenta|un\s+dispositivo\s+nuevo\s+est[aá]\s+usando\s+tu\s+cuenta|se\s+confirm[oó]\s+tu\s+hogar\s+en\s+netflix", re.I),
    re.compile(r"je\s+netflix-huishouden\s+is\s+bevestigd|ditt\s+netflix-hush[aå]ll\s+har\s+bekr[aä]ftats|din\s+netflix-husstand\s+er\s+bekreftet|din\s+netflix-husstand\s+er\s+bekr[aæ]ftet", re.I),
    re.compile(r"locuin[tț]a\s+ta\s+netflix\s+a\s+fost\s+confirmat[aă]|dom[aá]cnost\s+netflix\s+byla\s+potvrzena|netflix-h[aá]ztart[aá]sod\s+meger[oő]s[ií]tve|επιβεβαιώθηκε\s+το\s+νοικοκυριό", re.I),
    re.compile(r"rumah\s+tangga\s+netflix\s+anda\s+telah\s+dikonfirmasi|h[oộ]\s+gia\s+[đd][iì]nh\s+netflix\s+c[uủ]a\s+b[aạ]n\s+[đd][aã]\s+[đd][uư][oợ]c\s+x[aá]c\s+nh[aậ]n|ครัวเรือน\s*netflix\s*ของคุณได้รับการยืนยันแล้ว", re.I),
    re.compile(r"ваше\s+домохозяйство\s+netflix\s+подтверждено|ваше\s+домогосподарство\s+netflix\s+підтверджено", re.I),
    re.compile(r"netflix世帯が確認されました|netflix\s*가구\s*확인이\s*완료되었습니다|您的\s*netflix\s*同住家庭已确认|您的\s*netflix\s*同住家庭已確認", re.I),
    # التذكيرات والإعلانات الترويجية للأفلام والمباريات والعروض
    re.compile(r"\breminder\s*:|\brappel\s*:|\brecordatorio\s*:|\blembrete\s*:|\berinnerung\s*:|\bpromemoria\s*:|\bprzypomnienie\s*:|\bتذكير\s*:", re.I),
]

ALLOWED_PATTERNS = [
    # الإنجليزية
    re.compile(r"enter\s+this\s+code\s+to\s+sign(?:\s+in)?|sign[\s-]?in\s*(code|link)?|approve\s+sign[\s-]?in|requested\s+a\s+sign[\s-]?in|temporary\s*(code|access)|verification\s*code|login\s*code|one[\s-]?time\s*(code|passcode)", re.I),
    re.compile(r"household|primary[\s-]?location|update[\s-]?primary[\s-]?location", re.I),
    # الإسبانية
    re.compile(r"ingresa\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|introduce\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|escribe\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|c[oó]digo\s+de\s+inicio\s+de\s+sesi[oó]n|c[oó]digo\s+de\s+verificaci[oó]n|c[oó]digo\s+temporal|c[oó]digo\s+de\s+acceso", re.I),
    re.compile(r"confirma\s+el\s+cambio|cambio\s+de\s+cuenta|cambio\s+en\s+la\s+informaci[oó]n|este\s+c[oó]digo", re.I),
    re.compile(r"hogar\s+con\s+netflix|actualizar\s+(la\s+)?ubicaci[oó]n\s+principal", re.I),
    # البرتغالية
    re.compile(r"digite\s+este\s+c[oó]digo\s+para\s+entrar|insira\s+este\s+c[oó]digo\s+para\s+entrar|c[oó]digo\s+de\s+acesso|c[oó]digo\s+tempor[aá]rio|resid[eê]ncia\s+netflix|atualizar\s+resid[eê]ncia\s+principal", re.I),
    # الفرنسية
    re.compile(r"saisissez\s+ce\s+code\s+pour\s+vous\s+connecter|entrez\s+ce\s+code\s+pour\s+vous\s+connecter|code\s+de\s+connexion|code\s+temporaire|foyer|mettre\s+[àa]\s+jour\s+votre\s+foyer|approuver\s+la\s+connexion", re.I),
    # الألمانية
    re.compile(r"gib\s+diesen\s+code\s+ein,\s*um\s+dich\s+anzumelden|geben\s+sie\s+diesen\s+code\s+ein,\s*um\s+sich\s+anzumelden|anmeldecode|tempor[aä]rer\s+code|haushalt|prim[aä]ren\s+standort\s+aktualisieren|anmeldung\s+best[aä]tigen", re.I),
    # الإيطالية
    re.compile(r"inserisci\s+questo\s+codice\s+per\s+accedere|codice\s+di\s+accesso|codice\s+temporaneo|nucleo\s+domestico|aggiorna\s+la\s+posizione\s+principale|approva\s+l'accesso", re.I),
    # التركية
    re.compile(r"oturum\s+a[cç]mak\s+i[cç]in\s+bu\s+kodu\s+girin|oturum\s+a[cç]ma\s+kodu|ge[cç]ici\s+kod|hane|birincil\s+konumu\s+g[uü]ncelle", re.I),
    # البولندية
    re.compile(r"wpisz\s+ten\s+kod,\s*aby\s+si[eę]\s+zalogowa[cć]|wprowad[zź]\s+ten\s+kod|aby\s+si[eę]\s+zalogowa[cć]|kod\s+logowania|kod\s+tymczasowy|gospodarstwo\s+domowe", re.I),
    # الهولندية / السويدية / النرويجية / الدنماركية
    re.compile(r"voer\s+deze\s+code\s+in\s+om\s+in\s+te\s+loggen|ange\s+den\s+h[aä]r\s+koden\s+f[oö]r\s+att\s+logga\s+in|angi\s+denne\s+koden\s+for\s+[aå]\s+logge\s+inn|indtast\s+denne\s+kode\s+for\s+at\s+logge\s+ind|inlogcode|tijdelijke\s+code|huishouden|inloggingskode|midlertidig\s+kode|husstand|hush[aå]ll", re.I),
    # الرومانية / التشيكية / المجرية / اليونانية
    re.compile(r"introdu\s+acest\s+cod\s+pentru\s+a\s+te\s+conecta|zadejte\s+tento\s+k[oó]d\s+pro\s+p[rř]ihl[aá][sš]en[ií]|[ií]rja\s+be\s+ezt\s+a\s+k[oó]dot\s+a\s+bejelentkez[eé]shez|εισάγετε\s+αυτόν\s+τον\s+κωδικό\s+για\s+να\s+συνδεθείτε|cod\s+de\s+conectare|cod\s+temporar|locuin[tț][aă]|p[rř]ihlašovac[ií]\s+k[oó]d|do[cč]asn[yý]\s+k[oó]d|dom[aá]cnost", re.I),
    re.compile(r"bejelentkez[eé]si\s+k[oó]d|ideiglenes\s+k[oó]d|h[aá]ztart[aá]s|κωδικός\s+σύνδεσης|προσωρινός\s+κωδικός|νοικοκυριό", re.I),
    # الإندونيسية / الملايوية / الفيتنامية / التايلاندية
    re.compile(r"masukkan\s+kode\s+ini\s+untuk\s+masuk|nh[aậ]p\s+m[aã]\s+n[àa]y\s+[đd][ểe]\s+[đd][aă]ng\s+nh[aậ]p|ป้อนรหัสนี้เพื่อเข้าสู่ระบบ|kode\s+(masuk|sementara|verifikasi)|rumah\s+tangga|m[aã]\s+[đd][aă]ng\s+nh[aậ]p|m[aã]\s+t[aạ]m\s+th[oờ]i|รหัสเข้าสู่ระบบ|รหัสชั่วคราว|ครัวเรือน", re.I),
    # العربية
    re.compile(r"أدخل\s*هذا\s*الرمز\s*لتسجيل\s*الدخول|ادخل\s*هذا\s*الرمز\s*لتسجيل\s*الدخول|رمز\s*(الدخول|التحقق|مؤقت)|تسجيل\s*الدخول|المنزل|الأسرة|الاسرة|الموافقة\s*على\s*تسجيل\s*الدخول", re.I),
    # الروسية / الأوكرانية
    re.compile(r"введите\s+этот\s+код,\s+чтобы\s+войти|введіть\s+цей\s+код,\s+щоб\s+увійти|код\s*(входа|подтверждения|доступа)|домохозяйство|код\s+входу|тимчасовий\s+код|домогосподарство", re.I),
    # اليابانية / الكورية / الصينية
    re.compile(r"ログインするにはこのコードを入力してください|로그인하려면\s*이\s*코드를\s*입력하세요|输入此代码即可登录|輸入此代碼即可登入|ログインコード|一時コード|世帯|로그인\s*코드|임시\s*코드|가구|登录代码|臨時代碼|临时代码|同住家庭", re.I),
]

HOUSEHOLD_PATTERN = re.compile(
    r"household|foyer|المنزل|الأسرة|الاسرة|primary[\s-]?location|gospodarstwo\s+domowe|haushalt|nucleo\s+domestico|hogar|resid[eê]ncia|hane|домохозяйство|世帯|가구|同住家庭",
    re.I,
)

INVALID_CODE_YEARS = {"2023", "2024", "2025", "2026", "2027", "2028"}


def get_accounts() -> list[tuple[str, str, str, int]]:
    accounts = [(IMAP_HOST, IMAP_PORT, EMAIL_USER, EMAIL_PASS)]
    if EXTRA_MAIL_ACCOUNTS.strip():
        for item in EXTRA_MAIL_ACCOUNTS.split(","):
            item = item.strip()
            if ":" in item:
                addr, pwd = item.split(":", 1)
                addr, pwd = addr.strip(), pwd.strip()
                if addr and pwd:
                    accounts.append((EXTRA_IMAP_HOST, EXTRA_IMAP_PORT, addr, pwd))
    return accounts


def load_state() -> tuple[set, dict]:
    if not os.path.exists(STATE_FILE):
        return set(), {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return set(data), {}
            if isinstance(data, dict):
                sent_ids = set(data.get("sent_ids", []))
                recent_codes = data.get("recent_codes", {})
                if not isinstance(recent_codes, dict):
                    recent_codes = {}
                return sent_ids, recent_codes
    except Exception:
        pass
    return set(), {}


def save_state(sent_ids: set, recent_codes: dict) -> None:
    now = time.time()
    cleaned_codes = {
        k: ts for k, ts in recent_codes.items()
        if isinstance(ts, (int, float)) and (now - ts) < max(CODE_COOLDOWN_SEC * 2, 120)
    }
    payload = {
        "sent_ids": list(sent_ids)[-2000:],
        "recent_codes": cleaned_codes,
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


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
        for num_seq in re.findall(r"\d{3,}", normalize_digits(local_part)):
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
        if len(bad) >= 4 and (cand == bad or cand in bad or bad in cand):
            return False
    return True


def find_spaced_code(text: str, forbidden_nums: set[str]) -> str:
    for m in re.finditer(r"(?:^|[^\d])(\d(?:[ \t\r\n\-–—|•·:]{1,30}\d){3,7})(?:[^\d]|$)", text):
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
        r"(?:code|c[oó]digo|kod|codice|رمز|كود|sign[\s-]?in|verification|login|passcode|otp|tempor[aá]rio|مؤقت|"
        r"connexion|anmeldung|anmeldecode|acceso|acesso|entrar|oturum|logowania|inlogcode|inloggingskode|κωδικός|"
        r"kode|m[aã]|รหัส|код|コード|코드|代码|代碼)"
        r"[^\d\n]{0,160}(\d(?:[ \t\r\n\-–—]*\d){3,7})"
    )
    for source in (norm_body, norm_html, norm_subject):
        for raw_cand in re.findall(kw_pattern, source, re.I):
            cand = re.sub(r"\D+", "", raw_cand)
            if is_valid_code_candidate(cand, forbidden_nums):
                return cand

    after_phrase = re.search(
        r"(?:enter\s+this\s+code\s+to\s+sign(?:\s+in)?|sign[\s-]?in\s*code|c[oó]digo\s+de\s+inicio\s+de\s+sesi[oó]n|"
        r"escribe\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|c[oó]digo\s+de\s+verificaci[oó]n|"
        r"code\s+de\s+connexion|anmeldecode|codice\s+di\s+accesso|oturum\s+a[cç]ma\s+kodu|kod\s+logowania|"
        r"رمز\s*الدخول|كود\s*الدخول|код\s*входа|ログインコード|로그인\s*코드|登录代码|臨時代碼)[^\d]{0,180}(\d{4,8})\b",
        f"{norm_body} {norm_html}",
        re.I,
    )
    if after_phrase and is_valid_code_candidate(after_phrase.group(1), forbidden_nums):
        return after_phrase.group(1)

    subj_match = re.search(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", norm_subject)
    if subj_match and is_valid_code_candidate(subj_match.group(1), forbidden_nums):
        return subj_match.group(1)

    if re.search(r"^(?:fw|fwd)\s*:|code|c[oó]digo|kod|codice|رمز|كود|sign[\s-]?in|verification|login|kode|m[aã]|รหัส|код|コード|코드|代码|代碼", f"{norm_subject} {norm_body} {norm_html}", re.I):
        for source in (norm_body, norm_html):
            for cand in re.findall(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", source):
                if is_valid_code_candidate(cand, forbidden_nums):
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
        if c_low != my_lower and not re.search(r"netflix\.com$", c_low):
            return cand

    return all_emails[0] if all_emails else "غير معروف"


def extract_netflix_link(full_content: str, is_household: bool) -> str:
    unescaped_content = html_lib.unescape(full_content or "")
    raw_links = re.findall(r"https?://(?:[\w-]+\.)?netflix\.com/[^\s<>\")\]']+", unescaped_content, re.I)
    unique_links = []
    for link in raw_links:
        clean = re.sub(r"[.,;]+$", "", link)
        if re.search(r"\[object", clean, re.I):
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
            if re.search(r"password|reset|verify|signin|sign-in|login|code|approve|accountaccess", u, re.I):
                return u

    return unique_links[0]


def is_allowed_message(subject: str, body: str, full_content: str, code: str, link: str) -> bool:
    if any(p.search(subject) or p.search(body) for p in ALLOWED_PATTERNS):
        return True
    if re.search(r"netflix", full_content, re.I):
        if code:
            return True
        if link and re.search(r"accountaccess|verify|signin|sign-in|login|update-primary-location|household|approve", link, re.I):
            return True
    return False


def send_telegram(chat_id: str, text: str) -> bool:
    if not chat_id:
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


def process_account(host: str, port: int, user: str, password: str, sent_ids: set, recent_codes: dict) -> bool:
    mail = imaplib.IMAP4_SSL(host, port)
    changed = False
    try:
        mail.login(user, password)
        mail.select("INBOX")

        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return False

        msg_nums = data[0].split()[-40:]

        for num in msg_nums:
            status, msg_data = mail.fetch(num, "(RFC822)")
            if status != "OK" or not msg_data or not msg_data[0]:
                continue

            raw_bytes = msg_data[0][1]
            msg = email.message_from_bytes(raw_bytes)

            raw_uid = (msg.get("Message-ID") or "").strip() or num.decode("utf-8", errors="ignore")
            msg_uid = f"{user}:{raw_uid}"
            if msg_uid in sent_ids or raw_uid in sent_ids:
                continue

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

            if re.search(r"\bfw\s*:|netflix", f"{subject}\n{from_addr}\n{body}", re.I):
                print(f"[TRACE] user={user} | from={from_addr} | subj={subject} | body_len={len(body)} | html_len={len(html_body)}")

            full_check_blob = f"{from_addr}\n{headers_blob}\n{subject}\n{body}\n{html_body}"
            if BLOCKED_SENDERS_PATTERN.search(full_check_blob):
                sent_ids.add(msg_uid)
                changed = True
                continue

            if any(p.search(full_check_blob) for p in BLOCKED_PATTERNS):
                sent_ids.add(msg_uid)
                changed = True
                continue

            full_content = f"{subject}\n{body}\n{html_body}"
            forbidden_nums = collect_email_number_tokens(f"{headers_blob}\n{subject}\n{body}\n{html_body}")
            is_household = bool(HOUSEHOLD_PATTERN.search(combined_text))
            code = extract_code(subject, body, html_body, forbidden_nums)
            link = extract_netflix_link(full_content, is_household)

            if not is_allowed_message(subject, body, full_content, code, link):
                continue

            account_email = extract_account_email(headers_blob, subject, body, html_body, user)

            cleaned_joined = normalize_digits(clean_html_for_code(html_body) + " " + body)
            sample_nums = [
                n for n in re.findall(r"(?:^|[^\d])(\d{4,8})(?:[^\d]|$)", cleaned_joined)
                if is_valid_code_candidate(n, forbidden_nums)
            ]
            extra_info = ""
            if not code:
                compact_sample = re.sub(r"\s+", " ", cleaned_joined).strip()[:180]
                extra_info = f" | sample_text={compact_sample!r}"
            print(f"[DEBUG] email={account_email} | subj={subject} | body_len={len(body)} | html_len={len(html_body)} | code={code or 'EMPTY'} | nums={sample_nums[:6]}{extra_info}")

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
                sent_ids.add(msg_uid)
                record_code(account_email, code, recent_codes)
                changed = True

        return changed
    finally:
        try:
            mail.logout()
        except Exception:
            pass


def process_once(sent_ids: set, recent_codes: dict) -> None:
    any_changed = False
    for host, port, user, password in get_accounts():
        try:
            if process_account(host, port, user, password, sent_ids, recent_codes):
                any_changed = True
        except Exception as e:
            print(f"خطأ أثناء فحص الحساب {user}: {e}")
    if any_changed:
        save_state(sent_ids, recent_codes)


def worker_loop():
    sent_ids, recent_codes = load_state()
    print("بدأ تشغيل حلقة مراقبة أكواد Netflix بشكل مستمر 24/24...")
    while True:
        try:
            process_once(sent_ids, recent_codes)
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
