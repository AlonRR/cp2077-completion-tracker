"""One release version: the plugin's RED4ext semver and the Nexus page's Version field agree.

The page (docs/nexus-page.md) is what the upload copies, and RED4ext logs the plugin's semver at load, so a mismatch
shows a player one version on Nexus and another in their log.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = "1.2.0"


def plugin_semver():
    text = (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8")
    m = re.search(r"aInfo->version\s*=\s*RED4EXT_V1_SEMVER\((\d+),\s*(\d+),\s*(\d+)\)", text)
    assert m, "Main.cpp sets no RED4EXT_V1_SEMVER version"
    return ".".join(m.groups())


def page_version():
    text = (ROOT / "docs" / "nexus-page.md").read_text(encoding="utf-8")
    m = re.search(r"^- \*\*Version:\*\* (\d+\.\d+\.\d+) \(the plugin reports (\d+\.\d+\.\d+) to RED4ext\)", text, re.M)
    assert m, "docs/nexus-page.md has no Version field"
    return m.groups()


def test_the_plugin_reports_the_release_version():
    assert plugin_semver() == RELEASE


def test_the_nexus_page_names_the_release_version():
    assert page_version() == (RELEASE, RELEASE)
