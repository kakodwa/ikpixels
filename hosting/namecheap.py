import base64
import logging
import xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_UP

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

SSL_FALLBACK_USD_PER_YEAR = {
    "Standard SSL SSLcom": Decimal("7.88"),
    "Standard Wildcard SSL SSLcom": Decimal("39.99"),
    "SAN Certificate SSL SSLcom": Decimal("19.50"),
}


def _split_domain(domain_name: str):
    parts = domain_name.strip().lower().split(".", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid domain name: {domain_name}")
    return parts[0], parts[1]  # (SLD, TLD)


def _base_params(command: str) -> dict:
    return {
        "ApiUser": settings.NAMECHEAP_API_USER,
        "ApiKey": settings.NAMECHEAP_API_KEY,
        "UserName": settings.NAMECHEAP_USERNAME,
        "ClientIp": settings.NAMECHEAP_CLIENT_IP,
        "Command": command,
    }


def get_namecheap_balance() -> Decimal:
    """
    Returns AvailableBalance in USD from Namecheap using namecheap.users.getBalances.
    """
    params = _base_params("namecheap.users.getBalances")
    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=(10, 20))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(
            f"Could not fetch Namecheap balance: {', '.join(errors) or 'Unknown error'}"
        )

    result = root.find(".//nc:UserGetBalancesResult", ns)
    if result is None:
        return Decimal("0.00")

    return Decimal(result.attrib.get("AvailableBalance", "0.00"))


def get_dns_records(domain_name: str) -> list[dict]:
    sld, tld = _split_domain(domain_name)
    params = _base_params("namecheap.domains.dns.getHosts")
    params.update({"SLD": sld, "TLD": tld})

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        err = root.find(".//nc:Error", ns)
        raise RuntimeError(err.text if err is not None else "Namecheap DNS read error")

    records = []
    for host in root.findall(".//nc:host", ns):
        records.append({
            "type": host.attrib.get("Type", ""),
            "name": host.attrib.get("Name", ""),
            "address": host.attrib.get("Address", ""),
            "ttl": host.attrib.get("TTL", "1800"),
            "mx_pref": host.attrib.get("MXPref", ""),
        })
    return records


def set_dns_records(domain_name: str, records: list[dict]) -> bool:
    """
    WARNING: Namecheap's setHosts REPLACES all existing records with the list
    you send here. Always include every record you want to keep.
    """
    sld, tld = _split_domain(domain_name)
    params = _base_params("namecheap.domains.dns.setHosts")
    params.update({"SLD": sld, "TLD": tld})

    for i, rec in enumerate(records, start=1):
        rec_type = rec["type"].upper().strip()
        address = rec["address"].strip()

        # Strip protocol and trailing path for CNAME / MX records
        if rec_type in ("CNAME", "MX"):
            address = (
                address.removeprefix("https://")
                .removeprefix("http://")
                .split("/")[0]
            )

        params[f"HostName{i}"] = rec["name"].strip()
        params[f"RecordType{i}"] = rec_type
        params[f"Address{i}"] = address
        params[f"TTL{i}"] = str(rec.get("ttl", 1800))
        if rec_type == "MX" and rec.get("mx_pref"):
            params[f"MXPref{i}"] = str(rec["mx_pref"])

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.text)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        err = root.find(".//nc:Error", ns)
        raise RuntimeError(err.text if err is not None else "Namecheap DNS update error")
    return True


def get_tld_register_price_usd(tld: str) -> Decimal | None:
    """
    Fetches the 1-year registration price in USD for a single TLD (e.g. 'com')
    using namecheap.users.getPricing, cached for 6 hours.
    """
    tld = tld.lstrip(".").lower()
    cache_key = f"nc_price_usd_{tld}"
    cached = cache.get(cache_key)
    if cached is not None:
        return Decimal(str(cached))

    params = _base_params("namecheap.users.getPricing")
    params.update({
        "ProductType": "DOMAIN",
        "ProductCategory": "DOMAINS",
        "ActionName": "REGISTER",
        "ProductName": tld,
    })

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=15)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}

    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        logger.error("Namecheap getPricing failed for .%s: %s", tld, ", ".join(errors) or "Unknown error")
        return None

    for price_node in root.findall(".//nc:Price", ns):
        if price_node.attrib.get("Duration") == "1" and price_node.attrib.get("DurationType") == "YEAR":
            raw_price = price_node.attrib.get("YourPrice") or price_node.attrib.get("Price")
            if raw_price:
                usd = Decimal(raw_price)
                cache.set(cache_key, str(usd), 60 * 60 * 6)
                return usd
    return None


def usd_to_mwk(amount_usd: Decimal) -> Decimal:
    rate = Decimal(str(settings.USD_TO_MWK_RATE))
    base_mwk = amount_usd * rate

    markup_multiplier = Decimal("1") + (
        Decimal(str(settings.DOMAIN_MARKUP_PERCENT)) / Decimal("100")
    )
    with_percent = base_mwk * markup_multiplier
    with_flat = base_mwk + Decimal(str(settings.DOMAIN_PROFIT_MARGIN_MWK))

    # Use whichever gives you more: percentage markup OR flat MWK margin
    raw_mwk = max(with_percent, with_flat)
    return (raw_mwk / Decimal("100")).quantize(Decimal("1"), rounding=ROUND_UP) * Decimal("100")


def check_domain_availability(domains: list[str]) -> list[dict]:
    """
    Checks availability for up to 50 domains using namecheap.domains.check.
    Returns a list of dicts: [{"domain": "example.com", "available": True, "premium": False}, ...]
    """
    params = _base_params("namecheap.domains.check")
    params["DomainList"] = ",".join(d.strip().lower() for d in domains if d.strip())

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=15)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}

    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"Namecheap API error: {', '.join(errors) or 'Unknown error'}")

    results = []
    for node in root.findall(".//nc:DomainCheckResult", ns):
        results.append({
            "domain": node.attrib.get("Domain"),
            "available": node.attrib.get("Available", "").lower() == "true",
            "premium": node.attrib.get("IsPremiumName", "").lower() == "true",
        })
    return results


def register_domain(domain_name: str, years: int = 1, customer=None) -> dict:
    """
    Registers a domain via namecheap.domains.create.
    Returns {"success": True, "order_id": "...", "domain_id": "..."} on success,
    or raises RuntimeError on failure.
    """
    first_name = getattr(customer, "first_name", "") or "IKPixels"
    last_name = getattr(customer, "last_name", "") or "Investment"
    email = getattr(customer, "email", "") or settings.DEFAULT_FROM_EMAIL

    # Required Namecheap contact info (defaults to your registered company details in Mangochi)
    contact = {
        "FirstName": first_name,
        "LastName": last_name,
        "Address1": getattr(settings, "REGISTRANT_ADDRESS", "Mangochi"),
        "City": getattr(settings, "REGISTRANT_CITY", "Mangochi"),
        "StateProvince": getattr(settings, "REGISTRANT_STATE", "Southern Region"),
        "PostalCode": getattr(settings, "REGISTRANT_POSTAL", "0000"),
        "Country": getattr(settings, "REGISTRANT_COUNTRY", "MW"),
        "Phone": getattr(settings, "REGISTRANT_PHONE", "+265.999000000"),
        "EmailAddress": email,
    }

    params = _base_params("namecheap.domains.create")
    params.update({
        "DomainName": domain_name.strip().lower(),
        "Years": str(years),
    })

    for role in ("Registrant", "Tech", "Admin", "AuxBilling"):
        for key, value in contact.items():
            params[f"{role}{key}"] = value

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=30)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}

    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"Namecheap registration failed: {', '.join(errors) or 'Unknown error'}")

    result_node = root.find(".//nc:DomainCreateResult", ns)
    if result_node is None or result_node.attrib.get("Registered", "").lower() != "true":
        raise RuntimeError("Namecheap did not confirm domain registration.")

    return {
        "success": True,
        "order_id": result_node.attrib.get("OrderID", ""),
        "domain_id": result_node.attrib.get("DomainID", ""),
    }


def create_domain_transfer(domain_name: str, epp_code: str, years: int = 1) -> dict:
    """
    Initiates a domain transfer into Namecheap via namecheap.domains.transfer.create.
    """
    clean_epp = epp_code.strip()
    # Base64-encode EPP codes with special characters per Namecheap API requirements
    if not clean_epp.isalnum():
        encoded = base64.b64encode(clean_epp.encode("utf-8")).decode("ascii")
        clean_epp = f"base64:{encoded}"

    params = _base_params("namecheap.domains.transfer.create")
    params.update({
        "DomainName": domain_name.strip().lower(),
        "Years": str(years),
        "EPPCode": clean_epp,
    })

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"Transfer failed: {', '.join(errors) or 'Unknown error'}")

    result = root.find(".//nc:DomainTransferCreateResult", ns)
    if result is None or result.attrib.get("Transfer", "").lower() != "true":
        raise RuntimeError("Namecheap did not confirm the domain transfer.")

    return {
        "success": True,
        "transfer_id": result.attrib.get("TransferID", ""),
        "order_id": result.attrib.get("OrderID", ""),
        "status_id": result.attrib.get("StatusID", ""),
    }


def purchase_ssl_certificate(ssl_type: str = "Standard SSL SSLcom", years: int = 1) -> dict:
    """
    Purchases an SSL certificate via namecheap.ssl.create.
    Common types: 'Standard SSL SSLcom', 'Standard Wildcard SSL SSLcom', 'SAN Certificate SSL SSLcom'.
    """
    params = _base_params("namecheap.ssl.create")
    params.update({
        "Years": str(years),
        "Type": ssl_type,
    })

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"SSL purchase failed: {', '.join(errors) or 'Unknown error'}")

    result = root.find(".//nc:SSLCreateResult", ns)
    cert = root.find(".//nc:SSLCertificate", ns)
    if result is None or result.attrib.get("IsSuccess", "").lower() != "true":
        raise RuntimeError("Namecheap did not confirm the SSL certificate purchase.")

    return {
        "success": True,
        "order_id": result.attrib.get("OrderId", ""),
        "charged_amount": result.attrib.get("ChargedAmount", ""),
        "certificate_id": cert.attrib.get("CertificateID", "") if cert is not None else "",
        "status": cert.attrib.get("Status", "") if cert is not None else "",
    }


def get_ssl_info(certificate_id: str) -> dict:
    """
    Checks SSL status and retrieves certificate details via namecheap.ssl.getInfo.
    """
    params = _base_params("namecheap.ssl.getInfo")
    params.update({
        "CertificateID": str(certificate_id),
        "Returncertificate": "true",
    })

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"SSL info error: {', '.join(errors) or 'Unknown error'}")

    result = root.find(".//nc:SSLGetInfoResult", ns)
    if result is None:
        return {}

    return {
        "status": result.attrib.get("Status", ""),
        "type": result.attrib.get("Type", ""),
        "expires": result.attrib.get("Expires", ""),
        "domain_name": result.attrib.get("CommonName", ""),
    }


def get_tld_transfer_price_usd(tld: str) -> Decimal | None:
    """
    Fetches the 1-year transfer price in USD for a single TLD (e.g. 'com')
    using namecheap.users.getPricing, cached for 6 hours.
    """
    tld = tld.lstrip(".").lower()
    cache_key = f"nc_transfer_price_usd_{tld}"
    cached = cache.get(cache_key)
    if cached is not None:
        return Decimal(str(cached))

    params = _base_params("namecheap.users.getPricing")
    params.update({
        "ProductType": "DOMAIN",
        "ProductCategory": "DOMAINS",
        "ActionName": "TRANSFER",
        "ProductName": tld,
    })

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=15)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        return None

    for price_node in root.findall(".//nc:Price", ns):
        if price_node.attrib.get("Duration") == "1" and price_node.attrib.get("DurationType") == "YEAR":
            raw_price = price_node.attrib.get("YourPrice") or price_node.attrib.get("Price")
            if raw_price:
                usd = Decimal(raw_price)
                cache.set(cache_key, str(usd), 60 * 60 * 6)
                return usd
    return None


def get_ssl_price_usd(ssl_type: str, years: int = 1) -> Decimal:
    """
    Fetches SSL certificate price in USD from Namecheap (cached 6 hours).
    Always falls back to baseline USD rates if the API doesn't return a match.
    """
    cache_key = f"nc_ssl_price_usd_{ssl_type}_{years}".replace(" ", "_")
    cached = cache.get(cache_key)
    if cached is not None:
        return Decimal(str(cached))

    params = _base_params("namecheap.users.getPricing")
    params.update({
        "ProductType": "SSLCERTIFICATE",
        "ActionName": "PURCHASE",
        "ProductName": ssl_type,
    })

    try:
        resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=15)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
        ns = {"nc": "http://api.namecheap.com/xml.response"}
        if root.attrib.get("Status") == "OK":
            for price_node in root.findall(".//nc:Price", ns):
                if price_node.attrib.get("Duration") == str(years):
                    raw_price = (
                        price_node.attrib.get("YourPrice")
                        or price_node.attrib.get("Price")
                    )
                    if raw_price:
                        usd = Decimal(raw_price)
                        cache.set(cache_key, str(usd), 60 * 60 * 6)
                        return usd
        else:
            errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
            logger.warning("SSL getPricing error for %s: %s", ssl_type, errors)
    except Exception as exc:
        logger.warning("SSL pricing lookup failed for %s: %s", ssl_type, exc)

    # Always return a valid fallback price so the UI price tag never disappears
    base = SSL_FALLBACK_USD_PER_YEAR.get(ssl_type, Decimal("7.88"))
    return base * years


def renew_domain(domain_name: str, years: int = 1) -> dict:
    """
    Renews an active/expiring domain via namecheap.domains.renew.
    """
    params = _base_params("namecheap.domains.renew")
    params.update({
        "DomainName": domain_name.strip().lower(),
        "Years": str(years),
    })

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"Domain renewal failed: {', '.join(errors) or 'Unknown error'}")

    result = root.find(".//nc:DomainRenewResult", ns)
    if result is None or result.attrib.get("Renew", "").lower() != "true":
        raise RuntimeError("Namecheap did not confirm domain renewal.")

    return {
        "success": True,
        "order_id": result.attrib.get("OrderID", ""),
        "charged_amount": result.attrib.get("ChargedAmount", ""),
    }

def get_tld_renew_price_usd(tld: str) -> Decimal | None:
    """
    Fetches the 1-year renewal price in USD for a single TLD (e.g. 'com')
    using namecheap.users.getPricing with ActionName=RENEW (cached 6 hours).
    """
    tld = tld.lstrip(".").lower()
    cache_key = f"nc_renew_price_usd_{tld}"
    cached = cache.get(cache_key)
    if cached is not None:
        return Decimal(str(cached))

    params = _base_params("namecheap.users.getPricing")
    params.update({
        "ProductType": "DOMAIN",
        "ProductCategory": "DOMAINS",
        "ActionName": "RENEW",
        "ProductName": tld,
    })

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=15)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        return None

    for price_node in root.findall(".//nc:Price", ns):
        if (
            price_node.attrib.get("Duration") == "1"
            and price_node.attrib.get("DurationType") == "YEAR"
        ):
            raw_price = (
                price_node.attrib.get("YourPrice")
                or price_node.attrib.get("Price")
            )
            if raw_price:
                usd = Decimal(raw_price)
                cache.set(cache_key, str(usd), 60 * 60 * 6)
                return usd
    return None


def renew_domain(domain_name: str, years: int = 1) -> dict:
    """
    Renews an active or expiring domain via namecheap.domains.renew.
    """
    params = _base_params("namecheap.domains.renew")
    params.update({
        "DomainName": domain_name.strip().lower(),
        "Years": str(years),
    })

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=(15, 45))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(
            f"Domain renewal failed: {', '.join(errors) or 'Unknown error'}"
        )

    result = root.find(".//nc:DomainRenewResult", ns)
    if result is None or result.attrib.get("Renew", "").lower() != "true":
        raise RuntimeError("Namecheap did not confirm domain renewal.")

    return {
        "success": True,
        "order_id": result.attrib.get("OrderID", ""),
        "charged_amount": result.attrib.get("ChargedAmount", ""),
    }

def get_email_forwarding(domain_name: str) -> list[dict]:
    """
    Lists existing email forwarding aliases for a domain via
    namecheap.domains.dns.getEmailForwarding.
    """
    params = _base_params("namecheap.domains.dns.getEmailForwarding")
    params["DomainName"] = domain_name.strip().lower()

    resp = requests.get(settings.NAMECHEAP_API_URL, params=params, timeout=(15, 30))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"Could not load email forwarding: {', '.join(errors) or 'Unknown error'}")

    forwards = []
    for node in root.findall(".//nc:forward", ns):
        forwards.append({
            "mailbox": node.attrib.get("mailbox", ""),
            "forward_to": (node.text or "").strip(),
        })
    return forwards


def set_email_forwarding(domain_name: str, forwards: list[dict]) -> bool:
    """
    Sets email forwarding aliases via namecheap.domains.dns.setEmailForwarding.
    WARNING: Replaces all existing forwarders for the domain, so always pass the full list.
    Each item: {"mailbox": "info", "forward_to": "customer@gmail.com"}
    """
    params = _base_params("namecheap.domains.dns.setEmailForwarding")
    params["DomainName"] = domain_name.strip().lower()

    for i, item in enumerate(forwards, start=1):
        params[f"MailBox{i}"] = item["mailbox"].strip().lower()
        params[f"ForwardTo{i}"] = item["forward_to"].strip().lower()

    resp = requests.post(settings.NAMECHEAP_API_URL, data=params, timeout=(15, 30))
    resp.raise_for_status()

    root = ET.fromstring(resp.content)
    ns = {"nc": "http://api.namecheap.com/xml.response"}
    if root.attrib.get("Status") != "OK":
        errors = [e.text for e in root.findall(".//nc:Error", ns) if e.text]
        raise RuntimeError(f"Email forwarding update failed: {', '.join(errors) or 'Unknown error'}")

    result = root.find(".//nc:DomainDNSSetEmailForwardingResult", ns)
    return result is not None and result.attrib.get("IsSuccess", "").lower() == "true"