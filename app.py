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

# صيغة الحسابات الإضافية: email1:pass1,email2:pass2
EXTRA_MAIL_ACCOUNTS = os.getenv("EXTRA_MAIL_ACCOUNTS", "")
EXTRA_IMAP_HOST = os.getenv("EXTRA_IMAP_HOST", "outlook.office365.com").strip()
EXTRA_IMAP_PORT = int(os.getenv("EXTRA_IMAP_PORT", "993"))

CHECK_INTERVAL_SEC = int(os.getenv("CHECK_INTERVAL_SEC", "30"))
CODE_COOLDOWN_SEC = int(os.getenv("CODE_COOLDOWN_SEC", "0"))
MESSAGE_TTL_SEC = int(os.getenv("MESSAGE_TTL_SEC", "86400"))
STATE_FILE = "sent_messages.json"

IMAGE_EXTENSIONS_PATTERN = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|svg|ico)$", re.I)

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

BLOCKED_SENDERS_PATTERN = re.compile(
    r"(?:stream\.max\.com|surfshark\.com|samsung\.com|no-reply@google\.com|espn@mktg\.espnmail\.com|@(?:\w+\.)?espnmail\.com|@(?:\w+\.)?espn\.com)",
    re.I,
)

BLOCKED_PATTERNS = [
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
    EMAIL_CHANGE_BLOCK_PATTERN,
    # إشعارات جهاز جديد أو تسجيل دخول أو تأكيد إتمام المنزل (متعدد اللغات)
    NEW_LOGIN_DEVICE_BLOCK_PATTERN,
    re.compile(r"un\s+nouvel\s+appareil\s+utilise\s+votre\s+compte|a\s+new\s+device\s+is\s+using\s+your\s+account", re.I),
    re.compile(r"un\s+nuovo\s+dispositivo\s+(?:sta|stanno)\s+usando\s+il\s+tuo\s+account|nuovo\s+dispositivo", re.I),
    re.compile(r"confirmation\s*:\s*votre\s+foyer\s+netflix\s+a\s+[ée]t[ée]\s+confirm[ée]", re.I),
    re.compile(r"your\s+netflix\s+household\s+has\s+been\s+confirmed|تم\s*تأكيد\s*(المنزل|الأسرة|الاسرة)", re.I),
    re.compile(r"nowy\s+urz[aą]dzenie\s+korzysta\s+z\s+twojego\s+konta|gospodarstwo\s+domowe\s+netflix\s+zosta[lł]o\s+potwierdzone", re.I),
    re.compile(r"ein\s+neues\s+ger[aä]t\s+verwendet\s+(?:dein|ihr)\s+konto|(?:best[aä]tigung\s*:\s*)?(?:dein|ihr)\s+netflix-haushalt\s+wurde\s+best[aä]tigt", re.I),
    re.compile(r"un\s+nuevo\s+dispositivo\s+est[aá]\s+usando\s+tu\s+cuenta|se\s+confirm[oó]\s+tu\s+hogar\s+en\s+netflix", re.I),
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
    re.compile(r"ingresa\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|introduce\s+este\s+c[oó]digo\s+para\s+iniciar\s+sesi[oó]n|c[oó]digo\s+de\s+inicio\s+de\s+sesi[oó]n|c[oó]digo\s+temporal|c[oó]digo\s+de\s+acceso", re.I),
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
    
