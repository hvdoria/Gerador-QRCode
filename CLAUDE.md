# CLAUDE.md — Gerador-QRCode

## Purpose
Single-file CustomTkinter desktop app that generates QR codes from free text/URL or WiFi credentials, with live preview and PNG/JPEG export, and reads QR codes from the camera or an image. UI strings are in Brazilian Portuguese.

## Stack
- Python 3, `customtkinter` for all widgets (`tkinter` only for file/color/message dialogs)
- `qrcode` (with PIL backend) and `Pillow` (`Image`, `ImageTk`)
- `opencv-python-headless` (camera capture only) and `zxing-cpp` (decoding; OpenCV's own QR detector misses styled codes with rounded modules or a center logo), imported lazily inside functions to keep startup fast
- No requirements file; install with `pip install "qrcode[pil]" customtkinter opencv-python-headless zxing-cpp`

## Key files
- `gerador_qrcode.py` — everything: `COR` dict (palette of `(light, dark)` pairs) and class `GeradorQRCode`.

## Run
```bash
python gerador_qrcode.py
```
No tests, no build step.

## Structure / conventions
- Identifiers and comments are in Portuguese (`_gerar`, `_salvar`, `cor_frente`, ...). Keep that style.
- Theming: pass `COR[...]` pairs to widgets; CustomTkinter switches them with the theme selector (Sistema/Claro/Escuro; default follows the OS). Never use a single hex for themed UI. Build widgets through the helpers (`_cartao`, `_rotulo`, `_entrada`, `_botao_neutro`, `_segmentos`, `_deslizante`).
- `_gerar()` rebuilds the QR from scratch. Typing and sliders go through `_agendar()` (debounce); clicks call `_gerar()` directly. Generation errors show in the preview area, not in a dialog.
- `_conteudo_atual()` builds the payload: text tab = raw text; WiFi tab = `WIFI:T:...;S:...;P:...;H:...;;` with `\ ; , " :` escaped.
- Reading (`ABA_LER`): `Camera` is a daemon thread that never touches Tk; `_acompanhar_camera()` polls it. After a read the thread stays in standby for `ESPERA_CAMERA` seconds so "Nova leitura" resumes instantly, then releases the camera. On resume the last code is ignored until it leaves the view. Anything that leaves the reading state must call `_parar_camera()`. Links are never opened automatically.

## Gotchas
- `_detectar_wifi()` shells out to `netsh` (Windows only), decodes as UTF-8 with `cp850` fallback (varies by Windows version), and matches Portuguese ("Conteúdo da chave") and English ("Key Content") output, ignoring case. It reads the saved WiFi password in clear text.
- The `nopass` WiFi payload is `WIFI:T:nopass;S:...;;H:...;;` — the `;;` before `H:` terminates the record, so the hidden-network flag is effectively ignored for open networks.
- `_segmentos()`/`_pintar_segmentos()` use the private `_buttons_dict` of `CTkSegmentedButton`; recheck them when upgrading CustomTkinter.
- Packaging with PyInstaller: add `--collect-data customtkinter` and `--add-binary "<site-packages>/zxing_cpp.libs/*;zxing_cpp.libs"`. Without the second one the app opens but reading fails with a missing DLL.
- Fonts are hardcoded to "Segoe UI" (falls back on non-Windows systems).
- Uses `img.get_image()` from the qrcode PIL image wrapper; very old `qrcode` versions may lack it.
- Public repo: do not add personal data, local paths or credentials.
