#!/usr/bin/env python3
"""Skapar mappen ios/Generated ur Android-appen, så att iPhone-appen får samma texter, orter, färger och ikon.

  python3 gen_ios.py [--repo ÄGARE/REPO] [--build NUMMER]

Läser:
  android/app/src/main/res/values*/strings.xml  → Generated/Resources/<språk>.lproj/Localizable.strings(dict)
  ios/ios_strings.py                             → iPhone-texter (App Store i stället för Google Play m.m.)
  android/.../ui/CityNames.kt, OperaViewModel.kt → Generated/Resources/cities.json (ortnamn och sökalias)
  android/.../ui/Theme.kt                        → Generated/AppTheme.swift (färger för ljust och mörkt läge)
  android/app/build.gradle.kts, values/launcher.xml → Generated/Config.xcconfig (bundle-id, datafil, namn på hemskärmen)
  ios/AppIcon.png                                → Generated/Assets.xcassets (appikonen, 1024×1024 utan genomskinlighet)
"""
import argparse
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = os.path.join(ROOT, "android", "app", "src", "main", "res")
KT = os.path.join(ROOT, "android", "app", "src", "main", "java", "se", "operaappen", "app")
OUT = os.path.join(HERE, "Generated")

sys.path.insert(0, HERE)
from ios_strings import IOS, IOS_KEYS, IOS_LOCATION_USAGE, IOS_UNLOCK, IOS_UNLOCK_KEYS, IOS_WELCOME  # noqa: E402

# Android-mapp → iOS-språk. values-no är en kopia av bokmål och behövs inte (iOS använder nb).
FOLDERS = {"values": "en"}
SKIP = {"values-no", "values-night"}


def android_text(s):
    """Avkodar Androids escape-tecken och gör om formatkoder till iOS-stil (%1$s → %1$@)."""
    s = s or ""
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
    s = re.sub(r"\\(['\"@?])", r"\1", s)
    s = s.replace("\\n", "\n").replace("\\t", "\t")
    s = re.sub(r"%(\d+\$)?s", lambda m: "%" + (m.group(1) or "") + "@", s)
    return s


def strings_escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def read_strings(path):
    tree = ET.parse(path)
    strings, plurals = {}, {}
    for el in tree.getroot():
        name = el.get("name")
        if el.tag == "string":
            strings[name] = android_text("".join(el.itertext()))
        elif el.tag == "plurals":
            plurals[name] = {item.get("quantity"): android_text("".join(item.itertext())) for item in el}
    return strings, plurals


# "i Google Play" → "i App Store" med rätt grammatik per språk
WELCOME_STORE = {
    "en": ("in Google Play", "in the App Store"), "de": ("bei Google Play", "im App Store"),
    "es": ("en Google Play", "en el App Store"), "pt": ("no Google Play", "na App Store"),
    "fr": ("sur Google Play", "sur l'App Store"), "it": ("su Google Play", "sull'App Store"),
    "nl": ("in Google Play", "in de App Store"), "fi": ("Google Playssa", "App Storessa"),
    "hu": ("a Google Playen", "az App Store-ban"), "tr": ("Google Play'de", "App Store'da"),
}


def ios_welcome(text, lang):
    a, b = WELCOME_STORE.get(lang, ("Google Play", "App Store"))
    return text.replace(a, b).replace("Google Play", "App Store")


def write_plurals(path, plurals):
    def esc(s):
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">',
             '<plist version="1.0">', "<dict>"]
    for name, forms in sorted(plurals.items()):
        lines += [f"\t<key>{name}</key>", "\t<dict>",
                  "\t\t<key>NSStringLocalizedFormatKey</key>", "\t\t<string>%#@n@</string>",
                  "\t\t<key>n</key>", "\t\t<dict>",
                  "\t\t\t<key>NSStringFormatSpecTypeKey</key>", "\t\t\t<string>NSStringPluralRuleType</string>",
                  "\t\t\t<key>NSStringFormatValueTypeKey</key>", "\t\t\t<string>d</string>"]
        for q in ("zero", "one", "two", "few", "many", "other"):
            if q in forms:
                lines += [f"\t\t\t<key>{q}</key>", f"\t\t\t<string>{esc(forms[q])}</string>"]
        lines += ["\t\t</dict>", "\t</dict>"]
    lines += ["</dict>", "</plist>", ""]
    open(path, "w", encoding="utf-8").write("\n".join(lines))


def gen_strings():
    langs = []
    for folder in sorted(os.listdir(RES)):
        if not folder.startswith("values") or folder in SKIP:
            continue
        path = os.path.join(RES, folder, "strings.xml")
        if not os.path.exists(path):
            continue
        lang = FOLDERS.get(folder, folder[len("values-"):])
        strings, plurals = read_strings(path)
        # Flikar, karta, sparade, påminnelser och widget (gen_strings_features.py)
        feat = os.path.join(RES, folder, "strings_features.xml")
        if os.path.exists(feat):
            strings.update(read_strings(feat)[0])
        # Bruksanvisningen (gen_strings_guide.py)
        guide = os.path.join(RES, folder, "strings_guide.xml")
        if os.path.exists(guide):
            strings.update(read_strings(guide)[0])
        if "welcome_text" in strings:
            strings["welcome_text"] = ios_welcome(strings["welcome_text"], lang)
            # Två dygns provperiod på iPhone (se ios_strings.py)
            if lang in IOS_WELCOME:
                strings["welcome_text"] = IOS_WELCOME[lang].format(app=strings["app_name"])
        extra = IOS.get(lang) or IOS["en"]
        strings.update(zip(IOS_KEYS, extra))
        strings.update(zip(IOS_UNLOCK_KEYS, IOS_UNLOCK.get(lang) or IOS_UNLOCK["en"]))
        for k, v in strings.items():
            assert "Google" not in v or k in ("about_text", "coverage_note", "unreachable_note"), (lang, k, v)
        d = os.path.join(OUT, "Resources", f"{lang}.lproj")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "Localizable.strings"), "w", encoding="utf-8") as f:
            for k in sorted(strings):
                f.write(f'"{k}" = "{strings_escape(strings[k])}";\n')
        write_plurals(os.path.join(d, "Localizable.stringsdict"), plurals)
        usage = IOS_LOCATION_USAGE.get(lang) or IOS_LOCATION_USAGE["en"]
        with open(os.path.join(d, "InfoPlist.strings"), "w", encoding="utf-8") as f:
            f.write(f'"NSLocationWhenInUseUsageDescription" = "{strings_escape(usage)}";\n')
        langs.append(lang)
    return langs


def kotlin_literals(block):
    """Alla strängar i ett Kotlin-block; "a" +\\n "b" slås ihop till en sträng."""
    block = re.sub(r"^\s*//.*$", "", block, flags=re.M)
    block = re.sub(r'"\s*\+\s*"', "", block)
    return [bytes(m, "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8")
            if "\\u" in m else m for m in re.findall(r'"((?:[^"\\]|\\.)*)"', block)]


def kotlin_list(path, name):
    src = open(path, encoding="utf-8").read()
    m = re.search(r"private val " + name + r" = listOf\((.*?)\n\)", src, re.S)
    if not m:
        sys.exit(f"Hittade inte {name} i {path}")
    return kotlin_literals(m.group(1))


def gen_cities():
    raw = kotlin_list(os.path.join(KT, "ui", "CityNames.kt"), "RAW")
    aliases = kotlin_list(os.path.join(KT, "ui", "OperaViewModel.kt"), "CITY_ALIASES")
    cities = [line.split("|") for line in raw]
    d = os.path.join(OUT, "Resources")
    os.makedirs(d, exist_ok=True)
    json.dump({"cities": cities, "aliases": aliases}, open(os.path.join(d, "cities.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    return len(cities), len(aliases)


ROLES = ["primary", "onPrimary", "primaryContainer", "onPrimaryContainer", "secondary", "onSecondary",
         "secondaryContainer", "onSecondaryContainer", "tertiaryContainer", "onTertiaryContainer", "background",
         "surfaceVariant", "surfaceContainer", "surfaceContainerHigh"]


def gen_theme():
    src = open(os.path.join(KT, "ui", "Theme.kt"), encoding="utf-8").read()
    consts = {k: v[2:] for k, v in re.findall(r"private val (\w+) = Color\((0x[0-9A-Fa-f]{8})\)", src)}

    def scheme(fn):
        m = re.search(fn + r"\((.*?)\n\)", src, re.S)
        out = {}
        for role, val in re.findall(r"(\w+) = (Color\(0x[0-9A-Fa-f]{8}\)|\w+)", m.group(1)):
            hexv = val[8:16] if val.startswith("Color(") else consts.get(val)
            if hexv:
                out[role] = hexv[2:].upper()
        return out

    light, dark = scheme("lightColorScheme"), scheme("darkColorScheme")
    lines = ["// Genererad av gen_ios.py ur Android-appens Theme.kt – ändra inte här.", "import SwiftUI", "",
             "extension Color {"]
    for r in ROLES:
        if r in light and r in dark:
            name = "app" + r[0].upper() + r[1:]
            lines.append(f"    static let {name} = Color(light: 0x{light[r]}, dark: 0x{dark[r]})")
    # Rubrikraden: mörk färg i båda lägena så att vit text syns
    lines.append(f"    static let appBar = Color(light: 0x{light['primary']}, dark: 0x{dark['primaryContainer']})")
    lines += ["}", ""]
    open(os.path.join(OUT, "AppTheme.swift"), "w", encoding="utf-8").write("\n".join(lines))


def gen_config(repo, build):
    gradle = open(os.path.join(ROOT, "android", "app", "build.gradle.kts"), encoding="utf-8").read()
    app_id = re.search(r'applicationId = "([^"]+)"', gradle).group(1)
    url = re.search(r'\?: "(https://[^"]+)"', gradle).group(1)
    if repo:
        url = f"https://raw.githubusercontent.com/{repo}/main/data/forestallningar.json"
    if "DITT-GITHUB-NAMN" in url:
        print("Varning: datafilens adress är inte ifylld; ange --repo ÄGARE/REPO", file=sys.stderr)
    strings, _ = read_strings(os.path.join(RES, "values", "strings.xml"))
    # Kort namn under ikonen på hemskärmen, samma som i Android-appen (launcher.xml)
    launcher = os.path.join(RES, "values", "launcher.xml")
    short = read_strings(launcher)[0].get("launcher_name") if os.path.exists(launcher) else None
    # Bundle-id får inte innehålla understreck
    bundle = re.sub(r"[^A-Za-z0-9.-]", "-", app_id)
    lines = ["// Genererad av gen_ios.py – ändra inte här.",
             f"APP_DISPLAY_NAME = {short or strings['app_name']}",
             f"PRODUCT_BUNDLE_IDENTIFIER = {bundle}",
             f"WIDGET_BUNDLE_IDENTIFIER = {bundle}.widget",
             # "//" inleder en kommentar i xcconfig, därav $()
             "DATA_URL = " + url.replace("//", "/$()/"),
             f"CURRENT_PROJECT_VERSION = {build}", ""]
    open(os.path.join(OUT, "Config.xcconfig"), "w", encoding="utf-8").write("\n".join(lines))
    return strings["app_name"], bundle, url


def gen_icon():
    src = os.path.join(HERE, "AppIcon.png")
    d = os.path.join(OUT, "Assets.xcassets", "AppIcon.appiconset")
    os.makedirs(d, exist_ok=True)
    shutil.copy(src, os.path.join(d, "AppIcon.png"))
    json.dump({"images": [{"filename": "AppIcon.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}],
               "info": {"author": "xcode", "version": 1}}, open(os.path.join(d, "Contents.json"), "w"), indent=2)
    json.dump({"info": {"author": "xcode", "version": 1}},
              open(os.path.join(OUT, "Assets.xcassets", "Contents.json"), "w"), indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", help="GitHub-repot med datafilen, t.ex. Stalbin/european-opera-performances")
    ap.add_argument("--build", default="1", help="byggnummer (CFBundleVersion)")
    a = ap.parse_args()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    langs = gen_strings()
    n_cities, n_alias = gen_cities()
    gen_theme()
    name, bundle, url = gen_config(a.repo, a.build)
    gen_icon()
    print(f"ok: {name} ({bundle}), {len(langs)} språk, {n_cities} orter, {n_alias} aliasgrupper\n    data: {url}")


if __name__ == "__main__":
    main()
