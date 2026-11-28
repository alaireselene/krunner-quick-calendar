#!/usr/bin/python3
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, localcontext
import re
import unicodedata

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
from lunar_vn import LunarDate, lunar_to_solar, solar_to_lunar


SERVICE = "io.github.local.KRunnerQuickCalendar"
INTERFACE = "org.kde.krunner1"
WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")
WEEKDAY_WORDS = dict(zip(("hai", "ba", "tu", "nam", "sau", "bay", "chu nhat"), range(7)))
WEEKDAY_WORDS.update({str(number): number - 2 for number in range(2, 8)})
WEEKDAY_PATTERN = r"(?:thu (?:[2-7]|hai|ba|tu|nam|sau|bay)|chu nhat|cn)(?: (?:nay|toi|tuan (?:nay|sau|toi|truoc)))?"
RELATIVE_DAYS = {"hom qua": -1, "hom nay": 0, "ngay mai": 1, "ngay kia": 2}
NUMBER = r"[+-]?[0-9]{1,18}(?:[.,][0-9]{1,8})?"
DATE_PATTERN = r"([0-9]{1,2})([/.-])([0-9]{1,2})(?:\2([0-9]{4}))?"
ISO_DATE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
LUNAR_PATTERN = r"(?:am(?: lich)? (.+?)|(.+?) am(?: lich)?)(?: (nhuan))?"
CLOCK = r"(?P<hour>[0-9]{1,2})(?::(?P<minute>[0-9]{2})|\s*(?:h|gio)(?:\s*(?P<word_minute>[0-9]{1,2})(?:\s*phut)?)?)"


@dataclass(frozen=True)
class Result:
    text: str
    detail: str
    icon: str = "view-calendar-day"


def normalize(query):
    text = unicodedata.normalize("NFD", query.casefold()).replace("đ", "d").replace("−", "-")
    text = "".join(character for character in text if not unicodedata.combining(character))
    return " ".join(text.split()).rstrip("?! ")


def resolve_date(text, today, upcoming=False):
    if text in RELATIVE_DAYS:
        return today + timedelta(days=RELATIVE_DAYS[text])

    text = text.removeprefix("ngay ")
    lunar = re.fullmatch(LUNAR_PATTERN, text)
    if lunar:
        return resolve_lunar_date(lunar, today, upcoming)

    if re.fullmatch(WEEKDAY_PATTERN, text):
        weekday, _, modifier = text.removeprefix("thu ").partition(" ")
        if text.startswith("chu nhat"):
            weekday, modifier = "chu nhat", text[len("chu nhat"):].strip()
        weekday = "chu nhat" if weekday == "cn" else weekday
        target = WEEKDAY_WORDS[weekday]
        if modifier.startswith("tuan "):
            week = {"tuan sau": 7, "tuan toi": 7, "tuan truoc": -7}.get(modifier, 0)
            return today + timedelta(days=week + target - today.weekday())
        offset = (target - today.weekday()) % 7
        return today + timedelta(days=offset or (7 if modifier == "toi" else 0))

    if re.fullmatch(ISO_DATE, text):
        return date.fromisoformat(text)

    match = re.fullmatch(DATE_PATTERN, text)
    if not match:
        raise ValueError("Unsupported date")

    day, _, month, year = match.groups()
    if year or not upcoming:
        return date(int(year or today.year), int(month), int(day))

    # Validate the month/day with a leap year before looking for its next occurrence.
    month_day = date(2000, int(month), int(day))
    for candidate_year in range(today.year, min(9999, today.year + 8) + 1):
        try:
            candidate = month_day.replace(year=candidate_year)
        except ValueError:
            continue
        if candidate >= today:
            return candidate
    raise ValueError("No upcoming date")


def resolve_lunar_date(match, today, upcoming):
    text = match[1] or match[2]
    leap = bool(match[3]) or text.endswith(" nhuan")
    text = text.removesuffix(" nhuan")
    parts = re.fullmatch(DATE_PATTERN, text)
    if not parts:
        raise ValueError("Unsupported lunar date")
    day, _, month, year = parts.groups()
    day, month = int(day), int(month)
    current_year = int(year) if year else solar_to_lunar(today).year
    if year or not upcoming:
        return checked_lunar_to_solar(LunarDate(day, month, current_year, leap))

    for candidate_year in range(current_year, 2101):
        try:
            candidate = checked_lunar_to_solar(LunarDate(day, month, candidate_year, leap))
        except ValueError:
            continue
        if candidate >= today:
            return candidate
    raise ValueError("No upcoming lunar date")


def checked_lunar_to_solar(lunar):
    solar = lunar_to_solar(lunar)
    if solar_to_lunar(solar) != lunar:
        raise ValueError("Invalid lunar day or leap month")
    return solar


def show_date(day):
    return f"{day.day:02}/{day.month:02}/{day.year:04}"


def show_lunar(day):
    if not 1900 <= day.year <= 2100:
        return "Âm lịch ngoài phạm vi 1900–2100"
    lunar = solar_to_lunar(day)
    leap = " nhuận" if lunar.leap else ""
    return f"Âm {show_date(lunar)}{leap}"


def show_endpoint(day, clock=None):
    solar = show_date(day) + (f" {clock:%H:%M}" if clock is not None else "")
    return f"{solar} ({show_lunar(day)})"


def date_result(day):
    return Result(show_date(day), f"{WEEKDAYS[day.weekday()]} · {show_lunar(day)}")


def resolve_endpoint(text, now, upcoming=False):
    if text == "bay gio":
        return now.date(), now.time().replace(second=0, microsecond=0)

    match = re.fullmatch(fr"(?P<day>.+?) (?:luc )?{CLOCK}", text)
    if not match:
        match = re.fullmatch(fr"{CLOCK} (?P<day>.+)", text)
    if not match:
        return resolve_date(text, now.date(), upcoming), None

    minutes = match["minute"] or match["word_minute"] or "0"
    clock = time(int(match["hour"]), int(minutes))
    return resolve_date(match["day"], now.date(), upcoming), clock


def show_decimal(number):
    text = format(number, "f")
    return (text.rstrip("0").rstrip(".") if "." in text else text).replace(".", ",")


def interval_result(start_text, end_text, now, countdown=False):
    start, start_clock = resolve_endpoint(start_text, now)
    end, end_clock = resolve_endpoint(end_text, now, upcoming=countdown)
    if start_clock is None and end_clock is None:
        difference = end - start
        text = f"{abs(difference.days)} ngày"
    else:
        current_clock = now.time().replace(second=0, microsecond=0)
        if start_clock is None:
            start_clock = current_clock if start_text == "hom nay" else time.min
        if end_clock is None:
            end_clock = current_clock if end_text == "hom nay" else time.min
        difference = datetime.combine(end, end_clock) - datetime.combine(start, start_clock)
        days, hours_and_minutes = divmod(abs(difference) // timedelta(minutes=1), 24 * 60)
        hours, minutes = divmod(hours_and_minutes, 60)
        text = f"{days} ngày {hours} giờ"
        if minutes:
            text += f" {minutes} phút"

    if countdown and difference < timedelta(0):
        text = "Đã qua " + text
    detail = f"{show_endpoint(start, start_clock)} → {show_endpoint(end, end_clock)}"
    return Result(text, detail)


def result_for(query, now):
    if len(query) > 160:
        return None
    query = normalize(query)
    try:
        return interpret(query, now)
    except (ValueError, OverflowError):
        return None


def interpret(query, now):
    today = now.date()
    match = re.fullmatch(fr"({NUMBER})\s*%\s*cua\s+({NUMBER})", query)
    if match:
        percent, base = (Decimal(value.replace(",", ".")) for value in match.groups())
        with localcontext() as context:
            context.prec = 2 * (18 + 8)
            value = show_decimal(base * percent / 100)
        return Result(value, "Tính phần trăm", "accessories-calculator")

    match = re.fullmatch(r"(?:con (?:bao nhieu|may) ngay (?:den|toi)|(?:bao nhieu|may) ngay nua (?:den|toi)) (.+)", query)
    if match:
        return interval_result("hom nay", match[1], now, countdown=True)

    match = re.fullmatch(r"(?:(?:bao nhieu|may) ngay )?tu (.+?) (?:den|toi) (.+?)(?: (?:la )?(?:bao nhieu|may) ngay)?", query)
    if match:
        return interval_result(match[1], match[2], now)

    match = re.fullmatch(r"(.+?) cach (.+?) (?:bao nhieu|may) ngay", query)
    if match:
        return interval_result(match[1], match[2], now)

    match = re.fullmatch(r"(.+?) (?:la |vao )?thu may", query)
    if match:
        day = resolve_date(match[1], today)
        return Result(WEEKDAYS[day.weekday()], show_endpoint(day))

    match = re.fullmatch(r"(.+?)\s*([+-])\s*([0-9]{1,7}) ngay", query)
    if match:
        start = resolve_date(match[1].strip(), today)
        offset = int(match[3]) if match[2] == "+" else -int(match[3])
        return date_result(start + timedelta(days=offset))

    match = re.fullmatch(r"([0-9]{1,7}) ngay (sau|truoc)(?: (.+))?", query)
    if match:
        start = resolve_date(match[3], today) if match[3] else today
        offset = int(match[1]) if match[2] == "sau" else -int(match[1])
        return date_result(start + timedelta(days=offset))

    match = re.fullmatch(r"(sau|truoc) ([0-9]{1,7}) ngay(?: nua)?", query)
    if match:
        offset = int(match[2]) if match[1] == "sau" else -int(match[2])
        return date_result(today + timedelta(days=offset))

    target = query.removesuffix(" la ngay may").removesuffix(" ngay may")
    if (
        target != query or target in RELATIVE_DAYS or re.fullmatch(WEEKDAY_PATTERN, target)
        or re.fullmatch(LUNAR_PATTERN, target.removeprefix("ngay "))
        or re.fullmatch(r"[0-9]{1,2}/[0-9]{1,2}", target)
    ):
        return date_result(resolve_date(target, today))
    if target.startswith("ngay ") or re.fullmatch(fr"{ISO_DATE}|[0-9]{{1,2}}/[0-9]{{1,2}}/[0-9]{{4}}", target):
        day = resolve_date(target, today)
        return Result(WEEKDAYS[day.weekday()], show_endpoint(day))
    return None


class QuickCalendar(dbus.service.Object):
    def __init__(self, bus):
        self.bus = bus
        self.results = {}
        super().__init__(dbus.service.BusName(SERVICE, bus=bus, do_not_queue=True), "/runner")

    @dbus.service.method(INTERFACE, in_signature="s", out_signature="a(sssida{sv})")
    def Match(self, query):
        result = result_for(query, datetime.now())
        if result is None:
            return []
        self.results[result.text] = None
        if len(self.results) > 32:
            self.results.pop(next(iter(self.results)))
        return [(result.text, result.text, result.icon, 100, 1.0, {"subtext": result.detail})]

    @dbus.service.method(INTERFACE, out_signature="a(sss)")
    def Actions(self):
        return []

    @dbus.service.method(INTERFACE, in_signature="ss", out_signature="")
    def Run(self, match_id, action_id):
        if not action_id and match_id in self.results:
            self.bus.call_blocking(
                "org.kde.klipper", "/klipper", "org.kde.klipper.klipper",
                "setClipboardContents", "s", (match_id,), timeout=2,
            )


if __name__ == "__main__":
    DBusGMainLoop(set_as_default=True)
    runner = QuickCalendar(dbus.SessionBus())
    GLib.MainLoop().run()
