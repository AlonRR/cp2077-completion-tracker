"""The compile check's ssh options. Git's ssh takes 'NUL' for an ordinary file name and wrote the VM's address and key into a file
of that name in the current folder, which was this repo's (29 Dec 2026)."""

from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "sandbox_compile.ps1"


def test_no_known_hosts_file_is_written_into_the_current_folder():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "UserKnownHostsFile=$knownHosts" in text
    assert "$knownHosts = (Join-Path ([IO.Path]::GetTempPath())" in text
