#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Checked, version-specific transformations of upstream installer authoring.

Preserve upstream preprocessing instructions; never silently accept zero matches.
The resulting MSI is inspected independently through Windows Installer APIs.
"""
import argparse
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def replace(text, old, new, count):
    found = text.count(old)
    if found != count:
        raise ValueError(f'WiX authoring changed: expected {count} occurrences of {old!r}, found {found}')
    return text.replace(old, new)


def transform(folder, phase):
    folder = pathlib.Path(folder)
    policy = json.loads((ROOT / 'config/installer.json').read_text())
    path = folder / 'Nextcloud.wxs'
    text = path.read_text(encoding='utf-8-sig')
    if phase == 'before-conversion':
        changes = [
            ('Name="$(var.AppName)" Manufacturer=', 'Name="$(var.AppName) (Unofficial ARM64)" Manufacturer=', 1),
            ('Manufacturer="$(var.AppVendor)"', 'Manufacturer="' + policy['manufacturer'] + '"', 2),
            ('UpgradeCode="$(var.UpgradeCode)"', 'UpgradeCode="' + policy['upgradeCode'] + '"', 1),
            ('Key="Software\\$(var.AppVendor)\\$(var.AppName)"', 'Key="' + policy['installationRegistryKey'] + '"', 5),
            ('$(var.PlatformProgramFilesFolder)', 'ProgramFiles64Folder', 1),
            ('Win64="$(var.PlatformWin64)"', 'Win64="yes"', 4),
            ('<DirectoryRef Id="TARGETDIR">', '<DirectoryRef Id="INSTALLDIR">', 1),
            ('InstallerVersion="300"', 'InstallerVersion="500"', 1),
            ('<Property Id="SKIPAUTOUPDATE" Value="0"', '<Property Id="SKIPAUTOUPDATE" Value="1"', 1),
            ('<Directory Id="INSTALLDIR" Name="$(var.AppName)">', '<Directory Id="INSTALLDIR" Name="' + policy['installDirectory'] + '">', 1),
            ('AllowDowngrades="yes"', 'AllowSameVersionUpgrades="yes" DowngradeErrorMessage="A newer unofficial ARM64 build is installed."', 1),
        ]
        for old, new, count in changes:
            text = replace(text, old, new, count)
        legacy = r'<\?if \$\(var.LegacyUpgradeCode\) != "" \?>.*?<\?endif\?>'
        matches = list(re.finditer(legacy, text, re.S))
        if len(matches) != 1:
            raise ValueError('Legacy MSI replacement block changed')
        detection = ('<Upgrade Id="' + policy['officialUpgradeCode'] + '">\n'
                     '  <UpgradeVersion Property="NC_OFFICIAL_MSI_FOUND" Minimum="0.0.0" IncludeMinimum="yes" OnlyDetect="yes" />\n'
                     '</Upgrade>\n'
                     '<Condition Message="An official or legacy Nextcloud installation is present. Uninstall it explicitly before testing this unofficial build. Side-by-side installation is unsupported.">'
                     'Installed OR NOT (NC_OFFICIAL_MSI_FOUND OR NSIS_UNINSTALLEXE)</Condition>')
        text = text[:matches[0].start()] + detection + text[matches[0].end():]
        # This fork never invokes an official/legacy application's uninstaller.
        for pattern in [r'^\s*<SetProperty Id="ExecNsisUninstaller"[^\n]*\n',
                        r'^\s*<Custom Action="ExecNsisUninstaller"[^\n]*\n']:
            text, count = re.subn(pattern, '\n', text, flags=re.M)
            if count != 1:
                raise ValueError('Legacy uninstaller action shape changed')
        shell = folder / 'WinShellExt.wxs'
        shell_text = shell.read_text(encoding='utf-8-sig')
        # Exactly two upstream Explorer components use this architecture marker.
        shell.write_text(replace(shell_text, 'Win64="$(var.PlatformWin64)"', 'Win64="yes"', 2), newline='\n')
    else:
        # WiX converts the launch custom action to one of these references.
        matches = sum(text.count(x) for x in ('Wix4UtilCA_X86', 'Wix4UtilCA_X64', 'BinaryRef="WixCA"'))
        if matches != 1:
            raise ValueError('Unexpected WiX utility custom-action reference count')
        text = text.replace('Wix4UtilCA_X86', 'Wix4UtilCA_A64').replace('Wix4UtilCA_X64', 'Wix4UtilCA_A64').replace('BinaryRef="WixCA"', 'BinaryRef="Wix4UtilCA_A64"')
        if 'perUserOrMachine' in text or re.search(r'ALLUSERS"\s+Value="2"', text):
            raise ValueError('Installer scope changed upstream')
    path.write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder')
    parser.add_argument('phase', choices=['before-conversion', 'after-conversion'])
    args = parser.parse_args()
    transform(args.folder, args.phase)
