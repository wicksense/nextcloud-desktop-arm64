# SPDX-License-Identifier: GPL-2.0-or-later
"""Guard the candidate's mandatory gates and signing permission boundary."""
import pathlib
import ntpath
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class CandidateWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = (ROOT / '.github/workflows/build-arm64.yml').read_text()
        # Extract top-level jobs only; actionlint separately validates YAML and
        # expressions. No YAML package is needed on the portable test runner.
        blocks = re.split(r'^  ([A-Za-z][A-Za-z0-9_-]*):\n',
                          self.workflow.split('\njobs:\n', 1)[1], flags=re.M)
        self.jobs = dict(zip(blocks[1::2], blocks[2::2]))

    def test_native_candidate_cannot_skip_cache_or_required_stages(self):
        build = self.jobs['build']
        self.assertIn('runs-on: windows-11-arm', build)
        self.assertNotIn('source_only', self.workflow)
        self.assertNotIn('-SourceOnly', build)
        self.assertNotIn('continue-on-error', self.workflow)
        self.assertNotIn('-Phase Compile', build)
        self.assertIn('-CacheDir "$env:RUNNER_TEMP/bc" -Phase All', build)
        restore = build.index('run: python scripts/dependency-cache.py restore')
        candidate = build.index('      - name: Compile, test, package and verify')
        self.assertLess(restore, candidate)
        # Cache restore must be unconditional and fail on errors, with the token
        # scoped to that step rather than exposed to application compilation.
        restore_step = build[build.rfind('      - name:', 0, restore):candidate]
        self.assertNotIn('if:', restore_step)
        self.assertIn('GH_TOKEN: ${{ github.token }}', restore_step)
        candidate_step = build[candidate:build.index('      - name:', candidate + 1)]
        self.assertNotIn('GH_TOKEN', candidate_step)

    def test_no_workspace_transfer_is_required_for_candidate(self):
        self.assertEqual(set(self.jobs), {'build', 'attest'})
        for removed in ('checkpoint.py', 'compiled-arm64.tar.gz', 'sealed-compiled-checkpoint'):
            self.assertNotIn(removed, self.workflow)
        self.assertNotIn('actions/download-artifact', self.jobs['build'])

    def test_final_upload_and_attestation_require_success(self):
        build = self.jobs['build']
        upload = build.index('      - name: Upload verified installer')
        diagnostic = build.index('      - name: Retain MSI', upload)
        verified_step = build[upload:diagnostic]
        # No always()/failure() condition may bypass the All-phase success gate.
        self.assertNotIn('if:', verified_step)
        self.assertIn('path: ${{ runner.temp }}/nc/verified-build.zip', verified_step)
        self.assertIn('if-no-files-found: error', verified_step)
        attest = self.jobs['attest']
        self.assertIn('needs: build', attest)
        self.assertNotIn('always()', attest)
        self.assertIn("github.ref == 'refs/heads/main'", attest)
        self.assertIn('subject-path: verified/verified-build.zip', attest)
        self.assertIn('name: native-arm64-installer', attest)

    def test_oidc_and_write_permissions_stay_outside_compiler(self):
        build = self.jobs['build']
        self.assertIn('contents: read', build)
        self.assertIn('actions: read', build)
        self.assertNotIn(': write', build)
        self.assertNotIn('id-token:', build)
        self.assertIn('id-token: write', self.jobs['attest'])
        self.assertIn('attestations: write', self.jobs['attest'])
        for line in self.workflow.splitlines():
            if 'uses: actions/' in line:
                self.assertRegex(line, r'uses: actions/[A-Za-z0-9_-]+@[a-f0-9]{40}(?:\s|$)')

    def test_all_phase_keeps_every_stage_and_fails_closed(self):
        script = (ROOT / 'scripts/build-arm64.ps1').read_text()
        self.assertIn("@('InstallToStage','UpstreamTests','Package','Verify','Evidence')", script)
        self.assertIn('& "$PSScriptRoot/run-build-stage.ps1" -WorkDir $WorkDir -Stage $stage', script)
        self.assertIn('-RequireCache:([bool]$CacheDir -and !$SourceOnly)', script)
        dependencies = (ROOT / 'scripts/dependencies.ps1').read_text()
        self.assertIn("$args += '--only-binarycaching'", dependencies)
        stages = (ROOT / 'scripts/run-build-stage.ps1').read_text()
        self.assertIn('throw $ctestFailure', stages)
        self.assertIn("throw 'Upstream test gate has not passed.'", stages)
        self.assertIn('make-evidence.py', stages)

    def test_all_initializes_toolchain_once_and_stages_restore_environment(self):
        build = (ROOT / 'scripts/build-arm64.ps1').read_text()
        stages = (ROOT / 'scripts/run-build-stage.ps1').read_text()
        self.assertEqual(build.count('    Enter-NativeToolchain'), 1)
        self.assertIn('-Stage $stage -ReuseToolchain', build)
        self.assertIn('} else { Enter-NativeToolchain }', stages)
        self.assertIn('Get-ToolchainIdentity | ConvertTo-Json', stages)
        self.assertIn('--compare-toolchains', stages)
        self.assertIn("::ProcessArchitecture -ne 'Arm64'", stages)
        self.assertIn("$env:VSCMD_ARG_TGT_ARCH -ne 'arm64'", stages)
        self.assertIn('HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)', stages)
        self.assertIn("$savedEnvironment = [Environment]::GetEnvironmentVariables('Process')", stages)
        self.assertIn('if (!$savedEnvironment.Contains($key))', stages)
        self.assertIn('[Environment]::SetEnvironmentVariable($key, $savedEnvironment[$key]', stages)
        self.assertIn("@('PATH','INCLUDE','LIB','LIBPATH')", stages)
        self.assertNotIn('ConvertTo-Json $savedEnvironment', stages)

    def test_environment_probe_never_compiles_application_or_restores_checkpoint(self):
        workflow = (ROOT / '.github/workflows/diagnose-test.yml').read_text()
        probe = workflow.split('      - name: Validate repeated native toolchain', 1)[1].split('      - name:', 1)[0]
        self.assertIn('test-stage-environment.ps1 -Native', probe)
        self.assertNotIn('GH_TOKEN', probe)
        test = (ROOT / 'scripts/test-stage-environment.ps1').read_text()
        self.assertIn('Copy-Item "$PSScriptRoot/run-build-stage.ps1"', test)
        self.assertIn('Assert-ProbeEnvironment $ready', test)
        self.assertIn('Assert-ProbeEnvironment $initial', test)
        self.assertIn('Changed compiler identity was not rejected.', test)
        self.assertNotIn("'--build',\"$WorkDir/client-build", test)
        self.assertIn('test-compiler-configuration.ps1', test)
        compiler = (ROOT / 'scripts/test-compiler-configuration.ps1').read_text()
        self.assertIn('compiler-probe-pe.json', compiler)
        self.assertNotIn('checkpoint.py', test)

    def test_fixture_normalizes_path_before_writing_compilation_metadata(self):
        probe = (ROOT / 'scripts/test-stage-environment.ps1').read_text()
        normalized = probe.index('$fixture = [IO.Path]::GetFullPath("$WorkDir/fixture")')
        metadata = probe.index('$metadata = @{ workPath = $fixture;')
        self.assertLess(normalized, metadata)
        self.assertIn("$fixture.Replace('\\','/')", probe)
        expected = r'D:\a\_temp\nc\fixture'
        for base in (r'D:\a\_temp\nc', 'D:/a/_temp/nc', r'D:\a/_temp\nc'):
            self.assertEqual(ntpath.normpath(base + '/fixture'), expected)
        self.assertNotEqual(r'D:\a\_temp\nc/fixture', expected)

    def test_compilation_identity_keeps_all_fields_and_digest_guards(self):
        stage = (ROOT / 'scripts/run-build-stage.ps1').read_text()
        for name in ('workPath', 'compilationInputsHash', 'patchesSha256',
                     'vcToolsVersion', 'windowsSdkVersion', 'imageVersion'):
            self.assertIn("{ '" + name + "' }", stage)
        self.assertIn('$compilation.toolchainIdentitySha256', stage)
        self.assertIn('$compilation.dependencyRestoreSha256', stage)
        self.assertIn('Get-ToolchainIdentity | ConvertTo-Json', stage)
        self.assertIn('--compare-toolchains', stage)
        self.assertIn('Run-local compilation identity mismatch:', stage)
        self.assertIn('not an archived workspace', stage)
        self.assertNotIn('checkpoint.py', stage)

    def test_cfg_is_linked_for_executable_shared_and_module_targets(self):
        build = (ROOT / 'scripts/build-arm64.ps1').read_text()
        for family in ('EXE', 'SHARED', 'MODULE'):
            self.assertIn('-DCMAKE_' + family + '_LINKER_FLAGS_INIT=/guard:cf', build)
        self.assertIn('-DCMAKE_C_FLAGS_INIT=/guard:cf', build)
        self.assertIn('-DCMAKE_CXX_FLAGS_INIT=/guard:cf', build)
        self.assertNotRegex(build, r'-DCMAKE_(?:C|CXX|EXE_LINKER|SHARED_LINKER|MODULE_LINKER)_FLAGS=')

    def test_translation_presence_and_package_identity_are_mandatory(self):
        package = (ROOT / 'scripts/package.ps1').read_text()
        verify = (ROOT / 'scripts/verify-build.ps1').read_text()
        helper = (ROOT / 'scripts/deploy-qt-translations.ps1').read_text()
        self.assertLess(package.index('windeployqt.exe'), package.index('deploy-qt-translations.ps1'))
        self.assertIn('translations/qtbase_de.qm', verify)
        self.assertIn('deploy-qt-translations.ps1" -WorkDir $WorkDir -Verify', verify)
        self.assertIn('deps/arm64-native/translations/Qt6', helper)
        self.assertIn("-Filter 'qtbase_*.qm'", helper)
        self.assertIn('Qt translation deployment receipt mismatch.', helper)
        self.assertIn('Assert-QtCatalog $merged', helper)
        self.assertIn('-Algorithm SHA256', helper)
        self.assertNotIn('Invoke-WebRequest', helper)

    def test_installer_isolation_remains_enabled_in_same_job(self):
        script = (ROOT / 'scripts/verify-build.ps1').read_text()
        self.assertIn('Move-Item "$WorkDir/deps" "$WorkDir/deps-unavailable-during-smoke"', script)
        self.assertIn('$env:PATH = "$env:SystemRoot/System32;$env:SystemRoot"', script)
        self.assertIn("@('QT_PLUGIN_PATH','QML_IMPORT_PATH','QML2_IMPORT_PATH')", script)
        self.assertIn('Remove-Item "Env:$key"', script)
        self.assertIn('if ($installAttempted) { Invoke-Msi', script)


if __name__ == '__main__':
    unittest.main()
