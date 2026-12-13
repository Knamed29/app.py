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
            if re.search(r"password|reset|verify|signin|sign-in|login|code|approve|accountaccess", u, re.I):
                return u

    return unique_links[0]
