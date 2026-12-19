// RSS Company, 2026-12-19: "Zdalna pomoc" dla systemu Linux (AGPL-3.0).
// Silnik działa w sesji użytkownika, bez instalacji i bez własnego okna. Stan podaje
// programowi, który go uruchomił, po jednej linii JSON na standardowym wyjściu.
use hbb_common::{config::Config, log, password_security as password};
use std::io::{Read, Write};

pub const ARG: &str = "--rss-pomoc";

/// Jedno hasło na raz, same cyfry (łatwo podać przez telefon), bez hasła stałego.
const OPTIONS: [(&str, &str); 5] = [
    ("verification-method", "use-temporary-password"),
    ("approve-mode", "password"),
    ("temporary-password-length", "8"),
    ("allow-numeric-one-time-password", "Y"),
    ("stop-service", ""),
];

pub fn run() {
    for (k, v) in OPTIONS {
        Config::set_option(k.to_owned(), v.to_owned());
    }
    password::update_temporary_password();

    // Zamknięcie okna programu zamyka też dostęp, nawet gdy program padnie.
    std::thread::spawn(|| {
        let mut buf = [0u8; 64];
        let mut input = std::io::stdin();
        while matches!(input.read(&mut buf), Ok(n) if n > 0) {}
        log::info!("rss-pomoc: koniec, program zamknięty");
        std::process::exit(0);
    });
    std::thread::spawn(report);
    crate::start_server(true, false);
}

fn report() {
    let mut last = String::new();
    loop {
        let now = serde_json::json!({
            "id": Config::get_id(),
            "password": password::temporary_password(),
            "online": hbb_common::config::get_online_state() > 0,
            // Tylko osoby, które podały dobre hasło. Sama próba połączenia to jeszcze nie gość.
            "sessions": crate::server::AUTHED_CONNS.lock().unwrap().len(),
        })
        .to_string();
        if now != last {
            let mut out = std::io::stdout();
            if writeln!(out, "{}", now).and_then(|_| out.flush()).is_err() {
                std::process::exit(0);
            }
            last = now;
        }
        std::thread::sleep(std::time::Duration::from_millis(500));
    }
}
