# CLAUDE.md — Gerador-QRCode

## Purpose
Single-file Tkinter desktop app that generates QR codes from free text/URL or WiFi credentials, with live preview and PNG/JPEG export. UI strings are in Brazilian Portuguese.

## Stack
- Python 3, `tkinter`/`ttk` (stdlib)
- `qrcode` (with PIL backend) and `Pillow` (`Image`, `ImageTk`)
- No requirements file; install with `pip install "qrcode[pil]"`

## Key files
- `gerador_qrcode.py` — everything: `TEMAS` dict (light/dark palettes) and class `GeradorQRCode`.

## Run
```bash
python gerador_qrcode.py
```
No tests, no build step.

## Structure / conventions
- Identifiers and comments are in Portuguese (`_gerar`, `_salvar`, `cor_frente`, ...). Keep that style.
- Theming: widgets are registered in lists (`_w_bg`, `_w_fg_label`, `_w_radio`, ...) at build time and recolored by `_aplicar_tema()`. Any new widget must be appended to the right list or it will not follow the dark/light toggle.
- `_gerar()` is called on every input change (key release, StringVar traces, tab change) and rebuilds the QR from scratch.
- `_conteudo_atual()` builds the payload: tab 0 = raw text; tab 1 = `WIFI:T:...;S:...;P:...;H:...;;` with `\ ; , " :` escaped.

## Gotchas
- `_detectar_wifi()` shells out to `netsh` (Windows only), decodes with `cp850`, and matches both Portuguese ("Conteúdo da chave") and English ("Key Content") output. It reads the saved WiFi password in clear text.
- The `nopass` WiFi payload is `WIFI:T:nopass;S:...;;H:...;;` — the `;;` before `H:` terminates the record, so the hidden-network flag is effectively ignored for open networks.
- Fonts are hardcoded to "Segoe UI" (falls back on non-Windows systems).
- Uses `img.get_image()` from the qrcode PIL image wrapper; very old `qrcode` versions may lack it.
- Public repo: do not add personal data, local paths or credentials.
