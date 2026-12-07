#!/usr/bin/env python3
"""Deterministic TG VOX re-branding script executed during autonomous upstream sync."""
import json
import re
import xml.sax.saxutils as xmlutils
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / ".github" / "tgvox-config.json"


def escape_kt(val: str) -> str:
    return val.replace("\\", "\\\\").replace('"', '\\"')


def escape_xml(val: str) -> str:
    return xmlutils.escape(val, {'"': "&quot;", "'": "&apos;"})


def patch_gradle(cfg: dict) -> None:
    app_id = cfg["applicationId"]
    app_name = cfg["appName"].replace('"', '\\"')
    for rel in ("androidApp/build.gradle.kts", "app/build.gradle.kts", "composeApp/build.gradle.kts"):
        p = ROOT / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        orig = text
        text = re.sub(
            r'(applicationId\s*=\s*System\.getenv\([^)]+\)\s*\?:\s*)"[^"]+"',
            rf'\1"{app_id}"',
            text,
        )
        if text == orig:
            text = re.sub(r'(applicationId\s*=\s*)"[^"]+"', rf'\1"{app_id}"', text)
        text = re.sub(r'(manifestPlaceholders\["appLabel"\]\s*=\s*)"[^"]+"', rf'\1"{app_name}"', text)
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {rel}")


def patch_strings(cfg: dict) -> None:
    app_name = cfg["appName"]
    dev_name = cfg["developerName"]
    esc_app = escape_xml(app_name)
    primary_candidates = {
        (ROOT / "shared/src/commonMain/composeResources/values/strings.xml").resolve(),
        (ROOT / "androidApp/src/main/res/values/strings.xml").resolve(),
        (ROOT / "app/src/main/res/values/strings.xml").resolve(),
    }
    all_string_files: list[Path] = []
    for base_rel in (
        "shared/src/commonMain/composeResources",
        "androidApp/src/main/res",
        "app/src/main/res",
        "composeApp/src/commonMain/composeResources",
    ):
        base = ROOT / base_rel
        if base.exists():
            all_string_files.extend(sorted(base.glob("values*/strings.xml")))

    replacements = [
        ("app_name", app_name),
        ("credits_creator", f"Creator of {app_name}"),
        ("credits_creator_section", "Developer"),
        ("credits_license_desc", f"{app_name} by {dev_name} · Licensed under GPL-3.0"),
        ("account_menu_license", f"GPL-3.0 {dev_name}"),
        ("equalizer_usage_warning", f"{app_name} assumes no responsibility for your use of MetroEQ."),
        ("settings_check_releases_summary", f"Check GitHub for a newer {app_name} release"),
        ("crash_imminent_title", f"{app_name} is about to crash"),
        ("discord_error_gateway_configuration", f"Discord rejected the connection configuration. Update {app_name} before trying again."),
        ("appearance_app_icon_credit", f"Custom {app_name} icons by {dev_name}"),
        ("app_icon_metromallow", f"{app_name} Glow"),
    ]
    for p in all_string_files:
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        orig = text
        is_primary = p.resolve() in primary_candidates
        if is_primary:
            for key, val in replacements:
                esc = escape_xml(val)
                text = re.sub(
                    rf'(<string\s+name=["\']{key}["\'][^>]*>)[\s\S]*?(</string>)',
                    lambda m, e=esc: f"{m.group(1)}{e}{m.group(2)}",
                    text,
                )

        def _scrub_tag(m: re.Match) -> str:
            open_tag, body, close_tag = m.group(1), m.group(2), m.group(3)
            if 'name="backup_filename_prefix"' in open_tag or "name='backup_filename_prefix'" in open_tag:
                return m.group(0)
            new_body = re.sub(
                r'(\\[nt]|(?<![A-Za-z/]))Metro[Ll]ist(?:-KMP)?(?!Group)',
                lambda mm, e=esc_app: f"{mm.group(1)}{e}",
                body,
            )
            return f"{open_tag}{new_body}{close_tag}"

        text = re.sub(r'(<string\s+[^>]*>)([\s\S]*?)(</string>)', _scrub_tag, text)
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")


def patch_manifest(cfg: dict) -> None:
    for rel in ("androidApp/src/main/AndroidManifest.xml", "app/src/main/AndroidManifest.xml"):
        p = ROOT / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        orig = text
        text = re.sub(r'android:icon="[^"]*"', 'android:icon="@mipmap/ic_launcher"', text)
        text = re.sub(r'android:roundIcon="[^"]*"', 'android:roundIcon="@mipmap/ic_launcher_round"', text)
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {rel}")


def patch_icon_utils(cfg: dict) -> None:
    for p in ROOT.rglob("IconUtils.kt"):
        text = p.read_text(encoding="utf-8")
        orig = text
        text = re.sub(
            r'previewRes\s*=\s*R\.drawable\.[A-Za-z0-9_]+',
            'previewRes = R.drawable.tgvox_app_icon_full',
            text,
        )
        text = re.sub(
            r'\n[ \t]*previewBackgroundRes\s*=\s*R\.drawable\.[A-Za-z0-9_]+,?',
            '',
            text,
        )
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")


def patch_about(cfg: dict) -> None:
    dev = escape_kt(cfg["developerName"])
    gh = escape_kt(cfg["developerGithub"])
    repo = escape_kt(cfg["forkRepo"])
    branch = escape_kt(cfg.get("forkBranch") or "main")
    solo = bool(cfg.get("soloDeveloperMode", True))
    avatar_rev = re.sub(r"[^a-zA-Z0-9_-]", "", str(cfg.get("avatarRevision") or ""))
    for p in ROOT.rglob("AboutContent.kt"):
        text = p.read_text(encoding="utf-8")
        orig = text
        if avatar_rev:
            text = re.sub(
                r'githubHandle\?\.let\s*\{\s*"https://github\.com/\$it\.png(?:\?v=[^"]*)?"\s*\}',
                f'githubHandle?.let {{ "https://github.com/$it.png?v={avatar_rev}" }}',
                text,
            )
        new_lead = (
            'val lead: AboutContributor =\n'
            '        AboutContributor(\n'
            f'            name = "{dev}",\n'
            '            role = AboutContributorRole.CREATOR,\n'
            f'            githubHandle = "{gh}",\n'
            '            avatarShape = AboutAvatarShape.COOKIE_9_SIDED,\n'
            '        )\n'
        )
        text = re.sub(r'val lead:\s*AboutContributor\s*=[\s\S]*?(?=\n[ \t]*val leads:)', new_lead, text)
        if solo:
            text = re.sub(r'val leads:\s*List<AboutContributor>\s*=[\s\S]*?(?=\n[ \t]*val collaborators:)', 'val leads: List<AboutContributor> = emptyList()\n', text)
            text = re.sub(r'val collaborators:\s*List<AboutContributor>\s*=[\s\S]*?(?=\n[ \t]*val all:)', 'val collaborators: List<AboutContributor> = emptyList()\n', text)
            text = re.sub(
                r'val aboutCommunityLinks:\s*List<AboutCommunityLink>\s*=[\s\S]*?(?=\n[ \t]*val aboutLicenseLink:)',
                f'val aboutCommunityLinks: List<AboutCommunityLink> =\n    listOf(\n        AboutCommunityLink(AboutCommunityLinkKind.REPOSITORY, "https://github.com/{repo}"),\n    )\n',
                text,
            )
        text = text.replace("MetrolistGroup/Metrolist", repo)
        text = re.sub(r'(AboutCommunityLink\(AboutCommunityLinkKind\.LICENSE,\s*)"https://github\.com/[^"]+"', rf'\1"https://github.com/{repo}/blob/{branch}/LICENSE"', text)
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")

    decorated_header = """// TGVOX_ABOUT_DECOR_V1
@Composable
private fun AppHeaderCard(
    logo: Painter,
    appName: String,
    version: String,
    architecture: String,
    isDebug: Boolean,
    colorScheme: ColorScheme,
    onLogoClick: () -> Unit,
) {
    Card(
        shape = RoundedCornerShape(28.dp),
        border = BorderStroke(1.dp, colorScheme.primary.copy(alpha = 0.28f)),
        colors = CardDefaults.cardColors(containerColor = colorScheme.surfaceContainer),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            modifier =
                Modifier
                    .fillMaxWidth()
                    .background(
                        Brush.verticalGradient(
                            listOf(
                                colorScheme.primary.copy(alpha = 0.14f),
                                Color.Transparent,
                            ),
                        ),
                    ).logoStripes(logo, colorScheme.primary.copy(alpha = 0.08f))
                    .padding(horizontal = 24.dp, vertical = 26.dp),
        ) {
            Surface(
                shape = CircleShape,
                color = colorScheme.primary.copy(alpha = 0.14f),
                border = BorderStroke(1.dp, colorScheme.primary.copy(alpha = 0.35f)),
            ) {
                Text(
                    text = "SIGNATURE EDITION",
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.SemiBold,
                    letterSpacing = 1.4.sp,
                    color = colorScheme.primary,
                    maxLines = 1,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 5.dp),
                )
            }

            Spacer(Modifier.height(16.dp))

            Box(
                contentAlignment = Alignment.Center,
                modifier =
                    Modifier
                        .size(124.dp)
                        .background(
                            Brush.radialGradient(
                                listOf(
                                    colorScheme.primary.copy(alpha = 0.28f),
                                    Color.Transparent,
                                ),
                            ),
                            shape = CircleShape,
                        ),
            ) {
                Surface(
                    onClick = onLogoClick,
                    shape = CircleShape,
                    color = colorScheme.primaryContainer,
                    border = BorderStroke(1.5.dp, colorScheme.primary.copy(alpha = 0.45f)),
                    tonalElevation = 6.dp,
                    shadowElevation = 8.dp,
                    modifier = Modifier.size(104.dp),
                ) {
                    Image(
                        painter = logo,
                        contentDescription = stringResource(Res.string.app_name),
                        colorFilter = ColorFilter.tint(colorScheme.onPrimaryContainer, BlendMode.SrcIn),
                        modifier = Modifier.padding(16.dp),
                    )
                }
            }

            Spacer(Modifier.height(14.dp))

            Text(
                text = appName.ifBlank { stringResource(Res.string.app_name) },
                style = MaterialTheme.typography.headlineLarge,
                fontWeight = FontWeight.Bold,
                color = colorScheme.onSurface,
                textAlign = TextAlign.Center,
            )

            Spacer(Modifier.height(12.dp))

            FlowRow(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                InfoBadge(
                    version,
                    colorScheme.surfaceContainerHighest,
                    colorScheme.onSurfaceVariant,
                )
                InfoBadge(architecture, colorScheme.surfaceContainerHighest, colorScheme.onSurfaceVariant)
                InfoBadge(
                    stringResource(if (isDebug) Res.string.build_type_debug else Res.string.build_type_release),
                    colorScheme.secondaryContainer,
                    colorScheme.onSecondaryContainer,
                )
            }

            Spacer(Modifier.height(18.dp))

            HorizontalDivider(color = colorScheme.outlineVariant.copy(alpha = 0.45f))

            Spacer(Modifier.height(14.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                TgVoxAboutMetric(
                    label = "INTRO",
                    value = "OLED 120Hz",
                    colorScheme = colorScheme,
                    modifier = Modifier.weight(1f),
                )
                TgVoxAboutMetric(
                    label = "ENGINE",
                    value = "KMP Audio",
                    colorScheme = colorScheme,
                    modifier = Modifier.weight(1f),
                )
                TgVoxAboutMetric(
                    label = "UPDATES",
                    value = "OTA Ready",
                    colorScheme = colorScheme,
                    modifier = Modifier.weight(1f),
                )
            }
        }
    }
}

@Composable
private fun TgVoxAboutMetric(
    label: String,
    value: String,
    colorScheme: ColorScheme,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(16.dp),
        color = colorScheme.surfaceContainerLow.copy(alpha = 0.85f),
        border = BorderStroke(1.dp, colorScheme.outlineVariant.copy(alpha = 0.35f)),
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(3.dp),
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 10.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Box(
                    modifier =
                        Modifier
                            .size(5.dp)
                            .background(colorScheme.primary, CircleShape),
                )
                Text(
                    text = label,
                    style = MaterialTheme.typography.labelSmall,
                    fontWeight = FontWeight.SemiBold,
                    letterSpacing = 0.9.sp,
                    color = colorScheme.primary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Text(
                text = value,
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.Medium,
                color = colorScheme.onSurface,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}
"""
    about_imports = [
        "import androidx.compose.foundation.BorderStroke",
        "import androidx.compose.foundation.background",
        "import androidx.compose.foundation.layout.Box",
        "import androidx.compose.foundation.layout.width",
        "import androidx.compose.foundation.shape.CircleShape",
        "import androidx.compose.material3.HorizontalDivider",
        "import androidx.compose.ui.graphics.Brush",
        "import androidx.compose.ui.unit.sp",
    ]
    for p in ROOT.rglob("AboutScreen.kt"):
        text = p.read_text(encoding="utf-8")
        orig = text
        text = text.replace("MetrolistGroup/Metrolist", repo)
        text = re.sub(r'"https://metrolist\.app/?[^"]*"', f'"https://github.com/{repo}"', text)
        text = re.sub(r'"Metrolist"', f'"{dev}"', text)
        if solo:
            if "AboutContributors.leads.isNotEmpty()" not in text:
                text = re.sub(
                    r'([ \t]*)CollaboratorsList\(\s*contributors\s*=\s*AboutContributors\.leads,[\s\S]*?\n\1\)',
                    lambda m: f"{m.group(1)}if (AboutContributors.leads.isNotEmpty()) {{\n" + "\n".join(("    " + ln if ln else ln) for ln in m.group(0).split("\n")) + f"\n{m.group(1)}}}",
                    text,
                )
            if "AboutContributors.collaborators.isNotEmpty()" not in text:
                text = re.sub(
                    r'([ \t]*)CollaboratorsList\(\s*contributors\s*=\s*AboutContributors\.collaborators,[\s\S]*?\n\1\)',
                    lambda m: f"{m.group(1)}if (AboutContributors.collaborators.isNotEmpty()) {{\n" + "\n".join(("    " + ln if ln else ln) for ln in m.group(0).split("\n")) + f"\n{m.group(1)}}}",
                    text,
                )
        if "// TGVOX_NO_DEVTOOLS_UNLOCK" not in text:
            text = re.sub(
                r'(^[ \t]*)fun handleLogoClick\(\)\s*\{[\s\S]*?\n\1\}',
                lambda m: f"{m.group(1)}fun handleLogoClick() {{ // TGVOX_NO_DEVTOOLS_UNLOCK\n{m.group(1)}    devtoolsUnlocked = false\n{m.group(1)}    Settings.shared.devtoolsUnlocked = false\n{m.group(1)}}}",
                text,
                flags=re.MULTILINE,
            )
        if "private fun AppHeaderCard(" in text and "private fun Modifier.logoStripes(" in text and "// TGVOX_ABOUT_DECOR_V1" not in text:
            missing_imp = [imp for imp in about_imports if imp not in text]
            if missing_imp:
                text = re.sub(
                    r"(import androidx\.compose\.foundation\.Image\n)",
                    lambda m, blk="\n".join(missing_imp): f"{m.group(1)}{blk}\n",
                    text,
                    count=1,
                )
            text = re.sub(
                r"(?://\s*TGVOX_ABOUT_DECOR_V\d+\s*\n)?@Composable\s*\nprivate fun AppHeaderCard\([\s\S]*?(?=\n\s*private fun Modifier\.logoStripes)",
                lambda _m: decorated_header,
                text,
                count=1,
            )
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")


def patch_updater(cfg: dict) -> None:
    if not cfg.get("enableInAppForkUpdater", True):
        return
    repo = cfg["forkRepo"]
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", cfg["appName"]) or "TG-VOX"
    safe_agent = re.sub(r"[^a-zA-Z0-9_-]+", "", cfg["appName"]) or "TGVOX"
    safe_lower = re.sub(r"[^a-z0-9]+", "-", cfg["appName"].lower()).strip("-") or "tg-vox"
    safe_apk = f"{safe_slug}.apk"
    for p in ROOT.rglob("LatestRelease.kt"):
        text = p.read_text(encoding="utf-8")
        next_text = text.replace(
            "https://api.github.com/repos/MetrolistGroup/Metrolist/releases/latest",
            f"https://api.github.com/repos/{repo}/releases/latest",
        )
        if next_text != text:
            p.write_text(next_text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")

    for p in ROOT.rglob("AppUpdateManager.kt"):
        text = p.read_text(encoding="utf-8")
        orig = text
        text = text.replace(
            "https://api.github.com/repos/MetrolistGroup/Metrolist/",
            f"https://api.github.com/repos/{repo}/",
        )
        text = text.replace(
            "https://github.com/MetrolistGroup/Metrolist/",
            f"https://github.com/{repo}/",
        )
        if f'"{safe_apk}"' not in text:
            text = re.sub(
                r'(private val PREFERRED_APK_NAMES\s*=\s*listOf\()',
                rf'\1\n        "{safe_apk}",',
                text,
            )
        text = text.replace('"Metrolist/${BuildConfig.VERSION_NAME}"', f'"{safe_agent}/${{BuildConfig.VERSION_NAME}}"')
        text = text.replace('"Metrolist-${release.version}.apk.part"', f'"{safe_slug}-${{release.version}}.apk.part"')
        text = text.replace('"Metrolist-${release.version}.apk"', f'"{safe_slug}-${{release.version}}.apk"')
        if "sharedOkHttpClient" in text and "retryOnConnectionFailure(true)" not in text:
            if "import java.util.concurrent.TimeUnit" not in text:
                text = re.sub(
                    r"(import java\.io\.File\n)",
                    r"\1import java.io.FileOutputStream\nimport java.util.concurrent.TimeUnit\n",
                    text,
                )
            if "import kotlinx.coroutines.NonCancellable" not in text:
                text = re.sub(
                    r"(import kotlinx\.coroutines\.withContext\n)",
                    r"import kotlinx.coroutines.NonCancellable\nimport kotlinx.coroutines.delay\n\1",
                    text,
                )
            text = re.sub(
                r"private val client =\s*\n\s*sharedOkHttpClient\s*\n\s*\.newBuilder\(\)\s*\n\s*\.build\(\)",
                "private val client =\n        sharedOkHttpClient\n            .newBuilder()\n            .connectTimeout(30, TimeUnit.SECONDS)\n            .readTimeout(90, TimeUnit.SECONDS)\n            .writeTimeout(30, TimeUnit.SECONDS)\n            .callTimeout(0, TimeUnit.MILLISECONDS)\n            .retryOnConnectionFailure(true)\n            .build()",
                text,
            )
            if "userCanceled" not in text:
                text = re.sub(
                    r"(@Volatile private var activeDownload: Call\? = null)",
                    r"\1\n    @Volatile private var userCanceled = false",
                    text,
                )
            dl_pat = re.compile(
                r'    @SuppressLint\("UsableSpace"\)\s*\n\s*private suspend fun downloadOnce\([\s\S]*?\n    fun cancelDownload\(\)\s*\{\s*\n\s*activeDownload\?\.cancel\(\)\s*\n\s*\}'
            )
            if dl_pat.search(text):
                replacement_dl = (
                    '    @SuppressLint("UsableSpace")\n'
                    '    private suspend fun downloadOnce(\n'
                    '        context: Context,\n'
                    '        release: GitHubRelease,\n'
                    '        crashRecovery: Boolean,\n'
                    '        skipVerification: Boolean,\n'
                    '    ) = withContext(Dispatchers.IO + NonCancellable) {\n'
                    '        var packageMismatch = false\n'
                    '        operationMutex.withLock {\n'
                    '            when (val active = mutableState.value) {\n'
                    '                is AppUpdateState.Downloading -> if (active.release.updateKey == release.updateKey) return@withLock\n'
                    '                is AppUpdateState.Downloaded -> if (active.release.updateKey == release.updateKey && active.file.isFile) return@withLock\n'
                    '                else -> Unit\n'
                    '            }\n'
                    '            val asset = release.apk\n'
                    '            if (asset == null) {\n'
                    '                mutableState.value = AppUpdateState.Error(UpdateFailure.NO_APK, release)\n'
                    '                return@withLock\n'
                    '            }\n'
                    '            userCanceled = false\n'
                    '            runCatching {\n'
                    '                check(asset.size in 1..MAX_APK_BYTES) { "Invalid update size" }\n'
                    '                val updateDir = File(context.cacheDir, "updates").apply { mkdirs() }\n'
                    '                updateDir.listFiles()?.forEach(File::delete)\n'
                    f'                val partial = File(updateDir, "{safe_slug}-${{release.version}}.apk.part")\n'
                    f'                val output = File(updateDir, "{safe_slug}-${{release.version}}.apk")\n'
                    '                check(updateDir.usableSpace > asset.size + MIN_FREE_SPACE_BYTES) { "Insufficient space for update" }\n'
                    '                var downloaded = 0L\n'
                    '                var lastError: Throwable? = null\n'
                    '                for (attempt in 0 until 4) {\n'
                    '                    if (userCanceled) error("Download canceled")\n'
                    '                    val resumeFrom = if (partial.isFile) partial.length().coerceIn(0L, asset.size) else 0L\n'
                    '                    downloaded = resumeFrom\n'
                    '                    if (downloaded == asset.size) {\n'
                    '                        lastError = null\n'
                    '                        break\n'
                    '                    }\n'
                    '                    val attemptResult =\n'
                    '                        runCatching {\n'
                    '                            val reqBuilder =\n'
                    '                                Request\n'
                    '                                    .Builder()\n'
                    '                                    .url(asset.downloadUrl)\n'
                    f'                                    .header("User-Agent", "{safe_agent}/${{BuildConfig.VERSION_NAME}}")\n'
                    '                                    .header("Accept-Encoding", "identity")\n'
                    '                            if (resumeFrom > 0L) {\n'
                    '                                reqBuilder.header("Range", "bytes=$resumeFrom-")\n'
                    '                            }\n'
                    '                            val call = client.newCall(reqBuilder.build()).also { activeDownload = it }\n'
                    '                            call.execute().use { response ->\n'
                    '                                check(response.isSuccessful) { "Download returned ${response.code}" }\n'
                    '                                val append = response.code == 206 && resumeFrom > 0L\n'
                    '                                if (!append) downloaded = 0L\n'
                    '                                val body = checkNotNull(response.body)\n'
                    '                                val responseLength = body.contentLength()\n'
                    '                                val expectedRemaining = if (append) asset.size - downloaded else asset.size\n'
                    '                                if (responseLength >= 0 && responseLength != expectedRemaining) {\n'
                    '                                    packageMismatch = true\n'
                    '                                    error("Update response size mismatch")\n'
                    '                                }\n'
                    '                                val total = asset.size\n'
                    '                                body.byteStream().use { input ->\n'
                    '                                    FileOutputStream(partial, append).buffered().use { target ->\n'
                    '                                        val buffer = ByteArray(32 * 1024)\n'
                    '                                        while (true) {\n'
                    '                                            if (userCanceled) error("Download canceled")\n'
                    '                                            val count = input.read(buffer)\n'
                    '                                            if (count < 0) break\n'
                    '                                            if (downloaded + count > asset.size) packageMismatch = true\n'
                    '                                            check(downloaded + count <= asset.size && downloaded + count <= MAX_APK_BYTES) {\n'
                    '                                                "Update exceeded the expected size"\n'
                    '                                            }\n'
                    '                                            check(updateDir.usableSpace > count + MIN_FREE_SPACE_BYTES) { "Insufficient space for update" }\n'
                    '                                            target.write(buffer, 0, count)\n'
                    '                                            downloaded += count\n'
                    '                                            val progress = if (total > 0) ((downloaded * 100) / total).toInt().coerceIn(0, 100) else 0\n'
                    '                                            mutableState.value = AppUpdateState.Downloading(release, progress)\n'
                    '                                        }\n'
                    '                                        target.flush()\n'
                    '                                    }\n'
                    '                                }\n'
                    '                            }\n'
                    '                        }\n'
                    '                    if (attemptResult.isSuccess && downloaded == asset.size) {\n'
                    '                        lastError = null\n'
                    '                        break\n'
                    '                    }\n'
                    '                    lastError = attemptResult.exceptionOrNull()\n'
                    '                    if (userCanceled || packageMismatch) break\n'
                    '                    if (attempt < 3) delay((attempt + 1) * 900L)\n'
                    '                }\n'
                    '                lastError?.let { throw it }\n'
                    '                if (downloaded != asset.size || (!skipVerification && !verifyDigest(partial, asset.digest))) {\n'
                    '                    packageMismatch = true\n'
                    '                    partial.delete()\n'
                    '                    mutableState.value = AppUpdateState.Error(UpdateFailure.DIGEST, release)\n'
                    '                    return@runCatching\n'
                    '                }\n'
                    '                check(partial.renameTo(output)) { "Could not finalize update" }\n'
                    '                if (!skipVerification && !verifyApkIdentity(context, output)) {\n'
                    '                    output.delete()\n'
                    '                    mutableState.value = AppUpdateState.Error(UpdateFailure.DIGEST, release)\n'
                    '                    return@runCatching\n'
                    '                }\n'
                    '                if (!crashRecovery) Settings.shared.pendingUpdateReleaseJson = json.encodeToString(release)\n'
                    '                mutableState.value = AppUpdateState.Downloaded(release, output, verified = !skipVerification)\n'
                    '            }.onFailure {\n'
                    '                mutableState.value =\n'
                    '                    if (userCanceled || activeDownload?.isCanceled() == true) {\n'
                    '                        AppUpdateState.Available(release)\n'
                    '                    } else {\n'
                    '                        AppUpdateState.Error(UpdateFailure.DOWNLOAD, release)\n'
                    '                    }\n'
                    '            }\n'
                    '            activeDownload = null\n'
                    '        }\n'
                    '        packageMismatch\n'
                    '    }\n\n'
                    '    fun cancelDownload() {\n'
                    '        userCanceled = true\n'
                    '        activeDownload?.cancel()\n'
                    '    }'
                )
                text = dl_pat.sub(lambda _m: replacement_dl, text, count=1)
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")

    for p in ROOT.rglob("UpdatesScreen.kt"):
        text = p.read_text(encoding="utf-8")
        next_text = text.replace('"metrolist-"', f'"{safe_lower}-"')
        if "GitHubMarkdown(release.body.orEmpty())" in next_text:
            safe_app_kt = escape_kt(cfg.get("appName") or "TG VOX")
            next_text = next_text.replace(
                "GitHubMarkdown(release.body.orEmpty())",
                f'GitHubMarkdown(release.body?.replace(Regex("metrolist", RegexOption.IGNORE_CASE), "{safe_app_kt}")?.ifBlank {{ null }} ?: "Performance improvements, refreshed visuals, and playback stability updates.")',
            )
        if next_text != text:
            p.write_text(next_text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")


def patch_devtools() -> None:
    for fname in ("SettingsScreen.kt", "MetrolistApp.kt", "MobileApp.kt"):
        for p in ROOT.rglob(fname):
            text = p.read_text(encoding="utf-8")
            orig = text
            if "if (SharedPreferences.shared.devtoolsUnlocked)" in text and "if (false && SharedPreferences.shared.devtoolsUnlocked)" not in text:
                text = text.replace(
                    "if (SharedPreferences.shared.devtoolsUnlocked)",
                    "if (false && SharedPreferences.shared.devtoolsUnlocked)",
                )
            if "if (Settings.shared.devtoolsUnlocked)" in text and "if (false && Settings.shared.devtoolsUnlocked)" not in text:
                text = text.replace(
                    "if (Settings.shared.devtoolsUnlocked)",
                    "if (false && Settings.shared.devtoolsUnlocked)",
                )
            text = re.sub(
                r'Settings\.shared\.devtoolsUnlocked\s*=\s*true',
                'Settings.shared.devtoolsUnlocked = false',
                text,
            )
            if text != orig:
                p.write_text(text, encoding="utf-8")
                print(f"Patched {p.relative_to(ROOT)}")


def patch_ios(cfg: dict) -> None:
    app_name = cfg["appName"]
    safe_prod = re.sub(r"[^a-zA-Z0-9_-]+", "", app_name) or "TGVOX"
    bundle = cfg["iosBundleId"]
    esc_app = escape_xml(app_name)
    xcconfig = ROOT / "iosApp/Configuration/Config.xcconfig"
    if xcconfig.exists():
        text = xcconfig.read_text(encoding="utf-8")
        orig = text
        text = re.sub(r'^PRODUCT_NAME\s*=.*$', f'PRODUCT_NAME = {safe_prod}', text, flags=re.M)
        text = re.sub(r'^PRODUCT_BUNDLE_IDENTIFIER\s*=.*$', f'PRODUCT_BUNDLE_IDENTIFIER = {bundle}', text, flags=re.M)
        text = re.sub(r'^METROLIST_APP_GROUP_ID\s*=.*$', f'METROLIST_APP_GROUP_ID = group.{bundle}', text, flags=re.M)
        if text != orig:
            xcconfig.write_text(text, encoding="utf-8")
            print("Patched iosApp/Configuration/Config.xcconfig")

    widget_xcconfig = ROOT / "iosApp/MetrolistWidget/MetrolistWidget.xcconfig"
    if widget_xcconfig.exists():
        text = widget_xcconfig.read_text(encoding="utf-8")
        orig = text
        text = re.sub(r'^PRODUCT_NAME\s*=.*$', f'PRODUCT_NAME = {safe_prod}Widget', text, flags=re.M)
        text = re.sub(r'^PRODUCT_BUNDLE_IDENTIFIER\s*=.*$', f'PRODUCT_BUNDLE_IDENTIFIER = {bundle}.widget', text, flags=re.M)
        if text != orig:
            widget_xcconfig.write_text(text, encoding="utf-8")
            print("Patched iosApp/MetrolistWidget/MetrolistWidget.xcconfig")

    widget_plist = ROOT / "iosApp/MetrolistWidget/Info.plist"
    if widget_plist.exists():
        text = widget_plist.read_text(encoding="utf-8")
        orig = text
        text = re.sub(
            r'(<key>CFBundleDisplayName</key>\s*<string>)[\s\S]*?(</string>)',
            lambda m: f"{m.group(1)}{esc_app}{m.group(2)}",
            text,
        )
        if text != orig:
            widget_plist.write_text(text, encoding="utf-8")
            print("Patched iosApp/MetrolistWidget/Info.plist")

    plist = ROOT / "iosApp/Configuration/Info.plist"
    if plist.exists():
        text = plist.read_text(encoding="utf-8")
        orig = text
        text = re.sub(
            r'(<key>CFBundleDisplayName</key>\s*<string>)[\s\S]*?(</string>)',
            lambda m: f"{m.group(1)}{esc_app}{m.group(2)}",
            text,
        )
        scheme = re.sub(r"[^a-z0-9]+", "", app_name.lower()) or "tgvox"
        if "<key>CFBundleURLSchemes</key>" in text and f"<string>{scheme}</string>" not in text:
            text = re.sub(
                r'(<key>CFBundleURLSchemes</key>\s*<array>)',
                rf'\1\n                <string>{scheme}</string>',
                text,
            )
        if bundle and "com.metrolist.automatic-backup" in text:
            text = text.replace("com.metrolist.automatic-backup", f"{bundle}.automatic-backup")
        text = re.sub(r'\bMetrolist uses the ', f'{esc_app} uses the ', text)
        if text != orig:
            plist.write_text(text, encoding="utf-8")
            print("Patched iosApp/Configuration/Info.plist")

    build_sh = ROOT / "scripts/build_ios.sh"
    if build_sh.exists():
        text = build_sh.read_text(encoding="utf-8")
        next_text = re.sub(r'^bundle_id="[^"]+"', f'bundle_id="{bundle}"', text, flags=re.M)
        if next_text != text:
            build_sh.write_text(next_text, encoding="utf-8")
            print("Patched scripts/build_ios.sh")


def clean_conflicting_icons() -> None:
    for res_base in ("androidApp/src/main/res", "app/src/main/res"):
        base = ROOT / res_base
        if not base.exists():
            continue
        for pat in (
            "mipmap-mdpi/ic_launcher*.webp",
            "mipmap-hdpi/ic_launcher*.webp",
            "mipmap-xhdpi/ic_launcher*.webp",
            "mipmap-xxhdpi/ic_launcher*.webp",
            "mipmap-xxxhdpi/ic_launcher*.webp",
            "mipmap-mdpi/ic_launcher*.xml",
            "mipmap-hdpi/ic_launcher*.xml",
            "mipmap-xhdpi/ic_launcher*.xml",
            "mipmap-xxhdpi/ic_launcher*.xml",
            "mipmap-xxxhdpi/ic_launcher*.xml",
            "mipmap-anydpi/ic_launcher*.xml",
        ):
            for f in base.glob(pat):
                f.unlink()
                print(f"Removed conflicting icon: {f.relative_to(ROOT)}")


def patch_splash(cfg: dict) -> None:
    if not cfg.get("enablePremiumSplash", True):
        return
    safe_app = escape_kt(cfg.get("appName") or "TG VOX")
    required_imports = [
        "import android.graphics.Bitmap",
        "import androidx.compose.animation.core.Animatable",
        "import androidx.compose.animation.core.FastOutSlowInEasing",
        "import androidx.compose.animation.core.LinearEasing",
        "import androidx.compose.animation.core.tween",
        "import androidx.compose.foundation.Canvas",
        "import androidx.compose.foundation.Image",
        "import androidx.compose.foundation.background",
        "import androidx.compose.foundation.clickable",
        "import androidx.compose.foundation.interaction.MutableInteractionSource",
        "import androidx.compose.foundation.layout.Row",
        "import androidx.compose.foundation.layout.Spacer",
        "import androidx.compose.foundation.layout.size",
        "import androidx.compose.foundation.layout.width",
        "import androidx.compose.foundation.shape.CircleShape",
        "import androidx.compose.runtime.Composable",
        "import androidx.compose.runtime.LaunchedEffect",
        "import androidx.compose.runtime.saveable.rememberSaveable",
        "import androidx.compose.ui.draw.clip",
        "import androidx.compose.ui.geometry.Offset",
        "import androidx.compose.ui.geometry.Size",
        "import androidx.compose.ui.graphics.Color",
        "import androidx.compose.ui.graphics.ImageBitmap",
        "import androidx.compose.ui.graphics.StrokeCap",
        "import androidx.compose.ui.graphics.asImageBitmap",
        "import androidx.compose.ui.graphics.drawscope.Stroke",
        "import androidx.compose.ui.graphics.graphicsLayer",
        "import androidx.compose.ui.layout.ContentScale",
        "import androidx.compose.ui.platform.LocalContext",
        "import androidx.compose.ui.text.font.FontWeight",
        "import androidx.compose.ui.unit.sp",
        "import androidx.compose.ui.zIndex",
        "import androidx.core.content.ContextCompat",
        "import kotlinx.coroutines.Dispatchers",
        "import kotlinx.coroutines.delay",
        "import kotlinx.coroutines.withContext",
        "import kotlin.math.PI",
        "import kotlin.math.cos",
        "import kotlin.math.sin",
    ]
    splash_fn = """

// TGVOX_SPLASH_V2
@Composable
private fun TgVoxPremiumSplashOverlay(
    appName: String,
    onFinished: () -> Unit,
) {
    val context = LocalContext.current
    var logoBitmap by remember { mutableStateOf<ImageBitmap?>(null) }
    val progress = remember { Animatable(0f) }

    LaunchedEffect(Unit) {
        logoBitmap =
            withContext(Dispatchers.Default) {
                runCatching {
                    val drawable =
                        ContextCompat.getDrawable(context, R.mipmap.ic_launcher)
                            ?: context.packageManager.getApplicationIcon(context.packageName)
                    val sizePx = 256
                    val bitmap = Bitmap.createBitmap(sizePx, sizePx, Bitmap.Config.ARGB_8888)
                    val androidCanvas = android.graphics.Canvas(bitmap)
                    drawable.setBounds(0, 0, sizePx, sizePx)
                    drawable.draw(androidCanvas)
                    bitmap.asImageBitmap()
                }.getOrNull()
            }
        delay(90L)
        progress.animateTo(
            targetValue = 1f,
            animationSpec = tween(durationMillis = 2450, easing = LinearEasing),
        )
        onFinished()
    }

    val metrics = remember { FloatArray(2) }
    val interactionSource = remember { MutableInteractionSource() }

    Box(
        modifier =
            Modifier
                .fillMaxSize()
                .zIndex(99f)
                .graphicsLayer {
                    val t = progress.value
                    val exitEase = FastOutSlowInEasing.transform(((t - 0.86f) / 0.14f).coerceIn(0f, 1f))
                    alpha = 1f - exitEase
                    val exitScale = 1f + 0.025f * exitEase
                    scaleX = exitScale
                    scaleY = exitScale
                }.background(Color.Black)
                .clickable(
                    interactionSource = interactionSource,
                    indication = null,
                    onClick = {},
                ),
        contentAlignment = Alignment.Center,
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val t = progress.value
            if (t <= 0.58f) {
                val center = Offset(size.width / 2f, size.height / 2f)
                val dotAppear = FastOutSlowInEasing.transform((t / 0.14f).coerceIn(0f, 1f))
                val orbitSpin = FastOutSlowInEasing.transform(((t - 0.02f) / 0.42f).coerceIn(0f, 1f))
                val converge = FastOutSlowInEasing.transform(((t - 0.24f) / 0.20f).coerceIn(0f, 1f))
                val dotFadeOut = 1f - FastOutSlowInEasing.transform(((t - 0.35f) / 0.10f).coerceIn(0f, 1f))
                val dotAlpha = dotAppear * dotFadeOut

                val orbitPx = 46.dp.toPx() * (0.65f + 0.35f * dotAppear) * (1f - converge)
                val dotRadius = 6.2.dp.toPx() * (0.45f + 0.55f * dotAppear) * (1f - 0.30f * converge)
                val baseAngle = -35f + orbitSpin * 400f

                if (dotAlpha > 0.01f) {
                    val arcSpan = (54f * orbitSpin * (1f - converge)).coerceAtLeast(0f)
                    for (i in 0 until 3) {
                        val headDeg = baseAngle + i * 120f
                        if (arcSpan > 2f && orbitPx > 3.dp.toPx()) {
                            drawArc(
                                color = Color.White.copy(alpha = 0.34f * dotAlpha * (1f - converge)),
                                startAngle = headDeg - arcSpan,
                                sweepAngle = arcSpan,
                                useCenter = false,
                                topLeft = Offset(center.x - orbitPx, center.y - orbitPx),
                                size = Size(orbitPx * 2f, orbitPx * 2f),
                                style = Stroke(width = 2.4.dp.toPx(), cap = StrokeCap.Round),
                            )
                        }
                        val rad = headDeg * (PI / 180.0)
                        val pos =
                            Offset(
                                x = center.x + (orbitPx * cos(rad)).toFloat(),
                                y = center.y + (orbitPx * sin(rad)).toFloat(),
                            )
                        drawCircle(
                            color = Color.White.copy(alpha = 0.18f * dotAlpha),
                            radius = dotRadius * 2.15f,
                            center = pos,
                        )
                        drawCircle(
                            color = Color.White.copy(alpha = dotAlpha),
                            radius = dotRadius,
                            center = pos,
                        )
                    }
                }

                val ringT = ((t - 0.35f) / 0.22f).coerceIn(0f, 1f)
                if (ringT > 0.01f && ringT < 0.99f) {
                    val ringEase = FastOutSlowInEasing.transform(ringT)
                    drawCircle(
                        color = Color.White.copy(alpha = 0.32f * (1f - ringEase)),
                        radius = 16.dp.toPx() + 56.dp.toPx() * ringEase,
                        center = center,
                        style = Stroke(width = 2.dp.toPx() * (1f - 0.6f * ringEase)),
                    )
                }
            }
        }

        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier =
                Modifier.onGloballyPositioned { coords ->
                    metrics[0] = coords.size.width.toFloat()
                },
        ) {
            Box(
                modifier =
                    Modifier
                        .size(72.dp)
                        .onGloballyPositioned { coords ->
                            metrics[1] = coords.size.width.toFloat()
                        }.graphicsLayer {
                            val t = progress.value
                            val logoReveal = FastOutSlowInEasing.transform(((t - 0.36f) / 0.20f).coerceIn(0f, 1f))
                            val slideLeft = FastOutSlowInEasing.transform(((t - 0.56f) / 0.22f).coerceIn(0f, 1f))
                            val centerOffset = ((metrics[0] - metrics[1]) * 0.5f).coerceAtLeast(0f)
                            val popScale =
                                if (logoReveal <= 0f) {
                                    0.38f
                                } else {
                                    0.38f + 0.62f * logoReveal + 0.04f * sin(logoReveal * PI.toFloat())
                                }
                            alpha = logoReveal
                            scaleX = popScale
                            scaleY = popScale
                            translationX = (1f - slideLeft) * centerOffset
                        }.clip(CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                val bmp = logoBitmap
                if (bmp != null) {
                    Image(
                        bitmap = bmp,
                        contentDescription = appName,
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize().clip(CircleShape),
                    )
                }
            }

            Spacer(modifier = Modifier.width(16.dp))

            Text(
                text = appName,
                color = Color.White,
                fontSize = 31.sp,
                fontWeight = FontWeight.Bold,
                letterSpacing = 0.5.sp,
                maxLines = 1,
                modifier =
                    Modifier.graphicsLayer {
                        val t = progress.value
                        val wordReveal = FastOutSlowInEasing.transform(((t - 0.58f) / 0.20f).coerceIn(0f, 1f))
                        alpha = wordReveal
                        translationX = (1f - wordReveal) * (-18.dp.toPx())
                    },
            )
        }
    }
}
"""
    for p in ROOT.rglob("MainActivity.kt"):
        text = p.read_text(encoding="utf-8")
        orig = text
        missing = [imp for imp in required_imports if imp not in text]
        if missing:
            text = re.sub(
                r"(import androidx\.activity\.ComponentActivity\n)",
                lambda m, block="\n".join(missing): f"{m.group(1)}{block}\n",
                text,
                count=1,
            )
        if "TgVoxPremiumSplashOverlay" in text:
            text = re.sub(
                r'(TgVoxPremiumSplashOverlay\(\s*\n\s*appName\s*=\s*)"[^"]*"',
                rf'\1"{safe_app}"',
                text,
            )
            if "// TGVOX_SPLASH_V2" not in text:
                text = re.sub(
                    r"\n*(?://\s*TGVOX_SPLASH_V\d+\s*\n)?@Composable\s*\nprivate fun TgVoxPremiumSplashOverlay\([\s\S]*$",
                    splash_fn,
                    text,
                    count=1,
                )
            if text != orig:
                p.write_text(text, encoding="utf-8")
                print(f"Patched {p.relative_to(ROOT)}")
            continue
        state_anchor = r"(var onboardingComplete by remember \{ mutableStateOf\(app\.onboardingManager\.isComplete\) \})"
        box_anchor = r"(\n\s*onboardingComplete = true\n\s*\},\n\s*\)\n\s*\}\n\s*\}\n\s*\}\n)(\s*\}\n\s*\}\n\s*\}\n\s*\}\n\s*\n\s*private fun endStartupTrace)"
        if re.search(state_anchor, text) and re.search(box_anchor, text):
            text = re.sub(
                state_anchor,
                r"\1\n                var showPremiumSplash by rememberSaveable { mutableStateOf(true) }",
                text,
                count=1,
            )
            overlay_call = (
                "                    if (showPremiumSplash) {\n"
                "                        TgVoxPremiumSplashOverlay(\n"
                f'                            appName = "{safe_app}",\n'
                "                            onFinished = { showPremiumSplash = false },\n"
                "                        )\n"
                "                    }\n"
            )
            text = re.sub(box_anchor, lambda m, oc=overlay_call: f"{m.group(1)}{oc}{m.group(2)}", text, count=1)
            text = text.rstrip() + splash_fn
        if text != orig:
            p.write_text(text, encoding="utf-8")
            print(f"Patched {p.relative_to(ROOT)}")


def main() -> None:
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    target_mode = cfg.get("targetMode", "both")
    if target_mode != "ios-only":
        patch_gradle(cfg)
        patch_manifest(cfg)
        patch_icon_utils(cfg)
        patch_splash(cfg)
    patch_strings(cfg)
    patch_about(cfg)
    patch_devtools()
    patch_updater(cfg)
    if target_mode != "android-only":
        patch_ios(cfg)
    if target_mode != "ios-only":
        clean_conflicting_icons()


if __name__ == "__main__":
    main()
