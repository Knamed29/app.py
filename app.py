def process_disney_account(host: str, port: int, user: str, password: str, sent_messages: dict) -> bool:
    mail = imaplib.IMAP4_SSL(host, port, timeout=6)
    changed = False
    try:
        mail.login(user, password)
        mail.select("INBOX")

        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return False

        msg_nums = data[0].split()[-3:]

        for num in msg_nums:
            status, msg_data = mail.fetch(num, "(BODY.PEEK[])")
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
            full_check_blob = f"{from_addr}\n{headers_blob}\n{subject}\n{body}\n{html_body}"

            if BLOCKED_SENDERS_PATTERN.search(full_check_blob):
                continue

            if EMAIL_CHANGE_BLOCK_PATTERN.search(full_check_blob) or NEW_LOGIN_DEVICE_BLOCK_PATTERN.search(full_check_blob):
                continue

            full_content = f"{subject}\n{body}\n{html_body}"
            if not DISNEY_PATTERN.search(full_content) or re.search(r"netflix\.com", full_content, re.I):
                continue

            forbidden_nums = collect_email_number_tokens(f"{headers_blob}\n{subject}\n{body}\n{html_body}")
            code = extract_disney_code(subject, body, html_body, forbidden_nums)
            if not code:
                continue

            account_email = extract_account_email(headers_blob, subject, body, html_body, user)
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
                mark_disney_message_sent(msg_keys, sent_messages)
                changed = True

        return changed
    finally:
        try:
            mail.logout()
        except Exception:
            pass
