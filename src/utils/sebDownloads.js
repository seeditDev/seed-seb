export const SEED_SEB_RELEASE_TAG_URL =
  'https://github.com/seeditDev/SEED-SEB-APP/releases/tag/SEED-SEB-APP';

export const SEED_SEB_RELEASE_DOWNLOAD_BASE =
  'https://github.com/seeditDev/SEED-SEB-APP/releases/download/SEED-SEB-APP';

export const SEED_SEB_APK_URL = `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEEDit.apk`;

export const PLATFORM_DOWNLOADS = {
  windows: {
    id: 'windows',
    label: 'Windows',
    shortLabel: 'Windows 10/11',
    ext: '.exe',
    fullName: 'SEED-SEB-Setup.exe',
    fullUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-Setup.exe`,
    thinName: 'SEED-SEB-Setup-thin.exe',
    thinUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-Setup-thin.exe`,
    extraLabel: 'Clean Reset Tool (.exe)',
    extraName: 'SEED-SEB-Clean-Install.exe',
    extraUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-Clean-Install.exe`,
    archLabel: 'Windows 10 / 11 (64-bit)',
    step2Text: 'Run SEED-SEB-Setup.exe (if SmartScreen appears, click More info -> Run anyway)',
    sizeText: '~375 MB (Full) / ~220 MB (Thin)',
    quickCmd: null,
  },
  'macos-arm64': {
    id: 'macos-arm64',
    label: 'macOS (Apple Silicon)',
    shortLabel: 'macOS M1–M4',
    ext: '.dmg',
    fullName: 'SEED-SEB-macOS-arm64-full.dmg',
    fullUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-macOS-arm64-full.dmg`,
    thinName: 'SEED-SEB-macOS-arm64-thin.dmg',
    thinUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-macOS-arm64-thin.dmg`,
    extraLabel: null,
    extraName: null,
    extraUrl: null,
    archLabel: 'macOS 12+ Apple Silicon (M1/M2/M3/M4)',
    step2Text: 'Drag to Applications, then Right-click -> Open (or clear Gatekeeper quarantine)',
    sizeText: '~480 MB (Full) / ~220 MB (Thin)',
    quickCmd: 'xattr -dr com.apple.quarantine /Applications/SEED-SEB.app && open /Applications/SEED-SEB.app',
  },
  'macos-x64': {
    id: 'macos-x64',
    label: 'macOS (Intel)',
    shortLabel: 'macOS Intel',
    ext: '.dmg',
    fullName: 'SEED-SEB-macOS-x64-full.dmg',
    fullUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-macOS-x64-full.dmg`,
    thinName: 'SEED-SEB-macOS-x64-thin.dmg',
    thinUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-macOS-x64-thin.dmg`,
    extraLabel: null,
    extraName: null,
    extraUrl: null,
    archLabel: 'macOS 12+ Intel (x64)',
    step2Text: 'Drag to Applications, then Right-click -> Open (or clear Gatekeeper quarantine)',
    sizeText: '~480 MB (Full) / ~220 MB (Thin)',
    quickCmd: 'xattr -dr com.apple.quarantine /Applications/SEED-SEB.app && open /Applications/SEED-SEB.app',
  },
  linux: {
    id: 'linux',
    label: 'Linux',
    shortLabel: 'Linux x86_64',
    ext: '.AppImage / .deb / .tar.gz',
    fullName: 'SEED-SEB-linux-x86_64-full.AppImage',
    fullUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-linux-x86_64-full.AppImage`,
    thinName: 'SEED-SEB-linux-x86_64-thin.AppImage',
    thinUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-linux-x86_64-thin.AppImage`,
    extraLabel: 'Debian / Ubuntu (.deb)',
    extraName: 'SEED-SEB-linux-x86_64-full.deb',
    extraUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-linux-x86_64-full.deb`,
    tarLabel: 'Portable Archive (.tar.gz)',
    tarName: 'SEED-SEB-linux-x86_64-full.tar.gz',
    tarUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-linux-x86_64-full.tar.gz`,
    tarThinName: 'SEED-SEB-linux-x86_64-thin.tar.gz',
    tarThinUrl: `${SEED_SEB_RELEASE_DOWNLOAD_BASE}/SEED-SEB-linux-x86_64-thin.tar.gz`,
    archLabel: 'Ubuntu 22.04+ / Debian / Fedora (x86_64)',
    step2Text: 'Extract .tar.gz and run ./SEED-SEB/seed-seb.sh, run .AppImage, or sudo apt install ./*.deb',
    sizeText: '~518–586 MB (Full) / ~226–270 MB (Thin)',
    quickCmd: 'tar -xzf SEED-SEB-linux-x86_64-full.tar.gz && ./SEED-SEB/seed-seb.sh',
  },
};

export function detectClientOS() {
  if (typeof navigator === 'undefined') return 'windows';
  const ua = (navigator.userAgent || '').toLowerCase();
  const plat = (navigator.userAgentData?.platform || navigator.platform || '').toLowerCase();

  if (plat.includes('win') || ua.includes('windows')) return 'windows';
  if (plat.includes('mac') || ua.includes('macintosh') || ua.includes('mac os')) {
    try {
      const canvas = document.createElement('canvas');
      const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
      const ext = gl?.getExtension('WEBGL_debug_renderer_info');
      const renderer = ext ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || '') : '';
      if (/apple\s*m\d|apple\s*gpu/i.test(renderer)) return 'macos-arm64';
      if (renderer && /intel/i.test(renderer)) return 'macos-x64';
    } catch (_) {}
    return 'macos-arm64';
  }
  if (plat.includes('linux') || ua.includes('linux') || ua.includes('x11')) {
    if (!ua.includes('android')) return 'linux';
  }
  return 'windows';
}

export function getPrimaryPlatformConfig() {
  return PLATFORM_DOWNLOADS[detectClientOS()] || PLATFORM_DOWNLOADS.windows;
}
