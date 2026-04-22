"""Phone OSINT: offline parsing via `phonenumbers`, optional NumVerify enrichment."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx
import phonenumbers
from phonenumbers import carrier, geocoder, timezone


@dataclass(slots=True)
class PhoneReport:
    raw: str
    valid: bool
    e164: str = ""
    international: str = ""
    national: str = ""
    country_code: int = 0
    region: str = ""
    location: str = ""
    carrier: str = ""
    line_type: str = ""
    timezones: list[str] = field(default_factory=list)
    numverify: dict[str, object] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


_LINE_TYPES = {
    phonenumbers.PhoneNumberType.MOBILE: "mobile",
    phonenumbers.PhoneNumberType.FIXED_LINE: "fixed line",
    phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "fixed line or mobile",
    phonenumbers.PhoneNumberType.TOLL_FREE: "toll free",
    phonenumbers.PhoneNumberType.PREMIUM_RATE: "premium rate",
    phonenumbers.PhoneNumberType.SHARED_COST: "shared cost",
    phonenumbers.PhoneNumberType.VOIP: "VoIP",
    phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "personal",
    phonenumbers.PhoneNumberType.PAGER: "pager",
    phonenumbers.PhoneNumberType.UAN: "UAN",
    phonenumbers.PhoneNumberType.VOICEMAIL: "voicemail",
    phonenumbers.PhoneNumberType.UNKNOWN: "unknown",
}


async def check_phone(
    raw: str,
    *,
    default_region: str | None = None,
    timeout: float = 10.0,
    numverify_api_key: str = "",
) -> PhoneReport:
    report = PhoneReport(raw=raw.strip(), valid=False)
    try:
        parsed = phonenumbers.parse(raw, default_region)
    except phonenumbers.NumberParseException as exc:
        report.errors.append(f"parse error: {exc}")
        return report

    if not phonenumbers.is_valid_number(parsed):
        report.errors.append("not a valid number")
        return report

    report.valid = True
    report.country_code = parsed.country_code or 0
    report.e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    report.international = phonenumbers.format_number(
        parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL
    )
    report.national = phonenumbers.format_number(
        parsed, phonenumbers.PhoneNumberFormat.NATIONAL
    )
    report.region = phonenumbers.region_code_for_number(parsed) or ""
    report.location = geocoder.description_for_number(parsed, "en")
    report.carrier = carrier.name_for_number(parsed, "en")
    report.line_type = _LINE_TYPES.get(phonenumbers.number_type(parsed), "unknown")
    report.timezones = list(timezone.time_zones_for_number(parsed))

    if numverify_api_key:
        url = "http://apilayer.net/api/validate"
        params = {"access_key": numverify_api_key, "number": report.e164.lstrip("+")}
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(url, params=params)
                data = resp.json()
                if isinstance(data, dict):
                    report.numverify = data
        except httpx.HTTPError as exc:
            report.errors.append(f"numverify: {type(exc).__name__}")

    return report
