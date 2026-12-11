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
