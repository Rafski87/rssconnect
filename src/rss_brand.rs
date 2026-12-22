// RSS Company, 2026-12-18: marka RSS dla silnika RustDesk (AGPL-3.0).
use hbb_common::config;

pub const APP_NAME: &str = "RSSConnect";
/// Nazwa programu widoczna dla użytkownika przy ikonie obok zegara.
pub const PANEL_NAME: &str = "RSS Remote Office Connect";
/// Parametr, którym RSS Remote Office Connect otwiera okno silnika celowo (logowanie).
pub const WINDOW_ARG: &str = "--rss-okno";
const AVATAR: &[u8] = include_bytes!("../res/rss-avatar.png");

/// Ustawia nazwę programu i ciemny motyw. Wywoływane przed wczytaniem konfiguracji.
pub fn apply() {
    *config::APP_NAME.write().unwrap() = APP_NAME.to_owned();
    config::DEFAULT_LOCAL_SETTINGS
        .write()
        .unwrap()
        .insert("theme".to_owned(), "dark".to_owned());
}

/// Otwiera program RSS Remote Office Connect zainstalowany dla całego komputera.
/// Folder jest chroniony przez Windows. Gdy programu tam nie ma, zwraca false.
#[cfg(windows)]
pub fn open_panel() -> bool {
    let dir = std::env::var_os("ProgramW6432")
        .or_else(|| std::env::var_os("ProgramFiles"))
        .unwrap_or_else(|| "C:\\Program Files".into());
    let exe = std::path::Path::new(&dir)
        .join("RSS Company")
        .join("Remote Office Connect")
        .join("RSS-Remote-Office-Connect.exe");
    exe.is_file() && std::process::Command::new(exe).spawn().is_ok()
}

/// Linux: program RSS Remote Office Connect z pakietu .deb lub AppImage. Gdy go nie ma, zwraca false.
#[cfg(target_os = "linux")]
pub fn open_panel() -> bool {
    let exe = std::path::Path::new(LINUX_PANEL);
    exe.is_file() && std::process::Command::new(exe).spawn().is_ok()
}

#[cfg(target_os = "linux")]
const LINUX_PANEL: &str = "/usr/bin/rss-remote-office-connect";

#[cfg(target_os = "linux")]
fn brand_file(name: &str) -> Option<std::path::PathBuf> {
    let dir = std::env::var_os("XDG_CONFIG_HOME")
        .filter(|d| !d.is_empty())
        .map(std::path::PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|h| std::path::Path::new(&h).join(".config")))?;
    Some(dir.join("RSS Company/Remote Office Connect").join(name))
}

#[cfg(not(target_os = "linux"))]
fn brand_file(name: &str) -> Option<std::path::PathBuf> {
    let dir = std::env::var_os("APPDATA")?;
    Some(
        std::path::Path::new(&dir)
            .join("RSS Company/Remote Office Connect")
            .join(name),
    )
}

/// Nazwa pokazywana osobie, z którą się łączymy. Zapisuje ją RSS Remote Office Connect.
/// Nie jest wpisana na stałe: każda firma przedstawia się własną nazwą.
pub fn display_name() -> String {
    brand_file("nazwa.txt")
        .and_then(|p| std::fs::read_to_string(p).ok())
        .map(|s| clean_name(&s))
        .unwrap_or_default()
}

/// Logo firmy, która się łączy. Bez własnego pliku (mały PNG) używamy logo RSS.
pub fn avatar() -> String {
    let own = brand_file("logo-firmy.png")
        .and_then(|p| std::fs::read(p).ok())
        .filter(|d| valid_logo(d));
    let data = own.as_deref().unwrap_or(AVATAR);
    format!("data:image/png;base64,{}", crate::encode64(data))
}

fn valid_logo(d: &[u8]) -> bool {
    d.len() <= 64 * 1024 && d.starts_with(b"\x89PNG\r\n\x1a\n")
}

fn clean_name(s: &str) -> String {
    s.trim_start_matches('\u{feff}')
        .chars()
        .filter(|c| !c.is_control())
        .take(48)
        .collect::<String>()
        .trim()
        .to_owned()
}

#[cfg(test)]
mod tests {
    #[test]
    fn logo_is_checked() {
        assert!(super::valid_logo(b"\x89PNG\r\n\x1a\nabc"));
        assert!(!super::valid_logo(b"GIF89a"));
        assert!(!super::valid_logo(&[0x89; 70_000]));
    }

    #[test]
    fn name_is_cleaned() {
        assert_eq!(super::clean_name("\u{feff} RSS Company\r\n"), "RSS Company");
        assert_eq!(super::clean_name(&"a".repeat(99)).len(), 48);
    }
}
